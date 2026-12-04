"""Shared pytest configuration: collects and reports the outcome of each
passing scenario run (TEST.md, criterion 4)."""

from collections import Counter

import pytest
from outcomes import OUTCOMES


def pytest_configure(config: pytest.Config) -> None:
    config.stash[OUTCOMES] = {}


def pytest_terminal_summary(
    terminalreporter: pytest.TerminalReporter, config: pytest.Config
) -> None:
    repeated: dict[str, Counter[str]] = {
        name: counts
        for name, counts in config.stash.get(OUTCOMES, {}).items()
        if counts.total() > 1
    }
    if not repeated:
        return
    terminalreporter.section("outcomes of repeated scenarios (TEST.md criterion 4)")
    for name, counts in sorted(repeated.items()):
        for text, runs in counts.most_common():
            terminalreporter.write_line(f"{name}: {runs}/{counts.total()} passing runs: {text}")
