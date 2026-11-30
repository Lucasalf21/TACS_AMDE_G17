"""Fake hardware of one end: its sensors, its light, and the line of cars at
its stop line (TEST.md 3.2). It stands in for a real driver, and talks to the
controller only through the end's inbox.

Messages between the cars and the hardware are not logged (SPEC.md Table 4).
"""

import queue
from collections import deque
from dataclasses import dataclass
from typing import assert_never

from tunnel.inbox import POLL, receive, send
from tunnel.messages import Color, EndInput, Light, Sensor
from tunnel.run_context import RunContext


@dataclass(frozen=True)
class HardwareConfig:
    """The fake environment's settings, in ms of real time (TEST.md 3.4)."""

    cross_ms: float
    """How long a car takes to cross the tunnel."""
    headway_ms: float
    """How long the first car in line takes to drive in once the light is green."""


@dataclass(frozen=True)
class Arrive:
    """Test driver -> hardware: a car reaches this end's stop line."""

    car: int


@dataclass(frozen=True)
class Handover:
    """Hardware -> other end's hardware: a car entered at `entered_at` (s) and
    will reach this end's exit."""

    car: int
    entered_at: float


type HardwareInput = Light | Arrive | Handover


class EndHardware:
    """One thread per end."""

    def __init__(
        self,
        config: HardwareConfig,
        inbox: "queue.Queue[HardwareInput]",
        controller: "queue.Queue[EndInput]",
        context: RunContext,
    ) -> None:
        self._config = config
        self._inbox = inbox
        self._controller = controller
        self._context = context
        self._other: queue.Queue[HardwareInput] | None = None
        self._light = Color.RED
        self._green_at = 0.0
        self._line: deque[int] = deque()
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
                case Arrive(car=car):
                    if not self._line:
                        self._head_at = self._context.now()
                    self._line.append(car)
                    send(self._controller, Sensor.CAR_WAITING)
                case Light(color=color):
                    self._light = color
                    if color is Color.GREEN:
                        self._green_at = self._context.now()
                case Handover(car=car, entered_at=entered_at):
                    self._exits.append((entered_at + self._config.cross_ms / 1000, car))
                case _:
                    assert_never(message)
            self._play_cars()

    def _entry_time(self) -> float | None:
        """When the first car in line drives in, if the light is green."""
        if self._light is not Color.GREEN or not self._line:
            return None
        return max(self._green_at, self._head_at) + self._config.headway_ms / 1000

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
            car = self._line.popleft()
            self._head_at = now
            send(self._controller, Sensor.ENTERED)
            if self._other is None:
                raise RuntimeError("hardware not connected to the other end")
            send(self._other, Handover(car, now))
        while self._exits and now >= self._exits[0][0]:
            self._exits.popleft()
            send(self._controller, Sensor.EXITED)
