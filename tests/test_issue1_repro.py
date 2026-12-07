"""Opt-in baseline repro for Issue #1: both outstanding-grant races.

Runs the real M1 (`EndController`) and M2 (`LaneCoordinator`) threads with their
normal `run()` loops and bounded `queue.Queue(maxsize=QUEUE)` inboxes, and
consumes `Light` and `SirenCommand.ALARM` commands directly from the
hardware/siren inboxes (without running `EndHardware` or `Siren` threads).
Forces two controlled schedules via queue/event synchronization (no sleeps) as
evidence of observable contract/D9 log failure:

(a) `Granted(W)` is outstanding, East records `Violation`, and West delivers
    `Light(Green)` *before* `Alarm` -> `safety_violations` detects P2 and P6.
(b) `Granted(W)` is outstanding, East records `Violation` and Coordinator
    logs `Alarm`, then West delivers `Light(Green)` *after* `Alarm` (FIFO
    delivery of `Granted(W)` ahead of `AllRed(W)`) -> `safety_violations`
    detects P2 and P7.

Opt-in so regular `pytest` collection stays green:
    ISSUE_1_REPRO=1 pytest tests/test_issue1_repro.py
    ISSUE_1_REPRO=1 REPEAT=10 pytest tests/test_issue1_repro.py
"""

# Verifies: P2, P6, P7, E2, T3, T8, T11, T12, T26

import os
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from log_checks import safety_violations

from tunnel.end_controller import EndController
from tunnel.hardware import HardwareInput
from tunnel.inbox import POLL, QUEUE, receive, send
from tunnel.lane_coordinator import LaneCoordinator
from tunnel.messages import (
    Color,
    End,
    EndInput,
    EndReport,
    FromEnd,
    LaneCommand,
    LaneInput,
    Light,
    Sensor,
    SirenCommand,
)
from tunnel.run_context import RunContext
from tunnel.system import JOIN_TIMEOUT
from tunnel.times import Times

_ENABLED = os.environ.get("ISSUE_1_REPRO") == "1"
_REPEAT = int(os.environ.get("REPEAT", "1"))
_SYNC_TIMEOUT = 5.0
_ROOT = Path(__file__).resolve().parent.parent
_EVIDENCE_DIR = _ROOT / "target" / "issue1_repro"

pytestmark = pytest.mark.skipif(
    not _ENABLED,
    reason="opt-in Issue #1 baseline repro (set ISSUE_1_REPRO=1)",
)


class _WatchedInbox[T](queue.Queue[T]):
    """Bounded `queue.Queue` that records sender thread IDs and optionally
    holds a matching message until a `threading.Event` is released."""

    def __init__(
        self,
        stop: threading.Event,
        hold_predicate: Callable[[T], bool] | None = None,
    ) -> None:
        super().__init__(maxsize=QUEUE)
        self._stop = stop
        self._hold_predicate = hold_predicate
        self.enqueued = threading.Event()
        self.released = threading.Event()
        self.sender_threads: list[int] = []

    def put(self, item: T, block: bool = True, timeout: float | None = None) -> None:
        super().put(item, block=block, timeout=timeout)
        self.sender_threads.append(threading.get_ident())
        if self._hold_predicate is not None and self._hold_predicate(item):
            self.enqueued.set()

    def get(self, block: bool = True, timeout: float | None = None) -> T:
        item = super().get(block=block, timeout=timeout)
        if self._hold_predicate is not None and self._hold_predicate(item):
            deadline = time.monotonic() + _SYNC_TIMEOUT
            while not self.released.is_set():
                if self._stop.is_set():
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"timed out waiting to release {item!r}")
                self.released.wait(timeout=min(POLL, remaining))
        return item


@dataclass(frozen=True)
class _Rig:
    context: RunContext
    lane_inbox: _WatchedInbox[LaneInput]
    w_inbox: _WatchedInbox[EndInput]
    e_inbox: _WatchedInbox[EndInput]
    w_hw_inbox: _WatchedInbox[HardwareInput]
    e_hw_inbox: _WatchedInbox[HardwareInput]
    siren_inbox: _WatchedInbox[SirenCommand]
    t_coord: threading.Thread
    t_west: threading.Thread
    t_east: threading.Thread


def _guarded(context: RunContext, name: str, run: Callable[[], None]) -> threading.Thread:
    def body() -> None:
        try:
            run()
        except Exception as error:
            context.fail(name, error)
            raise

    return threading.Thread(target=body, name=name, daemon=True)


def _start_rig(*, green_before_alarm: bool) -> _Rig:
    context = RunContext()
    hold_violation = (
        (lambda m: isinstance(m, FromEnd) and m == FromEnd(End.E, EndReport.VIOLATION))
        if green_before_alarm
        else None
    )
    lane_inbox = _WatchedInbox[LaneInput](context.stop, hold_predicate=hold_violation)
    w_inbox = _WatchedInbox[EndInput](
        context.stop, hold_predicate=lambda m: m == LaneCommand.GRANTED
    )
    e_inbox = _WatchedInbox[EndInput](context.stop)
    w_hw_inbox = _WatchedInbox[HardwareInput](context.stop)
    e_hw_inbox = _WatchedInbox[HardwareInput](context.stop)
    siren_inbox = _WatchedInbox[SirenCommand](context.stop)

    coordinator = LaneCoordinator(
        Times(),
        lane_inbox,
        {End.W: w_inbox, End.E: e_inbox},
        {End.W: w_hw_inbox, End.E: e_hw_inbox},
        siren_inbox,
        context,
    )
    west = EndController(End.W, w_inbox, w_hw_inbox, lane_inbox, context)
    east = EndController(End.E, e_inbox, e_hw_inbox, lane_inbox, context)

    t_coord = _guarded(context, "coordinator", coordinator.run)
    t_west = _guarded(context, "end-W", west.run)
    t_east = _guarded(context, "end-E", east.run)
    for thread in (t_coord, t_west, t_east):
        thread.start()

    return _Rig(
        context=context,
        lane_inbox=lane_inbox,
        w_inbox=w_inbox,
        e_inbox=e_inbox,
        w_hw_inbox=w_hw_inbox,
        e_hw_inbox=e_hw_inbox,
        siren_inbox=siren_inbox,
        t_coord=t_coord,
        t_west=t_west,
        t_east=t_east,
    )


def _assert_thread_provenance(rig: _Rig, main_ident: int) -> None:
    assert rig.context.failures() == []
    assert rig.t_coord.ident is not None
    assert rig.t_west.ident is not None
    assert rig.t_east.ident is not None
    assert set(rig.w_inbox.sender_threads) == {main_ident, rig.t_coord.ident}
    assert set(rig.e_inbox.sender_threads) == {main_ident, rig.t_coord.ident}
    assert set(rig.lane_inbox.sender_threads) == {rig.t_west.ident, rig.t_east.ident}
    assert set(rig.w_hw_inbox.sender_threads) == {rig.t_west.ident}
    assert set(rig.e_hw_inbox.sender_threads) == {rig.t_east.ident}
    assert set(rig.siren_inbox.sender_threads) == {rig.t_coord.ident}


def _run_schedule(*, green_before_alarm: bool) -> tuple[list[str], list[str]]:
    rig = _start_rig(green_before_alarm=green_before_alarm)
    threads = [rig.t_coord, rig.t_west, rig.t_east]
    main_ident = threading.get_ident()
    try:
        thread_idents = {thread.ident for thread in threads}
        assert len(thread_idents) == 3
        assert None not in thread_idents
        assert main_ident not in thread_idents

        # 1. West requests the lane; Coordinator logs Granted(W) and sends it to West.
        send(rig.w_inbox, Sensor.CAR_WAITING)
        assert rig.w_inbox.enqueued.wait(timeout=_SYNC_TIMEOUT)

        # 2. East records a red-entry Violation while Granted(W) is outstanding.
        send(rig.e_inbox, Sensor.ENTERED)

        if green_before_alarm:
            assert rig.lane_inbox.enqueued.wait(timeout=_SYNC_TIMEOUT)
            rig.w_inbox.released.set()
            assert receive(rig.w_hw_inbox, _SYNC_TIMEOUT) == Light(Color.GREEN)
            rig.lane_inbox.released.set()
            assert receive(rig.siren_inbox, _SYNC_TIMEOUT) == SirenCommand.ALARM
            assert receive(rig.w_hw_inbox, _SYNC_TIMEOUT) == Light(Color.RED)
            assert receive(rig.e_hw_inbox, _SYNC_TIMEOUT) == Light(Color.RED)
        else:
            assert receive(rig.siren_inbox, _SYNC_TIMEOUT) == SirenCommand.ALARM
            assert receive(rig.e_hw_inbox, _SYNC_TIMEOUT) == Light(Color.RED)
            rig.w_inbox.released.set()
            assert receive(rig.w_hw_inbox, _SYNC_TIMEOUT) == Light(Color.GREEN)
            assert receive(rig.w_hw_inbox, _SYNC_TIMEOUT) == Light(Color.RED)
    finally:
        rig.context.stop.set()
        for thread in threads:
            thread.join(JOIN_TIMEOUT)
        alive = [thread.name for thread in threads if thread.is_alive()]
        assert not alive, f"threads still running after stop: {alive}"

    _assert_thread_provenance(rig, main_ident)
    entries = rig.context.entries()
    texts = [entry.text for entry in entries]
    formatted = [f"{entry.text:<40}# {round(entry.time * 1000)} ms" for entry in entries]
    return texts, formatted


@pytest.mark.parametrize("run_number", range(_REPEAT))
def test_outstanding_grant_green_before_alarm_breaks_p2_and_p6(run_number: int) -> None:
    texts, formatted = _run_schedule(green_before_alarm=True)
    _EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (_EVIDENCE_DIR / f"schedule_a_run{run_number}.actual.txt").write_text(
        "".join(f"{line}\n" for line in formatted), encoding="utf-8"
    )
    violations = safety_violations(texts)
    assert [v.split(",", 1)[0] for v in violations] == ["P2", "P6"], violations


@pytest.mark.parametrize("run_number", range(_REPEAT))
def test_outstanding_grant_green_after_alarm_breaks_p2_and_p7(run_number: int) -> None:
    texts, formatted = _run_schedule(green_before_alarm=False)
    _EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (_EVIDENCE_DIR / f"schedule_b_run{run_number}.actual.txt").write_text(
        "".join(f"{line}\n" for line in formatted), encoding="utf-8"
    )
    violations = safety_violations(texts)
    assert [v.split(",", 1)[0] for v in violations] == ["P2", "P7"], violations
