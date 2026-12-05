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
