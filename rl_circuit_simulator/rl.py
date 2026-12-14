"""RL circuit simulation: resistor + inductor in series with a DC source.

Physics
-------
An inductor stores energy in a magnetic field and opposes *changes* in
current::

    V_L = L × dI/dt

Kirchhoff's voltage law around the loop (while the source is connected):

    V = I·R + L·dI/dt

This is a first-order linear ordinary differential equation. Its exact
(analytical) solution, for a circuit that starts with current ``I0`` at
t = 0 and a constant source voltage ``V``, is:

    I(t) = V/R + (I0 − V/R) · e^(−t/τ)        where τ = L/R

Special cases:
    * ``I0 = 0`` (switch just closed):  I(t) = (V/R)·(1 − e^(−t/τ))  — charging
    * ``V = 0``   (source removed):     I(t) = I0·e^(−t/τ)           — decay

The **time constant** τ = L/R (in seconds) tells us how fast the circuit
responds. After one τ the current has covered ~63.2 % of the distance to
its final value; after ~5τ it has essentially arrived.

Numerical simulation
--------------------
Computers cannot solve the ODE exactly, so we approximate it with small
time steps (Euler's method). Rearranging the ODE for the slope:

    dI/dt = (V − R·I) / L

then stepping forward by ``dt``:

    i(n+1) = i(n) + dt · (V − R·i(n)) / L

Smaller ``dt`` → more accurate, but more computation. Comparing the
numerical result against the analytical one is how we validate the
simulator (and it is exactly what real SPICE-style tools do internally).
"""

from __future__ import annotations

import numpy as np


def time_constant(resistance: float, inductance: float) -> float:
    """τ = L/R — the response speed of an RL circuit, in seconds."""
    return inductance / resistance


def max_current(voltage: float, resistance: float) -> float:
    """The current the circuit settles at, once the inductor stops
    opposing changes (dI/dt = 0 → the inductor acts like a wire): I = V/R.
    """
    return voltage / resistance


def current_analytical(
    t,
    voltage: float,
    resistance: float,
    inductance: float,
    initial_current: float = 0.0,
):
    """Exact solution of ``V = I·R + L·dI/dt`` for constant ``V``.

    ``I(t) = V/R + (I0 − V/R)·e^(−t/τ)``  with  ``τ = L/R``

    ``t`` may be a single time or a numpy array of times.
    """
    tau = time_constant(resistance, inductance)
    i_final = max_current(voltage, resistance)
    t = np.asarray(t, dtype=float)
    return i_final + (initial_current - i_final) * np.exp(-t / tau)


def simulate_euler(
    voltage: float,
    resistance: float,
    inductance: float,
    duration: float,
    step: float,
    initial_current: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Numerically integrate the RL circuit with Euler's method.

    Steps forward in time from ``initial_current`` for at most ``duration``
    seconds using increments of ``step`` seconds. The number of steps is
    ``duration / step`` rounded *down*, plus one more when that lands on
    ``duration`` within floating-point rounding error — so a ``duration``
    that is a multiple of ``step`` ends exactly at ``duration``, while a
    non-multiple stops just short of it (e.g. 0.005 s with a 0.0003 s step
    ends at 0.0048 s, never at 0.0051 s).

    Returns:
        ``(times, currents)`` — numpy arrays of length ``n_steps + 1``,
        where ``n_steps`` is ``duration / step`` floored, or rounded up to
        the next whole number when that fits within rounding error.
        ``times[0] = 0`` and ``currents[0] = initial_current``.

    Raises:
        ValueError: if ``resistance``, ``inductance``, ``duration`` or
            ``step`` is not positive.
    """
    if resistance <= 0:
        raise ValueError("resistance must be positive")
    if inductance <= 0:
        raise ValueError("inductance must be positive")
    if step <= 0:
        raise ValueError("step must be positive")
    if duration <= 0:
        raise ValueError("duration must be positive")

    # Number of steps: round duration/step *down* so the end time never
    # runs past duration (e.g. 0.005/0.0003 → 16 steps ending at 0.0048,
    # not 17 ending at 0.0051). But when duration is a multiple of step up
    # to floating-point rounding error (0.3/0.1 == 2.9999999999999996,
    # 0.7/0.1 == 6.999999999999999), add the extra step back so the
    # simulation ends exactly at duration. The relative tolerance covers
    # the division and multiplication rounding with room to spare while
    # staying far below any genuine fractional part.
    rel_tol = 1e-9
    n_steps = int(duration / step)
    if (n_steps + 1) * step <= duration * (1.0 + rel_tol):
        n_steps += 1
    # Build the time axis from the step count (avoids drift from repeated
    # addition of the step size in floating point).
    times = np.linspace(0.0, n_steps * step, n_steps + 1)
    currents = np.empty(n_steps + 1)
    currents[0] = initial_current

    for n in range(n_steps):
        # Slope at the current point:  dI/dt = (V − R·i) / L
        derivative = (voltage - resistance * currents[n]) / inductance
        # Euler step: move a little bit along that slope
        currents[n + 1] = currents[n] + step * derivative

    return times, currents