"""Test driver (TEST.md 3.1-3.3): parses a scenario file, plays the cars'
arrivals on the test's own thread, and returns the log in real (log) time.

The system and the environment run SPEED times faster; this driver gives
them the shorter times and converts the log back (AGENTS.md).
"""

import re
from dataclasses import dataclass
from pathlib import Path

from tunnel.hardware import CarFault, Fault, HardwareConfig, RunsRed
from tunnel.inbox import POLL
from tunnel.messages import End
from tunnel.run_context import RunContext
from tunnel.system import start
from tunnel.times import MAX_GREEN_MS, Times

SPEED = 10
"""The system and the environment run 10x faster (TEST.md 3.4)."""

QUIET_MS = MAX_GREEN_MS + 2_000
"""Log time: the run ends after this long with no new log line (TEST.md 3.2)."""

DEFAULT_CROSS_MS = 10_500
"""Fake crossing time, "about CROSS" (TEST.md 3.3)."""

DEFAULT_HEADWAY_MS = 2_000
"""Time for the first car in line to drive in (TEST.md 3.3)."""


@dataclass(frozen=True)
class Arrival:
    car: int
    at_ms: int
    end: End
    fault: CarFault | None = None
    """`RunsRed` in log time (ms); `run` scales it."""


@dataclass(frozen=True)
class Scenario:
    name: str
    cross_ms: int
    headway_ms: int
    arrivals: tuple[Arrival, ...]


_SETTING = re.compile(r"(cross|headway)\s*=\s*(\d+)")
_CAR = re.compile(
    r"car\s+(\d+)\s+at\s+(\d+)\s+from\s+([we])"
    r"(?:\s+(stuck|stall|sneaks|runs_red\s+(\d+)))?"
)
_CARS = re.compile(r"cars\s+(\d+)-(\d+)\s+at\s+(\d+)\s+every\s+(\d+)\s+from\s+([we])")
_ENDS = {"w": End.W, "e": End.E}
_FAULTS = {"stuck": Fault.STUCK, "stall": Fault.STALL, "sneaks": Fault.SNEAKS}


def parse(path: Path) -> Scenario:
    """Reads a scenario file (TEST.md 3.3). Any line it does not know is an error."""
    settings = {"cross": DEFAULT_CROSS_MS, "headway": DEFAULT_HEADWAY_MS}
    arrivals: list[Arrival] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if m := _SETTING.fullmatch(line):
            settings[m.group(1)] = int(m.group(2))
        elif m := _CAR.fullmatch(line):
            fault = _fault(m.group(4), m.group(5))
            arrivals.append(Arrival(int(m.group(1)), int(m.group(2)), _ENDS[m.group(3)], fault))
        elif m := _CARS.fullmatch(line):
            first, last, at_ms, every_ms = (int(m.group(i)) for i in range(1, 5))
            arrivals += [
                Arrival(car, at_ms + (car - first) * every_ms, _ENDS[m.group(5)])
                for car in range(first, last + 1)
            ]
        else:
            raise ValueError(f"{path}, line {number}: cannot parse {line!r}")
    arrivals.sort(key=lambda arrival: arrival.at_ms)
    return Scenario(path.stem, settings["cross"], settings["headway"], tuple(arrivals))


def _fault(word: str | None, runs_red_ms: str | None) -> CarFault | None:
    """`stuck`, `stall`, `sneaks` or `runs_red <ms>` (TEST.md 3.3)."""
    if word is None:
        return None
    if runs_red_ms is not None:
        return RunsRed(int(runs_red_ms))
    return _FAULTS[word]


def _scaled(fault: CarFault | None, speed: int) -> CarFault | None:
    """A red-light runner's delay runs SPEED times faster, like every other time."""
    match fault:
        case RunsRed(after_ms=after_ms):
            return RunsRed(after_ms / speed)
        case _:
            return fault


@dataclass(frozen=True)
class LogLine:
    ms: int
    """Log (real) time, in ms since the start of the run."""
    text: str


def run(scenario: Scenario, speed: int = SPEED) -> list[LogLine]:
    """Runs one scenario on the real threads and returns its log, in log time."""
    context = RunContext()
    config = HardwareConfig(scenario.cross_ms / speed, scenario.headway_ms / speed)
    system = start(Times().scaled(speed), config, context)
    try:
        for arrival in scenario.arrivals:
            delay = arrival.at_ms / 1000 / speed - context.now()
            if delay > 0 and context.stop.wait(delay):
                break  # a thread failed: stop playing
            system.arrive(arrival.end, arrival.car, _scaled(arrival.fault, speed))
        _wait_until_quiet(context, QUIET_MS / 1000 / speed)
    finally:
        system.stop()
    failures = context.failures()
    if failures:
        raise AssertionError(f"threads failed: {failures}")
    return [
        LogLine(round(entry.time * 1000 * speed), _to_log_time(entry.text, speed))
        for entry in context.entries()
    ]


def _wait_until_quiet(context: RunContext, quiet: float) -> None:
    """Waits (on the log, with a timeout) until no line has been logged for `quiet` s."""
    while (remaining := context.last_time() + quiet - context.now()) > 0:
        if context.stop.wait(min(remaining, POLL)):
            return


_START_TIMER = re.compile(r"StartTimer\((\w+), (\d+)\)")


def _to_log_time(text: str, speed: int) -> str:
    """Times inside messages are scaled back too: StartTimer(Cross, 2000) at x10
    is StartTimer(Cross, 20000) in the log."""
    return _START_TIMER.sub(lambda m: f"StartTimer({m.group(1)}, {int(m.group(2)) * speed})", text)


def write_actual(path: Path, log: list[LogLine]) -> None:
    """Writes the log in the format tracecheck expects (`Out(W, Request)   # 0 ms`)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{line.text:<40}# {line.ms} ms" for line in log]
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
