"""The whole-log safety checks must catch what they claim to (they are oracles too).

The logs are M2's projected events (`LaneIn`/`LaneOut`, TEST.md 3.1 step 8),
with M1 lines (`In`/`Out`) mixed in where the order matters.
"""

# Verifies: P1, P2, P6, P7 (the checks themselves)

from log_checks import safety_violations

# T26's outputs after `Violation(d)`, in SPEC M2 order.
_SHUTDOWN = [
    "LaneOut(ClearTimer(Cross))",
    "LaneOut(StopTimer(MaxGreen))",
    "LaneOut(Light(W, Red))",
    "LaneOut(Light(E, Red))",
    "LaneOut(AllRed(W))",
    "LaneOut(AllRed(E))",
    "LaneOut(Alarm)",
]


def _ids(log: list[str]) -> list[str]:
    return [v.split(",", 1)[0] for v in safety_violations(log)]


def _w_crossing() -> list[str]:
    """W green, one car in at W and out at E, then E green."""
    log = ["LaneOut(Light(W, Green))", "LaneIn(Entered(W))", "LaneOut(StartTimer(Cross, 20000))"]
    log += ["LaneOut(CarEntered(W))", "LaneOut(StopTimer(MaxGreen))", "LaneOut(Light(W, Red))"]
    return [*log, "LaneIn(Exited(E))", "LaneOut(StopTimer(Cross))", "LaneOut(Light(E, Green))"]


def test_a_correct_crossing_has_no_violation() -> None:
    assert safety_violations(_w_crossing()) == []


def test_old_format_lines_are_not_the_projection() -> None:
    # M1's own `Out(W, ...)` lines are not M2's modeled lights (issue #2).
    assert safety_violations(["Out(W, Light(Green))", "Out(E, Light(Green))"]) == []


def test_p1_both_green() -> None:
    assert _ids(["LaneOut(Light(W, Green))", "LaneOut(Light(E, Green))"]) == ["P1"]


def test_p2_green_with_a_car_inside() -> None:
    log = ["LaneOut(Light(W, Green))", "LaneIn(Entered(W))", "LaneOut(Light(W, Red))"]
    assert _ids([*log, "LaneOut(Light(E, Green))"]) == ["P2"]


def test_p2_an_exit_at_the_entry_end_is_not_counted() -> None:
    # M2 ignores Exited(d) at the end the cars entered from (D5): n stays 1.
    log = ["LaneOut(Light(W, Green))", "LaneIn(Entered(W))", "LaneOut(Light(W, Red))"]
    assert _ids([*log, "LaneIn(Exited(W))", "LaneOut(Light(E, Green))"]) == ["P2"]


def test_p2_a_ghost_exit_does_not_go_below_zero() -> None:
    log = ["LaneIn(Exited(E))", "LaneOut(Light(W, Green))", "LaneIn(Entered(W))"]
    log += ["LaneOut(Light(W, Red))", "LaneOut(Light(E, Green))"]
    assert _ids(log) == ["P2"]


def test_p6_an_entry_on_red_classified_and_shut_down() -> None:
    log = ["LaneIn(Entered(E))", "LaneOut(Violation(E))", *_SHUTDOWN, "LaneIn(Exited(W))"]
    assert safety_violations(log) == []


def test_p6_an_unreported_entry_is_classified_too() -> None:
    log = ["LaneIn(Entered(E, unreported))", "LaneOut(Violation(E))", *_SHUTDOWN]
    assert safety_violations(log) == []


def test_p6_m1_lines_between_the_shutdown_outputs_do_not_matter() -> None:
    shutdown = [*_SHUTDOWN[:3], "Out(W, Request)", *_SHUTDOWN[3:]]
    assert safety_violations(["LaneIn(Entered(E))", "LaneOut(Violation(E))", *shutdown]) == []


def test_p6_an_entry_on_red_never_classified() -> None:
    log = ["LaneIn(Entered(E))", "LaneOut(StartTimer(Cross, 20000))", "LaneIn(Exited(W))"]
    assert "P6" in _ids(log)


def test_p6_an_entry_on_red_with_no_alarm_by_the_end_of_the_log() -> None:
    log = ["LaneIn(Entered(E))", "LaneOut(Violation(E))", *_SHUTDOWN[:-1]]
    assert _ids(log) == ["P6"]


def test_p6_another_m2_input_inside_the_shutdown() -> None:
    log = ["LaneIn(Entered(E))", "LaneOut(Violation(E))", *_SHUTDOWN[:2], "LaneIn(Request(W))"]
    assert "P6" in _ids([*log, *_SHUTDOWN[2:]])


def test_p6_the_violation_names_the_wrong_end() -> None:
    assert "P6" in _ids(["LaneIn(Entered(E))", "LaneOut(Violation(W))", *_SHUTDOWN])


def test_p6_an_entry_at_the_red_end_while_the_other_is_green() -> None:
    log = ["LaneOut(Light(W, Green))", "LaneIn(Entered(E))", "LaneOut(CarEntered(E))"]
    assert "P6" in _ids(log)


def test_p6_and_p7_green_between_the_red_entry_and_its_violation() -> None:
    log = ["LaneIn(Entered(E))", "LaneOut(Light(W, Green))", "LaneOut(Violation(E))", *_SHUTDOWN]
    ids = _ids(log)
    assert "P6" in ids
    assert "P7" in ids


def test_p6_an_entry_on_red_after_the_alarm_is_ignored() -> None:
    # D5/D10: every input in Alarm is ignored, and n stays frozen.
    log = ["LaneIn(Timeout(Cross))", *_SHUTDOWN, "LaneIn(Entered(W))", "LaneIn(Exited(E))"]
    assert safety_violations(log) == []


def test_p2_an_unreported_runner_counts_and_n_is_frozen_in_alarm() -> None:
    log = ["LaneIn(Entered(E, unreported))", "LaneOut(Violation(E))", *_SHUTDOWN]
    log += ["LaneIn(Exited(W))", "LaneOut(Light(W, Green))"]
    assert _ids(log) == ["P2", "P7"]


def test_p7_green_after_the_alarm() -> None:
    log = ["LaneIn(Timeout(Cross))", *_SHUTDOWN, "LaneOut(Light(W, Green))"]
    assert _ids(log) == ["P7"]


def test_p7_from_the_start_of_t25() -> None:
    log = ["LaneIn(Timeout(Cross))", "LaneOut(Light(E, Green))", *_SHUTDOWN]
    assert _ids(log) == ["P7"]
