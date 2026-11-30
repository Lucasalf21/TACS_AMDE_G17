"""The run context: the only state shared between threads (AGENTS.md).

The clock (real, monotonic), the event log (behind a lock), the stop flag,
and the failures of any thread, so that the test can report them.
"""

import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class LogEntry:
    time: float
    """Seconds of real time since the run started."""
    text: str
    """The message, as SPEC.md Table 4 writes it in the log."""


class RunContext:
    def __init__(self) -> None:
        self._start = time.monotonic()
        self._lock = threading.Lock()
        self._log: list[LogEntry] = []
        self._failures: list[str] = []
        self.stop = threading.Event()

    def now(self) -> float:
        """Seconds of real time since the run started."""
        return time.monotonic() - self._start

    def log(self, text: str) -> None:
        # The time is read under the lock, so the log is in time order.
        with self._lock:
            self._log.append(LogEntry(self.now(), text))

    def entries(self) -> list[LogEntry]:
        with self._lock:
            return list(self._log)

    def last_time(self) -> float:
        """Time of the last log line, or 0 (the start) if there is none."""
        with self._lock:
            return self._log[-1].time if self._log else 0.0

    def fail(self, thread: str, error: BaseException) -> None:
        """Record that a thread died, and stop the run."""
        with self._lock:
            self._failures.append(f"{thread}: {error!r}")
        self.stop.set()

    def failures(self) -> list[str]:
        with self._lock:
            return list(self._failures)
