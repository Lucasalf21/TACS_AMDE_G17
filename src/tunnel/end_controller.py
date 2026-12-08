"""M1: the end controller (SPEC.md 3.3), one instance per end (W, E).

`step` only decides; `EndController` is the thread that logs and does what
was decided (D4, D9).
"""

import queue
from dataclasses import dataclass
from enum import Enum, auto
from typing import assert_never

from tunnel.hardware import HardwareInput
from tunnel.inbox import POLL, receive, send
from tunnel.messages import (
    CarEntered,
    Color,
    End,
    EndAction,
    EndInput,
    EndReport,
    FromEnd,
    LaneCommand,
    LaneInput,
    LightApplied,
    Sensor,
)
from tunnel.run_context import RunContext


class EndPhase(Enum):
    IDLE = auto()
    REQUESTING = auto()
    ACTIVATING = auto()
    GREEN = auto()
    RELEASING = auto()
    ALARM = auto()


@dataclass(frozen=True)
class EndState:
    phase: EndPhase = EndPhase.IDLE
    waiting: int = 0
    """Cars at this end's stop line that have not entered yet."""


def step(  # noqa: PLR0911, PLR0912
    state: EndState, message: EndInput
) -> tuple[EndState, list[EndAction]]:
    """M1's decision function: no I/O, threads, clock or logging (D4).
    One `case` and one `return` per transition, so it reads against Figure 5."""
    match state.phase, message:
        case EndPhase.IDLE, Sensor.CAR_WAITING:
            # Implements: T1
            return EndState(EndPhase.REQUESTING, 1), [EndReport.REQUEST]
        case EndPhase.REQUESTING, Sensor.CAR_WAITING:
            # Implements: T2
            return EndState(EndPhase.REQUESTING, state.waiting + 1), []
        case EndPhase.REQUESTING, LaneCommand.GRANTED:
            # Implements: T3
            return EndState(EndPhase.ACTIVATING, state.waiting), [EndReport.REQUEST_GREEN]
        case EndPhase.ACTIVATING, Sensor.CAR_WAITING:
            # Implements: T3a
            return EndState(EndPhase.ACTIVATING, state.waiting + 1), []
        case EndPhase.ACTIVATING, LightApplied(Color.GREEN):
            # Implements: T3b
            return EndState(EndPhase.GREEN, state.waiting), []
        case EndPhase.GREEN, Sensor.CAR_WAITING:
            # Implements: T4
            return EndState(EndPhase.GREEN, state.waiting + 1), []
        case EndPhase.GREEN, CarEntered(reported=True) if state.waiting > 1:
            # Implements: T5
            return EndState(EndPhase.GREEN, state.waiting - 1), []
        case EndPhase.GREEN, CarEntered(reported=False):
            # Implements: T5a
            return state, []
        case EndPhase.GREEN, CarEntered(reported=True) if state.waiting == 1:
            # Implements: T6
            return EndState(EndPhase.RELEASING, 0), [EndReport.REQUEST_RELEASE]
        case EndPhase.GREEN, LaneCommand.REVOKE:
            # Implements: T7
            return EndState(EndPhase.RELEASING, state.waiting), [EndReport.REQUEST_RELEASE]
        case EndPhase.RELEASING, Sensor.CAR_WAITING:
            # Implements: T7a
            return EndState(EndPhase.RELEASING, state.waiting + 1), []
        case EndPhase.RELEASING, CarEntered(reported=True) if state.waiting > 0:
            # Implements: T7b
            return EndState(EndPhase.RELEASING, state.waiting - 1), []
        case EndPhase.RELEASING, CarEntered(reported=False):
            # Implements: T7c
            return state, []
        case EndPhase.RELEASING, LightApplied(Color.RED):
            if state.waiting == 0:
                # Implements: T8a
                return EndState(EndPhase.IDLE, 0), []
            # Implements: T8b
            return EndState(EndPhase.REQUESTING, state.waiting), [EndReport.REQUEST]
        case (
            EndPhase.IDLE
            | EndPhase.REQUESTING
            | EndPhase.ACTIVATING
            | EndPhase.GREEN
            | EndPhase.RELEASING,
            LaneCommand.ALL_RED,
        ):
            # Implements: T11, D10 (latched: Alarm ignores every message)
            return EndState(EndPhase.ALARM, state.waiting), []
        case _:
            # Ignored (D5): logged by the thread, no output, no change of state.
            return state, []


class EndController:
    """The thread of one end. Logs what it receives from its hardware (`In`)
    and every output (`Out`), all of a transition's outputs before sending
    any of them (D9)."""

    def __init__(
        self,
        end: End,
        inbox: "queue.Queue[EndInput]",
        hardware: "queue.Queue[HardwareInput]",
        coordinator: "queue.Queue[LaneInput]",
        context: RunContext,
    ) -> None:
        self._end = end
        self._inbox = inbox
        self._hardware = hardware
        self._coordinator = coordinator
        self._context = context
        self._state = EndState()

    def run(self) -> None:
        while not self._context.stop.is_set():
            message = receive(self._inbox, POLL)
            if message is None:
                continue
            if isinstance(message, Sensor):
                self._context.log(f"In({self._end}, {message})")
            self._state, actions = step(self._state, message)
            for action in actions:
                self._context.log(f"Out({self._end}, {action})")
            for action in actions:
                match action:
                    case EndReport():
                        send(self._coordinator, FromEnd(self._end, action))
                    case _:
                        assert_never(action)
