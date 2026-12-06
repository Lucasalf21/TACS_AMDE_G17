"""Whole-log checks of the safety properties P1, P2, P6 and P7 (TEST.md, criterion 2).

A gap (`...`) in an expected log can hide a violation, so these run over every
line of every actual log, whatever the scenario.
"""

# Verifies: P1, P2, P6, P7

import re

_LIGHT = re.compile(r"Out\((W|E), Light\((Green|Red)\)\)")
_REPORTED_IN = re.compile(r"Out\((W|E), (CarIn|Violation)\)")
_CAR_OUT = re.compile(r"Out\((W|E), CarOut\)")
_SENSED_ENTRY = re.compile(r"In\((W|E), Entered\)")
_ALL_RED = re.compile(r"LaneOut\(AllRed\((W|E)\)\)")
_ALARM = "LaneOut(Alarm)"


class _Checker:
    """Reads a log line by line and collects what breaks P1, P2, P6 or P7.

    P6 starts at the car entering on red (`In(X, Entered)` while X is red), not
    at the end's report of it. An end is operating until its `AllRed` is logged:
    the coordinator logs `AllRed` before sending it, so an entry that the end
    logs earlier was decided in Operating and must be reported (T8, T9). After
    that the end may be in Alarm, where the entry is ignored (D10)."""

    def __init__(self) -> None:
        self.violations: list[str] = []
        self.lights = {"W": "Red", "E": "Red"}
        self.inside = 0  # CarIn or Violation minus CarOut; a ghost exit is ignored, as in M2
        self.alarm = False
        self.operating = {"W": True, "E": True}
        self.unreported: dict[str, list[int]] = {"W": [], "E": []}  # red entries, no Violation yet
        self.on_red: int | None = None  # first entry on red not yet followed by the alarm

    def line(self, number: int, text: str) -> None:
        if m := _SENSED_ENTRY.fullmatch(text):
            self._sensed_entry(number, m.group(1))
        elif m := _REPORTED_IN.fullmatch(text):
            self._reported_in(number, m.group(1), violation=m.group(2) == "Violation")
        elif _CAR_OUT.fullmatch(text):
            self.inside = max(0, self.inside - 1)
        elif m := _ALL_RED.fullmatch(text):
            self.operating[m.group(1)] = False
        elif text == _ALARM:
            self.alarm = True
            self.on_red = None
        elif m := _LIGHT.fullmatch(text):
            self.lights[m.group(1)] = m.group(2)
            if m.group(2) == "Green":
                self._green(number, text)

    def _start_p6(self, number: int) -> None:
        if not self.alarm and self.on_red is None:
            self.on_red = number

    def _sensed_entry(self, number: int, end: str) -> None:
        if self.lights[end] == "Red" and self.operating[end]:
            self.unreported[end].append(number)
            self._start_p6(number)

    def _reported_in(self, number: int, end: str, *, violation: bool) -> None:
        self.inside += 1  # P2: a red-light runner is inside the tunnel too
        if violation:
            if self.unreported[end]:
                self.unreported[end].pop(0)
            self._start_p6(number)

    def _green(self, number: int, text: str) -> None:
        if self.lights["W"] == self.lights["E"] == "Green":
            self.violations.append(f"P1, line {number}: both lights green: {text}")
        if self.inside > 0:
            self.violations.append(f"P2, line {number}: green with {self.inside} car(s) inside")
        if self.on_red is not None:
            self.violations.append(
                f"P6, line {number}: green after the entry on red of line {self.on_red}"
            )
        if self.alarm:
            self.violations.append(f"P7, line {number}: green after the alarm: {text}")

    def finish(self) -> list[str]:
        for end, lines in self.unreported.items():
            self.violations += [f"P6, line {n}: entry on red at {end}, no Violation" for n in lines]
        if self.on_red is not None:
            self.violations.append(f"P6, line {self.on_red}: entry on red with no alarm after it")
        return self.violations


def safety_violations(texts: list[str]) -> list[str]:
    """Every line of the log that breaks P1, P2, P6 or P7, with the property."""
    checker = _Checker()
    for number, text in enumerate(texts, 1):
        checker.line(number, text)
    return checker.finish()
