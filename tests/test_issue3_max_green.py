"""Issue #3: P4 counts `MAX_GREEN` from the green end's own `Light(d, Green)`.

Two layers. The decision function: T24 grants without starting the green
timer, and T12a starts it with the green, when another end is queued. The
coordinator's thread: the timer's epoch is never earlier than the log lines P4
counts from (SPEC.md 2.2, P4 overlap epoch), whatever the gap between grant and
green, and however long logging those lines takes.

The thread tests make those gaps repeatable without sleeping: the run context
moves its clock forward just before it logs a chosen line, as if the grant had
spent that long on its way, or the logging had been that slow.
"""

# Verifies: P4, T12a, T15, T24, D14 (issue #3)

import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass

from tunnel.end_controller import EndController
from tunnel.hardware import HardwareInput
from tunnel.inbox import new_inbox, send
from tunnel.lane_coordinator import LaneCoordinator, LanePhase, LaneState, step
from tunnel.messages import (
    Color,
    End,
    EndInput,
    EndReport,
    Entered,
    Exited,
    FromEnd,
    LaneCommand,
    LaneInput,
    LightApplied,
    LightAtEnd,
    Sensor,
    SirenCommand,
    StartTimer,
    StopTimer,
    Timer,
    ToEnd,
)
from tunnel.run_context import LogEntry, RunContext
from tunnel.system import JOIN_TIMEOUT
from tunnel.times import Times

SPEED = 10
"""Every required time runs this many times faster (the test driver's job)."""
TIMES = Times().scaled(SPEED)
MAX_GREEN_S = TIMES.max_green_ms / 1000
SLACK_S = 1.0 / SPEED
"""TEST.md 3.4: SLACK = 1000 ms of log time, scaled like every other time."""
GRANT_GAP_S = 1.0
"""How long `Granted(E)` is taken to be on its way before E asks for green."""
LOG_DELAY_S = 0.2
"""How long logging one line is taken to last (far above a real one)."""
SYNC_TIMEOUT = 5.0


# --- decision function ---


def test_t24_grants_without_starting_the_green_timer() -> None:
    draining = LaneState(LanePhase.DRAINING, n=1, queue=(End.E, End.W), expected_exit=End.E)

    state, actions = step(draining, Exited(End.E), TIMES)

    assert (state.phase, state.holder, state.queue) == (LanePhase.GRANT_PENDING, End.E, (End.W,))
    assert actions == [StopTimer(Timer.CROSS), ToEnd(End.E, LaneCommand.GRANTED)]


def test_t12a_starts_the_green_timer_with_the_green_when_another_end_is_queued() -> None:
    pending = LaneState(LanePhase.GRANT_PENDING, holder=End.E, queue=(End.W,))

    state, actions = step(pending, FromEnd(End.E, EndReport.REQUEST_GREEN), TIMES)

    assert (state.phase, state.light_e) == (LanePhase.ACTIVE, Color.GREEN)
    assert actions == [
        LightAtEnd(End.E, Color.GREEN),
        ToEnd(End.E, LightApplied(Color.GREEN)),
        StartTimer(Timer.MAX_GREEN, TIMES.max_green_ms),
    ]


def test_t12a_starts_no_green_timer_when_nobody_waits() -> None:
    pending = LaneState(LanePhase.GRANT_PENDING, holder=End.E)

    _, actions = step(pending, FromEnd(End.E, EndReport.REQUEST_GREEN), TIMES)

    assert not any(isinstance(action, StartTimer) for action in actions)


# --- the coordinator's thread ---


class SteppedContext(RunContext):
    """A run context whose clock jumps forward just before chosen lines are
    logged, and which lets the test wait for a line (with a timeout)."""

    def __init__(self, jumps: dict[str, float]) -> None:
        super().__init__()
        self._jumps = jumps
        self._offset = 0.0
        self._seen: dict[str, threading.Event] = {}
        self._seen_lock = threading.Lock()

    def now(self) -> float:
        return super().now() + self._offset

    def log(self, text: str) -> None:
        self._offset += self._jumps.get(text, 0.0)  # once, by the thread that logs it
        super().log(text)
        self._event(text).set()

    def _event(self, text: str) -> threading.Event:
        with self._seen_lock:
            return self._seen.setdefault(text, threading.Event())

    def wait_for(self, text: str) -> None:
        assert self._event(text).wait(SYNC_TIMEOUT), f"never logged: {text}"


@dataclass(frozen=True)
class Rig:
    """The coordinator and both ends on their own threads, with bounded inboxes;
    the hardware and siren inboxes are only filled, never read."""

    context: SteppedContext
    lane: "queue.Queue[LaneInput]"
    ends: dict[End, "queue.Queue[EndInput]"]


def _run(context: SteppedContext, drive: Callable[[Rig], None]) -> list[LogEntry]:
    rig = Rig(context, new_inbox(), {end: new_inbox() for end in End})
    hardware: dict[End, queue.Queue[HardwareInput]] = {end: new_inbox() for end in End}
    siren: queue.Queue[SirenCommand] = new_inbox()
    threads = [
        threading.Thread(
            target=LaneCoordinator(TIMES, rig.lane, rig.ends, hardware, siren, context).run,
            daemon=True,
        ),
        *(
            threading.Thread(
                target=EndController(end, rig.ends[end], hardware[end], rig.lane, context).run,
                daemon=True,
            )
            for end in End
        ),
    ]
    for thread in threads:
        thread.start()
    try:
        drive(rig)
    finally:
        context.stop.set()
        for thread in threads:
            thread.join(JOIN_TIMEOUT)
    assert not [thread.name for thread in threads if thread.is_alive()]
    assert context.failures() == []
    return context.entries()


def _time(entries: list[LogEntry], text: str) -> float:
    return next(entry.time for entry in entries if entry.text == text)


def _assert_p4(entries: list[LogEntry], anchor: str) -> None:
    """E turns red MAX_GREEN after `anchor`, the later of the two P4 events:
    not before (lower bound, no slack), and not much after (upper bound)."""
    green_for = _time(entries, "LaneOut(Light(E, Red))") - _time(entries, anchor)
    assert green_for >= MAX_GREEN_S, f"E red {green_for:.4f} s after {anchor}: P4 lower bound"
    assert green_for <= MAX_GREEN_S + SLACK_S, f"E red {green_for:.4f} s after {anchor}"


def _drive_t24(rig: Rig) -> None:
    """S15's shape: W crosses; E, then W, queue while it drains; E is granted
    by T24 with W queued, and E's car never drives in."""
    send(rig.ends[End.W], Sensor.CAR_WAITING)
    rig.context.wait_for("LaneOut(Light(W, Green))")
    send(rig.lane, Entered(End.W))
    rig.context.wait_for("LaneOut(Light(W, Red))")
    send(rig.ends[End.E], Sensor.CAR_WAITING)
    rig.context.wait_for("LaneIn(Request(E))")
    send(rig.ends[End.W], Sensor.CAR_WAITING)
    rig.context.wait_for("LaneIn(Request(W))")
    send(rig.lane, Exited(End.E))
    rig.context.wait_for("LaneOut(Light(E, Red))")


def _drive_t15(rig: Rig) -> None:
    """E green with nobody waiting; then W asks (T15); E's car never drives in."""
    send(rig.ends[End.E], Sensor.CAR_WAITING)
    rig.context.wait_for("LaneOut(LightApplied(E, Green))")
    send(rig.ends[End.W], Sensor.CAR_WAITING)
    rig.context.wait_for("LaneOut(Light(E, Red))")


def test_max_green_counts_from_the_green_not_the_grant() -> None:
    # The grant spends GRANT_GAP_S on its way: a timer started by T24 would
    # turn E red that much too early.
    context = SteppedContext({"Out(E, RequestGreen)": GRANT_GAP_S})
    _assert_p4(_run(context, _drive_t24), "LaneOut(Light(E, Green))")


def test_max_green_does_not_start_before_the_green_is_logged() -> None:
    # Logging E's green takes LOG_DELAY_S (option a: the epoch is taken once
    # the transition's lines are logged, SPEC.md 2.2).
    context = SteppedContext({"LaneOut(Light(E, Green))": LOG_DELAY_S})
    _assert_p4(_run(context, _drive_t24), "LaneOut(Light(E, Green))")


def test_max_green_does_not_start_before_the_competing_request_is_logged() -> None:
    # T15: the later P4 event is W's accepted request, and logging it is slow.
    context = SteppedContext({"LaneIn(Request(W))": LOG_DELAY_S})
    _assert_p4(_run(context, _drive_t15), "LaneIn(Request(W))")
