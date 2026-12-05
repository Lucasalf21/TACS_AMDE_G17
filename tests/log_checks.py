"""Whole-log checks of the safety properties P1, P2, P6 and P7 (TEST.md, criterion 2).

A gap (`...`) in an expected log can hide a violation, so these run over every
line of every actual log, whatever the scenario.
"""

# Verifies: P1, P2, P6, P7

import re

_LIGHT = re.compile(r"Out\((W|E), Light\((Green|Red)\)\)")
_ENTERED = re.compile(r"Out\((W|E), (CarIn|Violation)\)")
_VIOLATION = re.compile(r"Out\((W|E), Violation\)")
_CAR_OUT = re.compile(r"Out\((W|E), CarOut\)")
_ALARM = "LaneOut(Alarm)"


def safety_violations(texts: list[str]) -> list[str]:
    """Every line of the log that breaks P1, P2, P6 or P7, with the property."""
    violations: list[str] = []
    lights = {"W": "Red", "E": "Red"}
    inside = 0  # entries (CarIn or Violation) minus CarOut; a ghost exit is ignored, as in M2
    alarm = False
    violation: int | None = None  # line of a Violation not yet followed by the alarm (P6)
    for number, text in enumerate(texts, 1):
        if _ENTERED.fullmatch(text):
            inside += 1  # P2: a red-light runner is inside the tunnel too
            if _VIOLATION.fullmatch(text) and not alarm and violation is None:
                violation = number
        elif _CAR_OUT.fullmatch(text):
            inside = max(0, inside - 1)
        elif text == _ALARM:
            alarm = True
            violation = None
        elif m := _LIGHT.fullmatch(text):
            lights[m.group(1)] = m.group(2)
            if m.group(2) == "Green":
                if lights["W"] == lights["E"] == "Green":
                    violations.append(f"P1, line {number}: both lights green: {text}")
                if inside > 0:
                    violations.append(f"P2, line {number}: green with {inside} car(s) inside")
                if violation is not None:
                    violations.append(
                        f"P6, line {number}: green after the Violation of line {violation}"
                    )
                if alarm:
                    violations.append(f"P7, line {number}: green after the alarm: {text}")
    if violation is not None:
        violations.append(f"P6, line {violation}: Violation with no alarm after it")
    return violations
