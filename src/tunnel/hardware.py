"""Fake hardware of one end: its sensors, its light, and the line of cars at
its stop line (TEST.md 3.2). It stands in for a real driver, and talks to the
controller only through the end's inbox.

Messages between the cars and the hardware are not logged (SPEC.md Table 4).
"""

import math
import queue
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import assert_never

from tunnel.inbox import POLL, receive, send
from tunnel.messages import (
    Color,
    End,
    EndInput,
    Entered,
    Exited,
    LaneInput,
    Light,
    Sensor,
    SirenCommand,
)
from tunnel.run_context import RunContext


@dataclass(frozen=True)
class HardwareConfig:
    """The fake environment's settings, in ms of real time (TEST.md 3.4)."""

    cross_ms: float
    """How long a car takes to cross the tunnel."""
    headway_ms: float
    """How long the first car in line takes to drive in once the light is green."""


class Fault(Enum):
    """What can go wrong with one car (TEST.md 3.2, "Faults, per car")."""

    STUCK = auto()
    """The car never leaves the tunnel: no `Exited` (E1)."""
    STALL = auto()
    """The car never drives in, and blocks the line behind it (A1, P4)."""
    SNEAKS = auto()
    """No `CarWaiting`: the car drives in at once, whatever the light (E2, T8)."""


@dataclass(frozen=True)
class RunsRed:
    """The car drives in `after_ms` (real time) after arriving, whatever the
    light (E2, T9). It does not overtake: if a car is still ahead of it then,
    it drives in as soon as it is first in line."""

    after_ms: float


type CarFault = Fault | RunsRed


@dataclass(frozen=True)
class Arrive:
    """Test driver -> hardware: a car reaches this end's stop line."""

    car: int
    fault: CarFault | None = None


@dataclass(frozen=True)
class _Waiting:
    """A car in the line at the stop line, and when it arrived (s)."""

    car: Arrive
    arrived_at: float


@dataclass(frozen=True)
class Handover:
    """Hardware -> other end's hardware: a car entered at `entered_at` (s) and
    will reach this end's exit."""

    car: int
    entered_at: float
    stuck: bool = False
    """The car never comes out, and blocks every car behind it (no overtaking)."""


type HardwareInput = Light | Arrive | Handover


class EndHardware:
    """One thread per end."""

    def __init__(  # noqa: PLR0913, PLR0917
        self,
        config: HardwareConfig,
        inbox: "queue.Queue[HardwareInput]",
        controller: "queue.Queue[EndInput]",
        coordinator: "queue.Queue[LaneInput]",
        end: End,
        context: RunContext,
    ) -> None:
        self._config = config
        self._inbox = inbox
        self._controller = controller
        self._coordinator = coordinator
        self._end = end
        self._context = context
        self._other: queue.Queue[HardwareInput] | None = None
        self._light = Color.RED
        self._green_at = 0.0
        self._line: deque[_Waiting] = deque()
        self._head_at = 0.0  # when the current first car in line became first
        self._exits: deque[tuple[float, int]] = deque()  # (exit time, car), in order

    def connect(self, other: "queue.Queue[HardwareInput]") -> None:
        """The other end's hardware, where cars that enter here come out."""
        self._other = other

    def run(self) -> None:
        while not self._context.stop.is_set():
            now = self._context.now()
            message = receive(self._inbox, min(POLL, self._next_event() - now))
            match message:
                case None:
                    pass  # no message: only the time moved on
                case Arrive(fault=Fault.SNEAKS):
                    # Missed by the waiting sensor; it drives past the line at once.
                    self._drive_in(message, self._context.now())
                case Arrive():
                    if not self._line:
                        self._head_at = self._context.now()
                    self._line.append(_Waiting(message, self._context.now()))
                    send(self._controller, Sensor.CAR_WAITING)
                case Light(color=color):
                    self._light = color
                    if color is Color.GREEN:
                        self._green_at = self._context.now()
                case Handover(car=car, entered_at=entered_at, stuck=stuck):
                    # A stuck car's exit never comes, and the exits are played in
                    # order, so no car behind it comes out either (SPEC 2.4).
                    exit_at = math.inf if stuck else entered_at + self._config.cross_ms / 1000
                    self._exits.append((exit_at, car))
                case _:
                    assert_never(message)
            self._play_cars()

    def _entry_time(self) -> float | None:
        """When the first car in line drives in: on green, `headway` after it is
        both first and facing green; a red-light runner, whatever the light;
        a stalled car, never."""
        if not self._line:
            return None
        head = self._line[0]
        match head.car.fault:
            case Fault.STALL:
                return None
            case RunsRed(after_ms=after_ms):
                return max(self._head_at, head.arrived_at + after_ms / 1000)
            case Fault.STUCK | Fault.SNEAKS | None:
                if self._light is not Color.GREEN:
                    return None
                return max(self._green_at, self._head_at) + self._config.headway_ms / 1000
            case _:
                assert_never(head.car.fault)

    def _next_event(self) -> float:
        times = [self._context.now() + POLL]
        if (entry := self._entry_time()) is not None:
            times.append(entry)
        if self._exits:
            times.append(self._exits[0][0])
        return min(times)

    def _play_cars(self) -> None:
        now = self._context.now()
        entry = self._entry_time()
        if entry is not None and now >= entry:
            # Times count from when the entry was due, not from when this thread
            # woke up: otherwise each car's small delay adds to the next one's,
            # and a long platoon drifts (S4: about 1 s of log time after 20 cars).
            car = self._line.popleft().car
            self._head_at = entry
            self._drive_in(car, entry)
        while self._exits and now >= self._exits[0][0]:
            self._exits.popleft()
            send(self._coordinator, Exited(self._end))

    def _drive_in(self, car: Arrive, entered_at: float) -> None:
        """The car passes the entry sensor and is handed to the other end's exit."""
        send(
            self._coordinator,
            Entered(self._end, reported=car.fault is not Fault.SNEAKS),
        )
        if self._other is None:
            raise RuntimeError("hardware not connected to the other end")
        send(self._other, Handover(car.car, entered_at, stuck=car.fault is Fault.STUCK))


class Siren:
    """The fake siren (TEST.md 3.2): it only records that the alarm sounded.
    The coordinator logs `LaneOut(Alarm)` when it sends the command (D9)."""

    def __init__(self, inbox: "queue.Queue[SirenCommand]", context: RunContext) -> None:
        self._inbox = inbox
        self._context = context
        self.sounding = False

    def run(self) -> None:
        while not self._context.stop.is_set():
            match receive(self._inbox, POLL):
                case None:
                    pass
                case SirenCommand.ALARM:
                    self.sounding = True
                case other:
                    assert_never(other)
