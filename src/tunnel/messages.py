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
    REQUEST_GREEN = "RequestGreen"
    REQUEST_RELEASE = "RequestRelease"
    VIOLATION = "Violation"  # Legacy baseline-reproduction input.


class SirenCommand(_Logged):
    """Coordinator -> siren: sound the alarm (T25, T26)."""

    ALARM = "Alarm"


class Timer(_Logged):
    CROSS = "Cross"
    MAX_GREEN = "MaxGreen"


@dataclass(frozen=True)
class Light:
    """Coordinator -> hardware: set one end's light."""

    color: Color

    def __str__(self) -> str:
        return f"Light({self.color})"


@dataclass(frozen=True)
class LightAtEnd:
    """Coordinator -> hardware: set the modeled light at an identified end."""

    end: End
    color: Color

    def __str__(self) -> str:
        return f"Light({self.end}, {self.color})"


@dataclass(frozen=True)
class LightApplied:
    """Coordinator -> end: the modeled light change was committed by M2."""

    color: Color

    def __str__(self) -> str:
        return f"LightApplied({self.color})"


@dataclass(frozen=True)
class CarEntered:
    """Coordinator -> end: M2 accepted an entry observed by hardware."""

    reported: bool

    def __str__(self) -> str:
        suffix = "" if self.reported else ", unreported"
        return f"CarEntered({self.reported}{suffix})"


@dataclass(frozen=True)
class Entered:
    """Hardware -> coordinator: an entry observed at an end."""

    end: End
    reported: bool = True

    def __str__(self) -> str:
        suffix = "" if self.reported else ", unreported"
        return f"Entered({self.end}{suffix})"


@dataclass(frozen=True)
class Exited:
    """Hardware -> coordinator: an exit observed at an end."""

    end: End

    def __str__(self) -> str:
        return f"Exited({self.end})"


@dataclass(frozen=True)
class Violation:
    """Coordinator classification of an entry observed at a red light."""

    end: End

    def __str__(self) -> str:
        return f"Violation({self.end})"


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
    command: LaneCommand | LightApplied | CarEntered

    def __str__(self) -> str:
        match self.command:
            case LaneCommand():
                return f"{self.command}({self.end})"
            case LightApplied(color=color):
                return f"LightApplied({self.end}, {color})"
            case CarEntered(reported=True):
                return f"CarEntered({self.end})"
            case CarEntered(reported=False):
                return f"CarEntered({self.end}, unreported)"
            case _:
                raise AssertionError(f"unknown end command: {self.command!r}")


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


type EndInput = Sensor | LaneCommand | LightApplied | CarEntered
type EndAction = EndReport
type LaneInput = FromEnd | Entered | Exited | Timeout
type LaneAction = (
    ToEnd | LightAtEnd | Violation | StartTimer | StopTimer | ClearTimer | SirenCommand
)
