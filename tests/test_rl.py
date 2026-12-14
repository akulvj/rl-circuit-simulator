"""Tests for the RL circuit solver.

Circuit used throughout: V = 9 V, R = 100 Ω, L = 0.1 H
    → time constant τ = L/R = 1 ms
    → final current   V/R = 90 mA

Hand-checkable landmarks:
    * at t = τ:  I = Imax·(1 − e⁻¹) ≈ 63.2 % of final
    * at t = 5τ: I ≈ 99.3 % of final (essentially settled)
    * decay:     I(t) = I0·e^(−t/τ)  →  at t = τ, I ≈ 36.8 % of I0
"""

import numpy as np
import pytest

from rl_circuit_simulator.rl import (
    current_analytical,
    max_current,
    simulate_euler,
    time_constant,
)

V, R, L = 9.0, 100.0, 0.1
TAU = L / R        # 1 ms
I_MAX = V / R      # 90 mA


def test_time_constant():
    assert time_constant(R, L) == pytest.approx(0.001)


def test_max_current():
    assert max_current(V, R) == pytest.approx(0.09)


def test_current_at_one_time_constant_is_63_percent():
    # Classic checkpoint: after τ, current has covered 1 − e⁻¹ ≈ 63.2 %
    i_tau = current_analytical(TAU, V, R, L)
    assert i_tau == pytest.approx(I_MAX * (1 - np.exp(-1)))
    assert i_tau / I_MAX == pytest.approx(0.6321, abs=1e-3)


def test_current_settles_at_final_value():
    i_far = current_analytical(10 * TAU, V, R, L)
    assert i_far == pytest.approx(I_MAX, rel=1e-3)


def test_decay_from_initial_current():
    # Source removed → V = 0 → I(t) = I0·e^(−t/τ)
    i0 = 0.5
    i_tau = current_analytical(
        TAU, voltage=0.0, resistance=R, inductance=L, initial_current=i0
    )
    assert i_tau == pytest.approx(i0 * np.exp(-1))


def test_euler_matches_analytical():
    duration = 5 * TAU
    step = TAU / 100  # fine step → small error
    times, currents = simulate_euler(V, R, L, duration, step)
    exact = current_analytical(times, V, R, L)
    assert np.max(np.abs(currents - exact)) < 0.01 * I_MAX


def test_euler_error_shrinks_with_smaller_step():
    # Euler's global error is proportional to the step size —
    # a 10× smaller step must give a clearly more accurate answer.
    duration = 5 * TAU
    exact = current_analytical(duration, V, R, L)

    _, coarse_currents = simulate_euler(V, R, L, duration, TAU / 10)
    _, fine_currents = simulate_euler(V, R, L, duration, TAU / 100)

    err_coarse = abs(coarse_currents[-1] - exact)
    err_fine = abs(fine_currents[-1] - exact)
    assert err_fine < err_coarse


def test_euler_starts_at_initial_current():
    _, currents = simulate_euler(V, R, L, 0.001, 1e-5, initial_current=0.25)
    assert currents[0] == pytest.approx(0.25)


def test_invalid_steps_rejected():
    with pytest.raises(ValueError):
        simulate_euler(V, R, L, 0.001, 0)
    with pytest.raises(ValueError):
        simulate_euler(V, R, L, 0, 1e-5)


def test_invalid_resistance_rejected():
    with pytest.raises(ValueError):
        simulate_euler(V, 0, L, 0.001, 1e-5)
    with pytest.raises(ValueError):
        simulate_euler(V, -R, L, 0.001, 1e-5)


def test_invalid_inductance_rejected():
    with pytest.raises(ValueError):
        simulate_euler(V, R, 0, 0.001, 1e-5)
    with pytest.raises(ValueError):
        simulate_euler(V, R, -L, 0.001, 1e-5)


def test_euler_never_steps_past_duration():
    # 0.005 is not a multiple of 0.0003: rounding the step count up would
    # end the simulation at 0.0051 s — it must stop at or before 0.005 s.
    times, currents = simulate_euler(V, R, L, 0.005, 0.0003)
    assert times[-1] <= 0.005
    assert times[-1] == pytest.approx(0.0048)   # 16 × 0.0003
    assert len(times) == len(currents) == 17    # floor(0.005 / 0.0003) + 1


def test_euler_multiple_of_step_ends_at_duration():
    # duration/step is a whole number up to floating-point error
    # (0.3/0.1 == 2.9999999999999996, 0.7/0.1 == 6.999999999999999):
    # the simulation must still end at duration, not one step short.
    times, currents = simulate_euler(V, R, L, 0.3, 0.1)
    assert times[-1] == pytest.approx(0.3)
    assert len(times) == len(currents) == 4     # 3 steps + initial point

    times, currents = simulate_euler(V, R, L, 0.7, 0.1)
    assert times[-1] == pytest.approx(0.7)
    assert len(times) == len(currents) == 8     # 7 steps + initial point