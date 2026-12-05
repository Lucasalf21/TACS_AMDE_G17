"""M2: the lane coordinator (SPEC.md 3.3). It owns the shared resource: the
lane's holder, the number of cars inside, and the queue of waiting ends.

`step` only decides; `LaneCoordinator` is the thread that logs, keeps the
timers (D11) and does what was decided (D4, D9).
"""

import queue
from collections import deque
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import assert_never

from tunnel.inbox import POLL, receive, send
from tunnel.messages import (
    ClearTimer,
    End,
    EndInput,
    EndReport,
    FromEnd,
    LaneAction,
    LaneCommand,
    LaneInput,
    SirenCommand,
    StartTimer,
    StopTimer,
    Timeout,
    Timer,
    ToEnd,
)
from tunnel.run_context import RunContext
from tunnel.times import Times


class LanePhase(Enum):
    FREE = auto()
    HELD = auto()
    DRAINING = auto()
    ALARM = auto()


@dataclass(frozen=True)
class LaneState:
    phase: LanePhase = LanePhase.FREE
    holder: End | None = None
    n: int = 0
    """Cars inside the tunnel (D1)."""
    queue: tuple[End, ...] = ()
    """Ends waiting for the lane, FIFO, without repeats (D7)."""


type Step = tuple[LaneState, list[LaneAction]]


def step(state: LaneState, message: LaneInput, times: Times) -> Step:  # noqa: PLR0911, PLR0912
    """M2's decision function: no I/O, threads, clock or logging (D4).
    `times` is constant for a run; it gives the durations of StartTimer.
    One `case` and one `return` per transition, so it reads against Figure 6."""
    match state.phase, message:
        case LanePhase.FREE, FromEnd(end=d, report=EndReport.REQUEST):
            # Implements: T12
            return replace(state, phase=LanePhase.HELD, holder=d), [ToEnd(d, LaneCommand.GRANTED)]
        case LanePhase.HELD, FromEnd(end=d, report=EndReport.CAR_IN) if d == state.holder:
            # Implements: T13, D1, D11
            return replace(state, n=state.n + 1), [StartTimer(Timer.CROSS, times.cross_timeout_ms)]
        case LanePhase.HELD, FromEnd(end=d, report=EndReport.CAR_OUT) if (
            d != state.holder and state.n > 0
        ):
            # Implements: T14, D1, D11
            return replace(state, n=state.n - 1), [StopTimer(Timer.CROSS)]
        case LanePhase.HELD, FromEnd(end=d, report=EndReport.REQUEST) if (
            d != state.holder and not state.queue
        ):
            # Implements: T15, D3, D7
            queued = replace(state, queue=(d,))
            return queued, [StartTimer(Timer.MAX_GREEN, times.max_green_ms)]
        case LanePhase.HELD, Timeout(timer=Timer.MAX_GREEN):
            # Implements: T16, D3
            assert state.holder is not None, "Held always has a holder"
            return state, [ToEnd(state.holder, LaneCommand.REVOKE)]
        case LanePhase.HELD, FromEnd(end=d, report=EndReport.RELEASED) if (
            d == state.holder and state.n > 0
        ):
            # Implements: T17
            drained = replace(state, phase=LanePhase.DRAINING, holder=None)
            return drained, [StopTimer(Timer.MAX_GREEN)]
        case LanePhase.HELD, FromEnd(end=d, report=EndReport.RELEASED) if (
            d == state.holder and state.n == 0
        ):
            # Implements: T18 (released after a Revoke with no car inside: the choice `empty`)
            empty, actions = _empty(replace(state, holder=None), times)
            return empty, [StopTimer(Timer.MAX_GREEN), *actions]
        case LanePhase.DRAINING, FromEnd(end=d, report=EndReport.REQUEST) if d not in state.queue:
            # Implements: T21, D7
            return replace(state, queue=(*state.queue, d)), []
        case LanePhase.DRAINING, FromEnd(report=EndReport.CAR_OUT) if state.n > 1:
            # Implements: T19, D11
            return replace(state, n=state.n - 1), [StopTimer(Timer.CROSS)]
        case LanePhase.DRAINING, FromEnd(report=EndReport.CAR_OUT) if state.n == 1:
            # Implements: T20, D11
            empty, actions = _empty(replace(state, n=0), times)
            return empty, [StopTimer(Timer.CROSS), *actions]
        case LanePhase.FREE | LanePhase.HELD | LanePhase.DRAINING, Timeout(timer=Timer.CROSS):
            # Implements: T25, P5, D10 (every timer stops: the deadline that fired was
            # only the oldest, so ClearTimer(Cross) removes the other cars' ones, S11)
            return LaneState(LanePhase.ALARM, state.holder, state.n, state.queue), _alarm()
        case LanePhase.FREE | LanePhase.HELD | LanePhase.DRAINING, FromEnd(
            report=EndReport.VIOLATION
        ):
            # Implements: T26, P6, P7, D10, D12 (the same outputs as T25: every timer stops)
            return LaneState(LanePhase.ALARM, state.holder, state.n, state.queue), _alarm()
        case _:
            # Ignored (D5): no output, no change of state.
            return state, []


def _alarm() -> list[LaneAction]:
    """The outputs of T25 and T26 (Figure 6), in order: stop every timer, both
    ends red, siren on (D10)."""
    return [
        ClearTimer(Timer.CROSS),
        StopTimer(Timer.MAX_GREEN),
        ToEnd(End.W, LaneCommand.ALL_RED),
        ToEnd(End.E, LaneCommand.ALL_RED),
        SirenCommand.ALARM,
    ]


def _empty(state: LaneState, times: Times) -> Step:
    """The choice `empty` of M2: no holder and no car inside."""
    match state.queue:
        case ():
            # Implements: T22
            return LaneState(LanePhase.FREE), []
        case (d,):
            # Implements: T23, D7
            held = LaneState(LanePhase.HELD, holder=d, n=state.n, queue=())
            return held, [ToEnd(d, LaneCommand.GRANTED)]
        case (d, e):
            # Implements: T24, D3, D7 (e waits in the queue: start MAX_GREEN for it)
            held = LaneState(LanePhase.HELD, holder=d, n=state.n, queue=(e,))
            return held, [
                ToEnd(d, LaneCommand.GRANTED),
                StartTimer(Timer.MAX_GREEN, times.max_green_ms),
            ]
        case _:
            # The queue holds at most both ends, without repeats (T15, T21).
            raise AssertionError(f"impossible queue: {state.queue}")


class LaneCoordinator:
    """The coordinator's thread. Logs every output (`LaneOut`) before acting on
    any of them, and its own timeouts (`LaneIn`) (D9). The ends log what they
    send it, so it does not log what it receives."""

    def __init__(
        self,
        times: Times,
        inbox: "queue.Queue[FromEnd]",
        ends: dict[End, "queue.Queue[EndInput]"],
        siren: "queue.Queue[SirenCommand]",
        context: RunContext,
    ) -> None:
        self._times = times
        self._inbox = inbox
        self._ends = ends
        self._siren = siren
        self._context = context
        self._state = LaneState()
        self._cross: deque[float] = deque()  # one deadline per car inside, oldest first (D11)
        self._max_green: float | None = None

    def run(self) -> None:
        while not self._context.stop.is_set():
            message = receive(self._inbox, min(POLL, self._next_deadline() - self._context.now()))
            if message is not None:
                self._handle(message)
            for timer in self._expired():
                self._context.log(f"LaneIn({Timeout(timer)})")
                self._handle(Timeout(timer))

    def _handle(self, message: LaneInput) -> None:
        self._state, actions = step(self._state, message, self._times)
        for action in actions:
            self._context.log(f"LaneOut({action})")
        for action in actions:
            match action:
                case ToEnd(end=end, command=command):
                    send(self._ends[end], command)
                case StartTimer(timer=timer, ms=ms):
                    self._start_timer(timer, self._context.now() + ms / 1000)
                case StopTimer(timer=timer):
                    self._stop_timer(timer)
                case ClearTimer(timer=timer):
                    self._clear_timer(timer)
                case SirenCommand():
                    send(self._siren, action)
                case _:
                    assert_never(action)

    def _start_timer(self, timer: Timer, deadline: float) -> None:
        match timer:
            case Timer.CROSS:
                self._cross.append(deadline)
            case Timer.MAX_GREEN:
                self._max_green = deadline
            case _:
                assert_never(timer)

    def _stop_timer(self, timer: Timer) -> None:
        """Removes the oldest deadline; nothing happens if the timer is not running."""
        match timer:
            case Timer.CROSS:
                if self._cross:
                    self._cross.popleft()
            case Timer.MAX_GREEN:
                self._max_green = None
            case _:
                assert_never(timer)

    def _clear_timer(self, timer: Timer) -> None:
        """Removes every deadline of the timer (D10, T25, T26)."""
        match timer:
            case Timer.CROSS:
                self._cross.clear()
            case Timer.MAX_GREEN:
                self._max_green = None
            case _:
                assert_never(timer)

    def _next_deadline(self) -> float:
        deadlines = [self._context.now() + POLL]
        if self._cross:
            deadlines.append(self._cross[0])
        if self._max_green is not None:
            deadlines.append(self._max_green)
        return min(deadlines)

    def _expired(self) -> list[Timer]:
        """The timers whose deadline has passed; each fires once."""
        now = self._context.now()
        expired: list[Timer] = []
        if self._cross and now >= self._cross[0]:
            self._cross.popleft()
            expired.append(Timer.CROSS)
        if self._max_green is not None and now >= self._max_green:
            self._max_green = None
            expired.append(Timer.MAX_GREEN)
        return expired
