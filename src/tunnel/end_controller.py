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
    Color,
    End,
    EndAction,
    EndInput,
    EndReport,
    FromEnd,
    LaneCommand,
    Light,
    Sensor,
)
from tunnel.run_context import RunContext


class EndPhase(Enum):
    IDLE = auto()
    REQUESTING = auto()
    GREEN = auto()
    ALARM = auto()


@dataclass(frozen=True)
class EndState:
    phase: EndPhase = EndPhase.IDLE
    waiting: int = 0
    """Cars at this end's stop line that have not entered yet (M1 invariant:
    >= 1 in Requesting and Green, 0 in Idle)."""


def step(state: EndState, message: EndInput) -> tuple[EndState, list[EndAction]]:  # noqa: PLR0911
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
            return EndState(EndPhase.GREEN, state.waiting), [Light(Color.GREEN)]
        case EndPhase.GREEN, Sensor.CAR_WAITING:
            # Implements: T4
            return EndState(EndPhase.GREEN, state.waiting + 1), []
        case EndPhase.GREEN, Sensor.ENTERED if state.waiting > 1:
            # Implements: T5
            return EndState(EndPhase.GREEN, state.waiting - 1), [EndReport.CAR_IN]
        case EndPhase.GREEN, Sensor.ENTERED if state.waiting == 1:
            # Implements: T6, D8
            actions: list[EndAction] = [EndReport.CAR_IN, Light(Color.RED), EndReport.RELEASED]
            return EndState(EndPhase.IDLE, 0), actions
        case EndPhase.GREEN, LaneCommand.REVOKE:
            # Implements: T7, D3 (waiting is unchanged: the cars still at the stop line ask again)
            actions = [Light(Color.RED), EndReport.RELEASED, EndReport.REQUEST]
            return EndState(EndPhase.REQUESTING, state.waiting), actions
        case EndPhase.IDLE, Sensor.ENTERED:
            # Implements: T8, P6, D12 (a car the waiting sensor missed drove in on red)
            return state, [EndReport.VIOLATION]
        case EndPhase.REQUESTING, Sensor.ENTERED:
            # Implements: T9, P6, D12 (a waiting car drove in on red)
            return state, [EndReport.VIOLATION]
        case EndPhase.IDLE | EndPhase.REQUESTING | EndPhase.GREEN, LaneCommand.ALL_RED:
            # Implements: T11, D10 (latched: Alarm ignores every message)
            return EndState(EndPhase.ALARM, state.waiting), [Light(Color.RED)]
        case EndPhase.IDLE | EndPhase.REQUESTING | EndPhase.GREEN, Sensor.EXITED:
            # Implements: T10 (internal transition of Operating)
            return state, [EndReport.CAR_OUT]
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
        coordinator: "queue.Queue[FromEnd]",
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
                    case Light():
                        send(self._hardware, action)
                    case EndReport():
                        send(self._coordinator, FromEnd(self._end, action))
                    case _:
                        assert_never(action)
