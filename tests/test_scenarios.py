"""Runs every scenario in `scenarios/` on the real threads (TEST.md 3.1).

Each actual log is written to `target/scenarios/` and compared with its
expected log by tracecheck, the only oracle for expected logs; then the
safety properties are checked over the whole log. `REPEAT=n` runs each
scenario n times.
"""

# Verifies: each scenario's ids, given in the first line of its file (S1: J1, P1, P2);
# P1, P2, P6, P7 over every whole log

import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from log_checks import safety_violations
from outcomes import OUTCOMES, outcome
from scenario_runner import parse, run, write_actual

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "scenarios"
ACTUALS = ROOT / "target" / "scenarios"
TRACECHECK = ROOT / "tracecheck" / "tracecheck.py"

SLACK_MS = 1_000
"""How late a `within` bound may be, in log time (TEST.md 3.4)."""

REPEAT = int(os.environ.get("REPEAT", "1"))


def scenario_files(directory: Path) -> list[Path]:
    """Every scenario input in `directory`, with or without its expected log."""
    return sorted(
        path for path in directory.glob("*.txt") if not path.name.endswith(".expected.txt")
    )


def expected_log(path: Path) -> Path:
    """The expected log next to a scenario. A scenario without one fails, naming
    the file, instead of being skipped (issue #4): it would otherwise run unchecked."""
    expected = path.with_name(f"{path.stem}.expected.txt")
    if not expected.exists():
        pytest.fail(f"{path.name}: no expected log ({expected.name} is missing)")
    return expected


def _cases() -> list[object]:
    files = scenario_files(SCENARIOS)
    return [
        pytest.param(path, run_number, id=path.stem if REPEAT == 1 else f"{path.stem}-{run_number}")
        for path in files
        for run_number in range(REPEAT)
    ]


@pytest.mark.parametrize(("path", "run_number"), _cases())
def test_scenario(path: Path, run_number: int, request: pytest.FixtureRequest) -> None:
    expected = expected_log(path)
    log = run(parse(path))
    suffix = "" if run_number == 0 else f".run{run_number}"
    actual = ACTUALS / f"{path.stem}{suffix}.actual.txt"
    write_actual(actual, log)

    command = [sys.executable, str(TRACECHECK), str(expected), str(actual)]
    result = subprocess.run(
        [*command, "--slack", str(SLACK_MS)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, f"tracecheck:\n{result.stdout}{result.stderr}"

    texts = [line.text for line in log]
    assert safety_violations(texts) == []

    counts = request.config.stash[OUTCOMES].setdefault(path.stem, Counter())
    counts[outcome(texts)] += 1


def test_a_scenario_without_an_expected_log_fails(tmp_path: Path) -> None:
    # Verifies: TEST.md 3.1 (every scenario runs against its oracle; issue #4)
    (tmp_path / "s1_paired.txt").write_text("car 1 at 0 from w\n")
    (tmp_path / "s1_paired.expected.txt").write_text("...\n")
    (tmp_path / "s99_orphan.txt").write_text("car 1 at 0 from w\n")
    files = scenario_files(tmp_path)
    assert [path.name for path in files] == ["s1_paired.txt", "s99_orphan.txt"]
    assert expected_log(files[0]).name == "s1_paired.expected.txt"
    with pytest.raises(pytest.fail.Exception, match=r"s99_orphan\.txt"):
        expected_log(files[1])
