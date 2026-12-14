"""Plotting for rl_circuit_simulator.

Uses the non-interactive "Agg" matplotlib backend so plots can be written
to PNG files anywhere — including inside Docker, where there is no display.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless backend — must be set before pyplot loads

import matplotlib.pyplot as plt
import numpy as np

from .rl import current_analytical, time_constant


def plot_rl(
    times: np.ndarray,
    currents: np.ndarray,
    voltage: float,
    resistance: float,
    inductance: float,
    initial_current: float,
    path: str | Path,
    title: str | None = None,
) -> Path:
    """Save a current-vs-time plot: numerical curve + exact analytical curve.

    Returns the path that was written. Parent directories are created
    automatically, so e.g. ``--plot plots/rl.png`` just works (handy for
    Docker volume mounts).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    tau = time_constant(resistance, inductance)

    # A fine grid for the smooth analytical curve
    t_fine = np.linspace(float(times[0]), float(times[-1]), 500)
    i_exact = current_analytical(
        t_fine, voltage, resistance, inductance, initial_current
    )

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(times, currents, lw=2, label="numerical (Euler)")
    ax.plot(t_fine, i_exact, "k--", lw=1, alpha=0.6, label="analytical (exact)")
    if tau <= float(times[-1]):
        ax.axvline(tau, color="gray", ls=":", lw=1, label=f"τ = {tau:g} s")

    ax.set_xlabel("time (s)")
    ax.set_ylabel("current (A)")
    ax.set_title(
        title
        or f"RL circuit — V = {voltage:g} V, R = {resistance:g} Ω, "
        f"L = {inductance:g} H"
    )
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path