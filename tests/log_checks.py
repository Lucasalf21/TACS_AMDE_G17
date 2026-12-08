"""Whole-log checks of the safety properties P1, P2, P6 and P7 (TEST.md, criterion 2).

A gap (`...`) in an expected log can hide a violation, so these run over every
line of every actual log, whatever the scenario.

They replay M2's projected events (`LaneIn`/`LaneOut` lines, TEST.md 3.1 step 8)
to rebuild what M2 models: both lights, the occupancy `n`, the end an exit is
expected at, and whether the alarm has latched. M1's own lines (`In`/`Out`) are
skipped: since issue #2, M2 owns the applied lights and classifies entries.
"""

# Verifies: P1, P2, P6, P7

import re

_LIGHT = re.compile(r"LaneOut\(Light\((W|E), (Green|Red)\)\)")
_ENTERED = re.compile(r"LaneIn\(Entered\((W|E)(?:, unreported)?\)\)")
_EXITED = re.compile(r"LaneIn\(Exited\((W|E)\)\)")
_CROSS_TIMEOUT = "LaneIn(Timeout(Cross))"
_ALARM = "LaneOut(Alarm)"
_OTHER = {"W": "E", "E": "W"}


def _t26_outputs(end: str) -> list[str]:
    """What M2 must log right after an entry on red, in order (SPEC M2, T26)."""
    return [
        f"LaneOut(Violation({end}))",
        "LaneOut(ClearTimer(Cross))",
        "LaneOut(StopTimer(MaxGreen))",
        "LaneOut(Light(W, Red))",
        "LaneOut(Light(E, Red))",
        "LaneOut(AllRed(W))",
        "LaneOut(AllRed(E))",
        _ALARM,
    ]


class _Checker:
    """Reads a log line by line and collects what breaks P1, P2, P6 or P7.

    P6: an entry at a red end while M2 is operating must be followed, among
    M2's lines, by exactly T26's outputs, with no M2 input in between (T26 is
    one atomic transition). P7 starts with the transition that latches the
    alarm (T25 or T26), not only at `LaneOut(Alarm)`."""

    def __init__(self) -> None:
        self.violations: list[str] = []
        self.lights = {"W": "Red", "E": "Red"}
        self.n = 0  # cars inside as M2 counts them; frozen once the alarm latches
        self.expected_exit: str | None = None
        self.alarm = False  # from the start of T25/T26
        self.t26: list[str] = []  # T26 outputs still due
        self.t26_from = 0  # line of the entry on red

    def line(self, number: int, text: str) -> None:
        if not text.startswith("Lane"):
            return  # not M2's projection
        if self.t26:
            self._t26_step(number, text)
        if m := _LIGHT.fullmatch(text):
            self._light(number, m.group(1), m.group(2), text)
        elif self.alarm:
            return  # every input is ignored in Alarm (D5, D10): n stays frozen
        elif m := _ENTERED.fullmatch(text):
            self._entered(number, m.group(1))
        elif m := _EXITED.fullmatch(text):
            if self.n > 0 and m.group(1) == self.expected_exit:
                self.n -= 1
        elif text == _CROSS_TIMEOUT:
            self.alarm = True  # T25

    def _entered(self, number: int, end: str) -> None:
        self.n += 1  # counted once, a red-light runner too
        self.expected_exit = _OTHER[end]
        if self.lights[end] == "Red":
            self.alarm = True  # T26
            self.t26 = _t26_outputs(end)
            self.t26_from = number

    def _t26_step(self, number: int, text: str) -> None:
        due = self.t26.pop(0)
        if text != due:
            self.violations.append(
                f"P6, line {number}: entry on red at line {self.t26_from} "
                f"expects {due}, but the log has {text}"
            )
            self.t26 = []

    def _light(self, number: int, end: str, color: str, text: str) -> None:
        self.lights[end] = color
        if color != "Green":
            return
        if self.lights[_OTHER[end]] == "Green":
            self.violations.append(f"P1, line {number}: both lights green: {text}")
        if self.n > 0:
            self.violations.append(f"P2, line {number}: green with {self.n} car(s) inside")
        if self.alarm:
            self.violations.append(f"P7, line {number}: green after the alarm: {text}")

    def finish(self) -> list[str]:
        if self.t26:
            self.violations.append(
                f"P6, line {self.t26_from}: entry on red, the log ends before {self.t26[0]}"
            )
        return self.violations


def safety_violations(texts: list[str]) -> list[str]:
    """Every line of the log that breaks P1, P2, P6 or P7, with the property."""
    checker = _Checker()
    for number, text in enumerate(texts, 1):
        checker.line(number, text)
    return checker.finish()
