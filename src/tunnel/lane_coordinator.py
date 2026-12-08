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

from tunnel.hardware import HardwareInput
from tunnel.inbox import POLL, receive, send
from tunnel.messages import (
    CarEntered,
    ClearTimer,
    Color,
    End,
    EndInput,
    EndReport,
    Entered,
    Exited,
    FromEnd,
    LaneAction,
    LaneCommand,
    LaneInput,
    Light,
    LightApplied,
    LightAtEnd,
    SirenCommand,
    StartTimer,
    StopTimer,
    Timeout,
    Timer,
    ToEnd,
    Violation,
)
from tunnel.run_context import RunContext
from tunnel.times import Times


class LanePhase(Enum):
    FREE = auto()
    GRANT_PENDING = auto()
    ACTIVE = auto()
    CLOSING = auto()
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
    expected_exit: End | None = None
    light_w: Color = Color.RED
    light_e: Color = Color.RED

    def light(self, end: End) -> Color:
        return self.light_w if end is End.W else self.light_e

    def with_light(self, end: End, color: Color) -> "LaneState":
        return replace(
            self,
            light_w=color if end is End.W else self.light_w,
            light_e=color if end is End.E else self.light_e,
        )


type Step = tuple[LaneState, list[LaneAction]]


def other(end: End) -> End:
    return End.E if end is End.W else End.W


def step(state: LaneState, message: LaneInput, times: Times) -> Step:  # noqa: PLR0911, PLR0912
    """M2's decision function: no I/O, threads, clock or logging (D4).
    `times` is constant for a run; it gives the durations of StartTimer.
    One `case` and one `return` per transition, so it reads against Figure 6."""
    match state.phase, message:
        case LanePhase.FREE, FromEnd(end=d, report=EndReport.REQUEST):
            # Implements: T12
            return replace(state, phase=LanePhase.GRANT_PENDING, holder=d), [
                ToEnd(d, LaneCommand.GRANTED)
            ]
        case LanePhase.GRANT_PENDING, FromEnd(end=d, report=EndReport.REQUEST_GREEN) if (
            d == state.holder
        ):
            # Implements: T12a, P1, P2, P7
            lights = replace(
                state,
                phase=LanePhase.ACTIVE,
                light_w=Color.GREEN if d is End.W else state.light_w,
                light_e=Color.GREEN if d is End.E else state.light_e,
            )
            actions: list[LaneAction] = [
                LightAtEnd(d, Color.GREEN),
                ToEnd(d, LightApplied(Color.GREEN)),
            ]
            if state.queue:
                actions.append(StartTimer(Timer.MAX_GREEN, times.max_green_ms))
            return lights, actions
        case LanePhase.GRANT_PENDING, FromEnd(end=d, report=EndReport.REQUEST) if (
            d != state.holder and d not in state.queue
        ):
            # Implements: T12b
            return replace(state, queue=(*state.queue, d)), []
        case LanePhase.ACTIVE, Entered(end=d, reported=reported) if (
            d == state.holder and state.light(d) is Color.GREEN
        ):
            # Implements: T13, D1, D11
            return replace(state, n=state.n + 1), [
                StartTimer(Timer.CROSS, times.cross_timeout_ms),
                ToEnd(d, CarEntered(reported)),
            ]
        case LanePhase.ACTIVE, Exited(end=d) if d != state.holder and state.n > 0:
            # Implements: T14, D1, D11
            return replace(state, n=state.n - 1), [StopTimer(Timer.CROSS)]
        case LanePhase.ACTIVE, FromEnd(end=d, report=EndReport.REQUEST) if (
            d != state.holder and not state.queue
        ):
            # Implements: T15, D3, D7
            queued = replace(state, queue=(d,))
            return queued, [StartTimer(Timer.MAX_GREEN, times.max_green_ms)]
        case LanePhase.ACTIVE, Timeout(timer=Timer.MAX_GREEN):
            # Implements: T16, D3
            assert state.holder is not None, "Held always has a holder"
            holder = state.holder
            closed = replace(state.with_light(holder, Color.RED), phase=LanePhase.CLOSING)
            return closed, [
                ToEnd(holder, LaneCommand.REVOKE),
                LightAtEnd(holder, Color.RED),
                ToEnd(holder, LightApplied(Color.RED)),
            ]
        case LanePhase.ACTIVE, FromEnd(end=d, report=EndReport.REQUEST_RELEASE) if (
            d == state.holder and state.n > 0
        ):
            # Implements: T17
            drained = replace(
                state.with_light(d, Color.RED),
                phase=LanePhase.DRAINING,
                holder=None,
                expected_exit=other(d),
            )
            return drained, [
                StopTimer(Timer.MAX_GREEN),
                LightAtEnd(d, Color.RED),
                ToEnd(d, LightApplied(Color.RED)),
            ]
        case LanePhase.ACTIVE, FromEnd(end=d, report=EndReport.REQUEST_RELEASE) if (
            d == state.holder and state.n == 0
        ):
            # Implements: T18 (released after a Revoke with no car inside: the choice `empty`)
            empty, actions = _empty(replace(state.with_light(d, Color.RED), holder=None), times)
            return empty, [
                StopTimer(Timer.MAX_GREEN),
                LightAtEnd(d, Color.RED),
                ToEnd(d, LightApplied(Color.RED)),
                *actions,
            ]
        case LanePhase.CLOSING, Exited(end=d) if d != state.holder and state.n > 0:
            # Implements: T16a
            return replace(state, n=state.n - 1), [StopTimer(Timer.CROSS)]
        case LanePhase.CLOSING, FromEnd(end=d, report=EndReport.REQUEST) if (
            d != state.holder and d not in state.queue
        ):
            # Implements: T16b
            return replace(state, queue=(*state.queue, d)), []
        case LanePhase.CLOSING, FromEnd(end=d, report=EndReport.REQUEST_RELEASE) if (
            d == state.holder and state.n > 0
        ):
            # Implements: T17c
            return replace(state, phase=LanePhase.DRAINING, holder=None, expected_exit=other(d)), []
        case LanePhase.CLOSING, FromEnd(end=d, report=EndReport.REQUEST_RELEASE) if (
            d == state.holder and state.n == 0
        ):
            # Implements: T18c
            return _empty(replace(state, holder=None), times)
        case LanePhase.DRAINING, FromEnd(end=d, report=EndReport.REQUEST) if d not in state.queue:
            # Implements: T21, D7
            return replace(state, queue=(*state.queue, d)), []
        case LanePhase.DRAINING, Exited(end=d) if d == state.expected_exit and state.n > 1:
            # Implements: T19, D11
            return replace(state, n=state.n - 1), [StopTimer(Timer.CROSS)]
        case LanePhase.DRAINING, Exited(end=d) if d == state.expected_exit and state.n == 1:
            # Implements: T20, D11
            empty, actions = _empty(replace(state, n=0, expected_exit=None), times)
            return empty, [StopTimer(Timer.CROSS), *actions]
        case (
            LanePhase.FREE
            | LanePhase.GRANT_PENDING
            | LanePhase.ACTIVE
            | LanePhase.CLOSING
            | LanePhase.DRAINING,
            Timeout(timer=Timer.CROSS),
        ):
            # Implements: T25, P5, D10 (every timer stops: the deadline that fired was
            # only the oldest, so ClearTimer(Cross) removes the other cars' ones, S11)
            return replace(state, phase=LanePhase.ALARM), _alarm()
        case (
            LanePhase.FREE
            | LanePhase.GRANT_PENDING
            | LanePhase.ACTIVE
            | LanePhase.CLOSING
            | LanePhase.DRAINING,
            Entered(end=d, reported=reported),
        ) if state.light(d) is Color.RED:
            # Implements: T26, P6, P7, D10, D12
            alarm_state = replace(state, phase=LanePhase.ALARM, n=state.n + 1)
            return alarm_state, [Violation(d), *_alarm()]
        case _:
            # Ignored (D5): no output, no change of state.
            return state, []


def _alarm() -> list[LaneAction]:
    """The outputs of T25 and T26 (Figure 6), in order: stop every timer, both
    ends red, siren on (D10)."""
    return [
        ClearTimer(Timer.CROSS),
        StopTimer(Timer.MAX_GREEN),
        LightAtEnd(End.W, Color.RED),
        LightAtEnd(End.E, Color.RED),
        ToEnd(End.W, LaneCommand.ALL_RED),
        ToEnd(End.E, LaneCommand.ALL_RED),
        SirenCommand.ALARM,
    ]


def _empty(state: LaneState, times: Times) -> Step:
    """The choice `empty` of M2: no holder and no car inside."""
    match state.queue:
        case ():
            # Implements: T22
            return replace(state, phase=LanePhase.FREE, holder=None, expected_exit=None), []
        case (d,):
            # Implements: T23, D7
            held = replace(
                state, phase=LanePhase.GRANT_PENDING, holder=d, queue=(), expected_exit=None
            )
            return held, [ToEnd(d, LaneCommand.GRANTED)]
        case (d, e):
            # Implements: T24, D3, D7, D14 (e waits in the queue; MAX_GREEN starts with
            # d's green, in T12a, not with the grant)
            held = replace(
                state, phase=LanePhase.GRANT_PENDING, holder=d, queue=(e,), expected_exit=None
            )
            return held, [ToEnd(d, LaneCommand.GRANTED)]
        case _:
            # The queue holds at most both ends, without repeats (T15, T21).
            raise AssertionError(f"impossible queue: {state.queue}")


class LaneCoordinator:
    """The coordinator's thread. Logs every output (`LaneOut`) before acting on
    any of them, and its own timeouts (`LaneIn`) (D9). The ends log what they
    send it, so it does not log what it receives."""

    def __init__(  # noqa: PLR0913, PLR0917
        self,
        times: Times,
        inbox: "queue.Queue[LaneInput]",
        ends: dict[End, "queue.Queue[EndInput]"],
        hardware: dict[End, "queue.Queue[HardwareInput]"],
        siren: "queue.Queue[SirenCommand]",
        context: RunContext,
    ) -> None:
        self._times = times
        self._inbox = inbox
        self._ends = ends
        self._hardware = hardware
        self._siren = siren
        self._context = context
        self._state = LaneState()
        self._cross: deque[float] = deque()  # one deadline per car inside, oldest first (D11)
        self._max_green: float | None = None

    def run(self) -> None:
        pending: LaneInput | None = None
        while not self._context.stop.is_set():
            if pending is None:
                due = self._due_timer(self._context.now())
                if due is not None:
                    timer, deadline = due
                    self._context.log(f"LaneIn({Timeout(timer)})")
                    self._handle(Timeout(timer), deadline)
                    continue
                pending = receive(
                    self._inbox, min(POLL, self._next_deadline() - self._context.now())
                )
                if pending is None:
                    continue
            due = self._due_timer(self._context.now())
            if due is not None:
                timer, deadline = due
                self._context.log(f"LaneIn({Timeout(timer)})")
                self._handle(Timeout(timer), deadline)
                continue
            message = pending
            pending = None
            self._handle(message, self._context.now())

    def _handle(  # noqa: PLR0912
        self, message: LaneInput, observed_at: float | None = None
    ) -> None:
        match message:
            case FromEnd(report=EndReport.REQUEST | EndReport.REQUEST_GREEN):
                self._context.log(f"LaneIn({message})")
            case Entered() | Exited():
                self._context.log(f"LaneIn({message})")
            case _:
                pass
        self._state, actions = step(self._state, message, self._times)
        action_time = self._context.now() if observed_at is None else observed_at
        for action in actions:
            self._context.log(f"LaneOut({action})")
        # Implements: P4 (SPEC 2.2, P4 overlap epoch; issue #3): the green timer
        # counts from once the lines P4 is measured from are in the log.
        logged_at = self._context.now()
        for action in actions:
            match action:
                case ToEnd(end=end, command=command):
                    send(self._ends[end], command)
                case LightAtEnd(end=end, color=color):
                    send(self._hardware[end], Light(color))
                case Violation():
                    pass
                case StartTimer(timer=timer, ms=ms):
                    epoch = logged_at if timer is Timer.MAX_GREEN else action_time
                    self._start_timer(timer, epoch + ms / 1000)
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

    def _due_timer(self, now: float) -> tuple[Timer, float] | None:
        """Pop one due timer, giving Cross priority at a common deadline."""
        if self._cross and now >= self._cross[0]:
            return Timer.CROSS, self._cross.popleft()
        if self._max_green is not None and now >= self._max_green:
            deadline = self._max_green
            self._max_green = None
            return Timer.MAX_GREEN, deadline
        return None
