"""Issue #2 acceptance tests for the outstanding-grant alarm races.

These tests keep the real M1 and M2 run loops and use bounded queues plus
events to force the two causal schedules described by TEST.md S13 and S14.
"""

import queue
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from tunnel.end_controller import EndController
from tunnel.hardware import HardwareInput
from tunnel.inbox import QUEUE, send
from tunnel.lane_coordinator import LaneCoordinator
from tunnel.messages import (
    End,
    EndInput,
    EndReport,
    Entered,
    Exited,
    FromEnd,
    LaneCommand,
    LaneInput,
    Sensor,
    SirenCommand,
)
from tunnel.run_context import LogEntry, RunContext
from tunnel.system import JOIN_TIMEOUT
from tunnel.times import Times

ROOT = Path(__file__).resolve().parent.parent
TRACECHECK = ROOT / "tracecheck" / "tracecheck.py"
ORACLES = ROOT / "docs" / "reviews" / "issue-1-oracles"
SYNC_TIMEOUT = 5.0


class WatchedQueue[T](queue.Queue[T]):
    """A bounded queue with test-only enqueue and dequeue gates."""

    def __init__(  # noqa: PLR0913
        self,
        *,
        hold: Callable[[T], bool] | None = None,
        held: threading.Event | None = None,
        enqueued: threading.Event | None = None,
        watch: Callable[[T], bool] | None = None,
        released: threading.Event | None = None,
        release_after_put: threading.Event | None = None,
    ) -> None:
        super().__init__(maxsize=QUEUE)
        self._hold = hold
        self._held = held
        self._enqueued = enqueued
        self._watch = watch
        self._release_after_put = release_after_put
        self._released = released

    def put(self, item: T, block: bool = True, timeout: float | None = None) -> None:
        super().put(item, block=block, timeout=timeout)
        if self._enqueued is not None and (self._watch is None or self._watch(item)):
            self._enqueued.set()
        if self._release_after_put is not None:
            self._release_after_put.set()

    def get(self, block: bool = True, timeout: float | None = None) -> T:
        item = super().get(block=block, timeout=timeout)
        if self._hold is not None and self._hold(item):
            if self._held is not None:
                self._held.set()
            if self._released is None or not self._released.wait(timeout=SYNC_TIMEOUT):
                raise TimeoutError(f"timed out waiting to release {item!r}")
        return item


class GateContext(RunContext):
    """Pauses M2 after one committed log line, outside the log lock."""

    def __init__(self, pause_after: str | None = None) -> None:
        super().__init__()
        self.pause_after = pause_after
        self.paused = threading.Event()
        self.resume = threading.Event()
        self.request_received = threading.Event()
        self.exit_received = threading.Event()

    def log(self, text: str) -> None:
        super().log(text)
        if text == "LaneOut(AllRed(E))" and self.pause_after == text:
            self.paused.set()
            if not self.resume.wait(timeout=SYNC_TIMEOUT):
                raise TimeoutError("timed out waiting to resume T26")
        if text == "LaneIn(RequestGreen(W))":
            self.request_received.set()
        if text == "LaneIn(Exited(W))":
            self.exit_received.set()


def guarded(context: RunContext, name: str, run: Callable[[], None]) -> threading.Thread:
    def body() -> None:
        try:
            run()
        except Exception as error:
            context.fail(name, error)
            raise

    return threading.Thread(target=body, name=name, daemon=True)


def run_race(*, after_siren: bool) -> list[LogEntry]:
    context = GateContext(pause_after="LaneOut(AllRed(E))" if not after_siren else None)
    grant_ready = threading.Event()
    grant_released = threading.Event()
    request_enqueued = threading.Event()

    lane_inbox: WatchedQueue[LaneInput] = WatchedQueue(
        enqueued=request_enqueued,
        watch=lambda message: message == FromEnd(End.W, EndReport.REQUEST_GREEN),
    )
    w_inbox: WatchedQueue[EndInput] = WatchedQueue(
        hold=lambda message: message is LaneCommand.GRANTED,
        held=grant_ready,
        released=grant_released,
    )
    e_inbox: WatchedQueue[EndInput] = WatchedQueue()
    w_hardware: WatchedQueue[HardwareInput] = WatchedQueue()
    e_hardware: WatchedQueue[HardwareInput] = WatchedQueue()
    siren_released = threading.Event()
    siren = WatchedQueue[SirenCommand](
        enqueued=siren_released,
        release_after_put=grant_released if after_siren else None,
    )

    coordinator = LaneCoordinator(
        Times(),
        lane_inbox,
        {End.W: w_inbox, End.E: e_inbox},
        {End.W: w_hardware, End.E: e_hardware},
        siren,
        context,
    )
    west = EndController(End.W, w_inbox, w_hardware, lane_inbox, context)
    east = EndController(End.E, e_inbox, e_hardware, lane_inbox, context)
    threads = [
        guarded(context, "coordinator", coordinator.run),
        guarded(context, "end-W", west.run),
        guarded(context, "end-E", east.run),
    ]
    for thread in threads:
        thread.start()

    try:
        send(w_inbox, Sensor.CAR_WAITING)
        assert grant_ready.wait(timeout=SYNC_TIMEOUT)
        send(lane_inbox, Entered(End.E, reported=False))

        if after_siren:
            assert siren_released.wait(timeout=SYNC_TIMEOUT)
        else:
            assert context.paused.wait(timeout=SYNC_TIMEOUT)
            grant_released.set()
            assert request_enqueued.wait(timeout=SYNC_TIMEOUT)
            context.resume.set()

        assert context.request_received.wait(timeout=SYNC_TIMEOUT)
        send(lane_inbox, Exited(End.W))
        assert context.exit_received.wait(timeout=SYNC_TIMEOUT)
        assert context.failures() == []
    finally:
        context.stop.set()
        for thread in threads:
            thread.join(JOIN_TIMEOUT)
        assert not [thread.name for thread in threads if thread.is_alive()]

    return context.entries()


@pytest.mark.parametrize(
    ("name", "after_siren"),
    [
        ("s13_before_siren_attempt", False),
        ("s14_after_siren_attempt", True),
    ],
)
def test_outstanding_grant_is_ignored_in_alarm(name: str, after_siren: bool) -> None:
    entries = run_race(after_siren=after_siren)
    actual = ROOT / "target" / f"{name}.actual.txt"
    actual.parent.mkdir(parents=True, exist_ok=True)
    actual.write_text(
        "".join(f"{entry.text:<55} # {round(entry.time * 1000)} ms\n" for entry in entries),
        encoding="utf-8",
    )
    expected = ORACLES / f"{name}.expected.txt"
    result = subprocess.run(
        [
            "python3",
            str(TRACECHECK),
            str(expected),
            str(actual),
            "--slack",
            "1000",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"tracecheck:\n{result.stdout}{result.stderr}"
