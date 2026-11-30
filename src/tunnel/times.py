"""The required times of SPEC.md 2.2, given to the system at start (D6)."""

from dataclasses import dataclass

CROSS_TIMEOUT_MS = 20_000
"""P5: 2 x CROSS. A car not out by then raises the alarm."""

MAX_GREEN_MS = 30_000
"""P4: longest green while the other end waits."""

WAIT_LIMIT_MS = MAX_GREEN_MS + 2 * CROSS_TIMEOUT_MS
"""P3: derived in SPEC.md 2.2. Not used by the controller; the tests bound by it."""


@dataclass(frozen=True)
class Times:
    """Every time the controller uses, in ms of real time (D6)."""

    cross_timeout_ms: int = CROSS_TIMEOUT_MS
    max_green_ms: int = MAX_GREEN_MS

    def scaled(self, speed: int) -> "Times":
        """The same times, `speed` times shorter (the test driver's job, AGENTS.md).
        They must divide exactly, so that the log can be converted back."""
        for value in (self.cross_timeout_ms, self.max_green_ms):
            if value % speed:
                raise ValueError(f"{value} ms is not divisible by speed {speed}")
        return Times(self.cross_timeout_ms // speed, self.max_green_ms // speed)
