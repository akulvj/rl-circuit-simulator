"""Ohm's law — the foundation of the simulator.

Ohm's law relates three electrical quantities:

    V = I × R        (voltage = current × resistance)

From this single equation we can solve for any unknown, given the other two:

    V = I × R
    I = V / R
    R = V / I

The power dissipated by a component is:

    P = V × I
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OhmResult:
    """The complete result of an Ohm's law calculation.

    All three quantities are filled in: the two that were given plus the
    one that was computed. `formula` records which rearrangement was used,
    so the CLI can show *how* the answer was obtained.
    """

    voltage: float | None  # volts (V)
    current: float | None  # amperes (A)
    resistance: float | None  # ohms (Ω)
    power: float  # watts (W)
    formula: str


def solve_ohms_law(
    voltage: float | None = None,
    current: float | None = None,
    resistance: float | None = None,
) -> OhmResult:
    """Given exactly two of voltage/current/resistance, compute the third.

    Unknown quantities are passed as ``None`` — e.g.
    ``solve_ohms_law(voltage=9, resistance=100)`` finds the current.

    Raises:
        ValueError: if the number of known values is not exactly two, if
            any value is negative, or if the equation is undefined
            (division by zero).
    """
    # --- Validation: exactly two of the three must be provided -----------
    known = [x is not None for x in (voltage, current, resistance)]
    if sum(known) != 2:
        raise ValueError(
            "Provide exactly two of: voltage, current, resistance "
            "(the third is computed automatically)"
        )

    for name, value in (
        ("voltage", voltage),
        ("current", current),
        ("resistance", resistance),
    ):
        if value is not None and value < 0:
            raise ValueError(f"{name} must be non-negative (got {value})")

    # --- Solve for whichever value is missing ----------------------------
    if voltage is None:
        voltage = current * resistance  # V = I × R
        formula = "V = I × R"
    elif current is None:
        if resistance == 0:
            raise ValueError("R = 0 with a voltage source implies infinite current")
        current = voltage / resistance  # I = V / R
        formula = "I = V / R"
    else:
        if current == 0:
            raise ValueError("I = 0 makes resistance undefined (R = V / 0)")
        resistance = voltage / current  # R = V / I
        formula = "R = V / I"

    power = voltage * current  # P = V × I
    return OhmResult(
        voltage=voltage,
        current=current,
        resistance=resistance,
        power=power,
        formula=formula,
    )