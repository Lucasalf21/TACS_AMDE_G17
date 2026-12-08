"""Focused Issue #2 decision-function regression tests."""

# Verifies: T3b, T8a, T8b, D5

from tunnel.end_controller import EndPhase, EndState, step
from tunnel.messages import Color, EndReport, LightApplied


def test_activating_ignores_red_light_applied() -> None:
    state = EndState(EndPhase.ACTIVATING, waiting=1)

    new_state, actions = step(state, LightApplied(Color.RED))

    assert new_state == state
    assert actions == []


def test_activating_accepts_green_light_applied() -> None:
    state = EndState(EndPhase.ACTIVATING, waiting=1)

    new_state, actions = step(state, LightApplied(Color.GREEN))

    assert new_state == EndState(EndPhase.GREEN, waiting=1)
    assert actions == []


def test_releasing_ignores_green_light_applied() -> None:
    state = EndState(EndPhase.RELEASING, waiting=1)

    new_state, actions = step(state, LightApplied(Color.GREEN))

    assert new_state == state
    assert actions == []


def test_releasing_accepts_red_light_applied_and_requests_again() -> None:
    state = EndState(EndPhase.RELEASING, waiting=1)

    new_state, actions = step(state, LightApplied(Color.RED))

    assert new_state == EndState(EndPhase.REQUESTING, waiting=1)
    assert actions == [EndReport.REQUEST]


def test_releasing_accepts_red_light_applied_when_empty() -> None:
    state = EndState(EndPhase.RELEASING, waiting=0)

    new_state, actions = step(state, LightApplied(Color.RED))

    assert new_state == EndState(EndPhase.IDLE)
    assert actions == []
