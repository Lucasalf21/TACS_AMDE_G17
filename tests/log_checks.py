"""Whole-log checks of the safety properties P1, P2 and P7 (TEST.md, criterion 2).

A gap (`...`) in an expected log can hide a violation, so these run over every
line of every actual log, whatever the scenario.
"""

# Verifies: P1, P2, P7

import re

_LIGHT = re.compile(r"Out\((W|E), Light\((Green|Red)\)\)")
_CAR_IN = re.compile(r"Out\((W|E), CarIn\)")
_CAR_OUT = re.compile(r"Out\((W|E), CarOut\)")
_ALARM = "LaneOut(Alarm)"


def safety_violations(texts: list[str]) -> list[str]:
    """Every line of the log that breaks P1, P2 or P7, with the property."""
    violations: list[str] = []
    lights = {"W": "Red", "E": "Red"}
    inside = 0  # CarIn minus CarOut; a ghost exit is ignored, as in M2
    alarm = False
    for number, text in enumerate(texts, 1):
        if _CAR_IN.fullmatch(text):
            inside += 1
        elif _CAR_OUT.fullmatch(text):
            inside = max(0, inside - 1)
        elif text == _ALARM:
            alarm = True
        elif m := _LIGHT.fullmatch(text):
            lights[m.group(1)] = m.group(2)
            if m.group(2) == "Green":
                if lights["W"] == lights["E"] == "Green":
                    violations.append(f"P1, line {number}: both lights green: {text}")
                if inside > 0:
                    violations.append(f"P2, line {number}: green with {inside} car(s) inside")
                if alarm:
                    violations.append(f"P7, line {number}: green after the alarm: {text}")
    return violations
