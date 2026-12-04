"""Outcome counts for repeated runs (TEST.md, criterion 4).

A scenario with a race (S5) may pass in more than one way. Each passing run is
classified by the order in which the lane was granted, and pytest reports how
many runs matched each outcome.
"""

# Verifies: TEST.md criterion 4 (S5, A2, D7)

import re
from collections import Counter

import pytest

OUTCOMES = pytest.StashKey[dict[str, Counter[str]]]()
"""Per scenario: outcome -> number of passing runs. Kept in pytest's stash."""

_GRANTED = re.compile(r"LaneOut\(Granted\((W|E)\)\)")


def outcome(texts: list[str]) -> str:
    """The order of the grants in one log, e.g. "Granted W, E"."""
    grants = [m.group(1) for text in texts if (m := _GRANTED.fullmatch(text))]
    return "Granted " + (", ".join(grants) if grants else "none")
