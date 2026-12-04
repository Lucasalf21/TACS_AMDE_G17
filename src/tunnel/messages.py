"""Messages between the components (SPEC.md, Table 4).

`str()` of each message is its form in the event log. Messages between the
cars and the fake hardware are not logged, and live in `hardware.py`.
"""

# Implements: Table 4 (messages and their log form), D9

from dataclasses import dataclass
from enum import Enum


class _Logged(Enum):
    """An enum whose value is its form in the log."""

    def __str__(self) -> str:
        return str(self.value)


class End(_Logged):
    W = "W"
    E = "E"


class Color(_Logged):
    GREEN = "Green"
    RED = "Red"


class Sensor(_Logged):
    """Hardware -> end: one event per car and sensor."""

    CAR_WAITING = "CarWaiting"
    ENTERED = "Entered"
    EXITED = "Exited"


class LaneCommand(_Logged):
    """Coordinator -> end."""

    GRANTED = "Granted"
    REVOKE = "Revoke"
    ALL_RED = "AllRed"


class EndReport(_Logged):
    """End -> coordinator (the coordinator learns the sender from `FromEnd`)."""

    REQUEST = "Request"
    RELEASED = "Released"
    CAR_IN = "CarIn"
    CAR_OUT = "CarOut"
    VIOLATION = "Violation"


class SirenCommand(_Logged):
    """Coordinator -> siren: sound the alarm (T25, T26)."""

    ALARM = "Alarm"


class Timer(_Logged):
    CROSS = "Cross"
    MAX_GREEN = "MaxGreen"


@dataclass(frozen=True)
class Light:
    """End -> hardware: set this end's light."""

    color: Color

    def __str__(self) -> str:
        return f"Light({self.color})"


@dataclass(frozen=True)
class FromEnd:
    """End -> coordinator: a report, with its sender. Logged by the end (D9)."""

    end: End
    report: EndReport

    def __str__(self) -> str:
        return f"{self.report}({self.end})"


@dataclass(frozen=True)
class ToEnd:
    """Coordinator -> end: a command for one end."""

    end: End
    command: LaneCommand

    def __str__(self) -> str:
        return f"{self.command}({self.end})"


@dataclass(frozen=True)
class StartTimer:
    """Coordinator -> its timer: add a deadline `ms` from now (D11)."""

    timer: Timer
    ms: int

    def __str__(self) -> str:
        return f"StartTimer({self.timer}, {self.ms})"


@dataclass(frozen=True)
class StopTimer:
    """Coordinator -> its timer: remove the oldest deadline (no effect if none)."""

    timer: Timer

    def __str__(self) -> str:
        return f"StopTimer({self.timer})"


@dataclass(frozen=True)
class ClearTimer:
    """Coordinator -> its timer: remove every deadline (the alarm latched, D10)."""

    timer: Timer

    def __str__(self) -> str:
        return f"ClearTimer({self.timer})"


@dataclass(frozen=True)
class Timeout:
    """Timer -> coordinator: the oldest deadline passed."""

    timer: Timer

    def __str__(self) -> str:
        return f"Timeout({self.timer})"


type EndInput = Sensor | LaneCommand
type EndAction = Light | EndReport
type LaneInput = FromEnd | Timeout
type LaneAction = ToEnd | StartTimer | StopTimer | ClearTimer | SirenCommand
