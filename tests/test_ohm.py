"""Tests for Ohm's law — every value verified by hand.

Hand checks:
    * I = V/R = 9/100          = 0.09 A,   P = V·I = 0.81 W
    * R = V/I = 5/0.02         = 250 Ω
    * V = I·R = 2·1000         = 2000 V
"""

import pytest

from rl_circuit_simulator.ohm import solve_ohms_law


def test_finds_current():
    r = solve_ohms_law(voltage=9, resistance=100)
    assert r.current == pytest.approx(0.09)
    assert r.voltage == pytest.approx(9)
    assert r.resistance == pytest.approx(100)
    assert r.power == pytest.approx(0.81)
    assert r.formula == "I = V / R"


def test_finds_resistance():
    r = solve_ohms_law(voltage=5, current=0.02)
    assert r.resistance == pytest.approx(250)
    assert r.formula == "R = V / I"


def test_finds_voltage():
    r = solve_ohms_law(current=2, resistance=1000)
    assert r.voltage == pytest.approx(2000)
    assert r.formula == "V = I × R"


def test_zero_values_are_allowed_when_consistent():
    r = solve_ohms_law(voltage=0, resistance=100)
    assert r.current == 0
    assert r.power == 0


def test_requires_exactly_two_inputs():
    with pytest.raises(ValueError):
        solve_ohms_law()  # none given
    with pytest.raises(ValueError):
        solve_ohms_law(voltage=9)  # only one
    with pytest.raises(ValueError):
        solve_ohms_law(voltage=9, current=0.09, resistance=100)  # all three


def test_rejects_negative_values():
    with pytest.raises(ValueError):
        solve_ohms_law(voltage=-9, resistance=100)


def test_guards_division_by_zero():
    with pytest.raises(ValueError):
        solve_ohms_law(voltage=9, resistance=0)
    with pytest.raises(ValueError):
        solve_ohms_law(voltage=9, current=0)