"""The whole-log safety checks must catch what they claim to (they are oracles too)."""

# Verifies: P1, P2, P6, P7 (the checks themselves)

from log_checks import safety_violations


def test_a_correct_crossing_has_no_violation() -> None:
    log = ["Out(W, Light(Green))", "Out(W, CarIn)", "Out(W, Light(Red))", "Out(E, CarOut)"]
    log += ["Out(E, Light(Green))"]
    assert safety_violations(log) == []


def test_p1_both_green() -> None:
    log = ["Out(W, Light(Green))", "Out(E, Light(Green))"]
    assert [v[:2] for v in safety_violations(log)] == ["P1"]


def test_p2_green_with_a_car_inside() -> None:
    log = ["Out(W, Light(Green))", "Out(W, CarIn)", "Out(W, Light(Red))", "Out(E, Light(Green))"]
    assert [v[:2] for v in safety_violations(log)] == ["P2"]


def test_p7_green_after_the_alarm() -> None:
    log = ["LaneOut(Alarm)", "Out(W, Light(Green))"]
    assert [v[:2] for v in safety_violations(log)] == ["P7"]


def test_p2_a_red_light_runner_counts_as_inside() -> None:
    log = ["Out(E, Violation)", "LaneOut(Alarm)", "Out(W, Light(Green))"]
    assert "P2" in [v[:2] for v in safety_violations(log)]


def test_p6_a_runner_then_the_alarm_has_no_violation() -> None:
    log = ["In(E, Entered)", "Out(E, Violation)", "LaneOut(AllRed(W))", "LaneOut(AllRed(E))"]
    log += ["LaneOut(Alarm)", "Out(W, Light(Red))", "Out(E, Light(Red))", "In(W, Exited)"]
    assert safety_violations(log) == []


def test_p6_green_between_the_violation_and_the_alarm() -> None:
    log = ["Out(E, Violation)", "Out(W, Light(Green))", "LaneOut(Alarm)"]
    assert "P6" in [v[:2] for v in safety_violations(log)]


def test_p6_a_violation_with_no_alarm() -> None:
    log = ["Out(E, Violation)", "Out(E, Light(Red))"]
    assert [v[:2] for v in safety_violations(log)] == ["P6"]


# Issue #4: P6 starts at the red entry (`In(X, Entered)`), not at the end's `Violation`.


def test_p6_an_entry_on_green_is_no_violation() -> None:
    log = ["Out(W, Light(Green))", "In(W, Entered)", "Out(W, CarIn)", "Out(W, Light(Red))"]
    log += ["Out(W, Released)", "In(E, Exited)", "Out(E, CarOut)"]
    assert safety_violations(log) == []


def test_p6_an_entry_on_red_never_reported() -> None:
    log = ["In(E, Entered)", "In(W, Exited)", "Out(W, CarOut)"]
    assert any(v.startswith("P6") and "no Violation" in v for v in safety_violations(log))


def test_p6_an_entry_on_red_after_a_green_end_turned_red() -> None:
    log = ["Out(E, Light(Green))", "In(E, Entered)", "Out(E, CarIn)", "Out(E, Light(Red))"]
    log += ["Out(E, Released)", "In(E, Entered)"]
    assert any(v.startswith("P6") and "no Violation" in v for v in safety_violations(log))


def test_p6_the_other_end_reporting_does_not_count() -> None:
    log = ["In(E, Entered)", "In(W, Entered)", "Out(W, Violation)", "LaneOut(Alarm)"]
    assert [v[:2] for v in safety_violations(log)] == ["P6"]


def test_p6_green_between_the_red_entry_and_its_violation() -> None:
    log = ["In(E, Entered)", "Out(W, Light(Green))", "Out(E, Violation)", "LaneOut(Alarm)"]
    assert "P6" in [v[:2] for v in safety_violations(log)]


def test_p6_an_entry_on_red_after_allred_is_ignored() -> None:
    # D10: once AllRed(E) is logged, E may already be in Alarm and ignore the entry.
    log = ["In(E, CarWaiting)", "Out(E, Request)", "LaneOut(AllRed(W))", "LaneOut(AllRed(E))"]
    log += ["LaneOut(Alarm)", "Out(W, Light(Red))", "Out(E, Light(Red))", "In(E, Entered)"]
    assert safety_violations(log) == []


def test_p6_an_entry_on_red_before_its_allred_is_still_reported() -> None:
    # The alarm came from the other end, but E logged the entry while still operating.
    log = ["LaneOut(AllRed(W))", "In(E, Entered)", "LaneOut(AllRed(E))", "LaneOut(Alarm)"]
    assert [v[:2] for v in safety_violations(log)] == ["P6"]
