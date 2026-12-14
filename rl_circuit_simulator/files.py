"""Reading and writing circuit definition files.

This module is the *boundary* between user input files and the simulation
engine. It parses a JSON circuit definition, validates it strictly, and
turns it into a :class:`CircuitSpec` the engine understands; it also writes
the result files (JSON, CSV, PNG, Markdown report).

The engine itself (``ohm.py``, ``rl.py``) never sees JSON — that keeps the
file format swappable without touching the physics.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .plot import plot_rl


class CircuitFileError(ValueError):
    """Raised when a circuit definition file cannot be used.

    ``errors`` holds every problem that was found, so the CLI can report
    them all at once instead of one per run.
    """

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class CircuitSpec:
    """A validated circuit definition, ready for the engine."""

    name: str
    kind: str  # "ohm" or "rl"
    voltage_v: float | None = None
    current_a: float | None = None
    resistance_ohm: float | None = None
    inductance_h: float | None = None
    initial_current_a: float = 0.0
    duration_s: float | None = None
    step_s: float | None = None


# --- schema ------------------------------------------------------------------

_TOP_KEYS = ("name", "circuit", "simulation")
_CIRCUIT_KEYS = {
    "ohm": ("type", "voltage_v", "current_a", "resistance_ohm"),
    "rl": ("type", "voltage_v", "resistance_ohm", "inductance_h", "initial_current_a"),
}
_SIM_KEYS = ("duration_s", "step_s")


@dataclass(frozen=True)
class RunResult:
    """Everything one simulation run produced, ready to be written."""

    name: str
    kind: str
    circuit: dict[str, Any]  # echoed input parameters (unit-suffixed keys)
    derived: dict[str, Any]  # computed quantities (numbers + formula string)
    accuracy: dict[str, float] | None = None
    simulation: dict[str, Any] | None = None
    times: list[float] | None = None
    currents: list[float] | None = None
    sparkline: str = ""

    @property
    def has_series(self) -> bool:
        return self.times is not None and self.currents is not None


# --- loading + validation ----------------------------------------------------


def load_circuit(path: str | Path) -> CircuitSpec:
    """Parse and validate the JSON circuit definition stored at *path*."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CircuitFileError(
            [f"{path}: cannot read file ({exc.strerror or exc})"]
        ) from exc

    def reject_constant(name: str) -> float:
        # json accepts NaN/Infinity literals by default; a circuit file
        # should never contain them.
        raise CircuitFileError([f"{path}: JSON constant '{name}' is not allowed"])

    try:
        data = json.loads(text, parse_constant=reject_constant)
    except json.JSONDecodeError as exc:
        raise CircuitFileError(
            [f"{path}:{exc.lineno}:{exc.colno}: invalid JSON ({exc.msg})"]
        ) from exc

    return validate_circuit(data, default_name=path.stem)


def validate_circuit(data: Any, default_name: str) -> CircuitSpec:
    """Validate a parsed JSON document and return a :class:`CircuitSpec`.

    Every problem found is collected; if there is at least one, a
    :class:`CircuitFileError` carrying all messages is raised.
    """
    errors: list[str] = []

    if not isinstance(data, dict):
        raise CircuitFileError(
            ["top level must be a JSON object with keys: " + ", ".join(_TOP_KEYS)]
        )

    for key in sorted(set(data) - set(_TOP_KEYS)):
        errors.append(
            f"top level: unknown key '{key}' (known keys: {', '.join(_TOP_KEYS)})"
        )

    # --- name (optional, defaults to the file name) ------------------------
    name = default_name
    if "name" in data:
        value = data["name"]
        if isinstance(value, str) and value.strip():
            name = value.strip()
        else:
            errors.append("name: must be a non-empty string")

    # --- circuit ------------------------------------------------------------
    circuit = data.get("circuit")
    if circuit is None:
        errors.append("circuit: missing required object")
        circuit = {}
    elif not isinstance(circuit, dict):
        errors.append("circuit: must be an object")
        circuit = {}

    kind = circuit.get("type")
    if kind not in ("ohm", "rl"):
        errors.append("circuit.type: must be 'ohm' or 'rl'")
        kind = None

    def number(path: str, value: Any) -> float | None:
        """Coerce *value* to float, recording an error if it isn't one."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: must be a number, got {type(value).__name__}")
            return None
        result = float(value)
        if not math.isfinite(result):
            errors.append(f"{path}: must be a finite number")
            return None
        return result

    def circuit_field(key: str, *, required: bool, positive: bool) -> float | None:
        path = f"circuit.{key}"
        if key not in circuit:
            if required:
                errors.append(f"{path}: missing required field")
            return None
        value = number(path, circuit[key])
        if value is None:
            return None
        if positive and value <= 0:
            errors.append(f"{path}: must be > 0, got {value:g}")
            return None
        if not positive and value < 0:
            errors.append(f"{path}: must be >= 0, got {value:g}")
            return None
        return value

    voltage = current = resistance = inductance = None
    initial_current = 0.0
    if kind is not None:
        for key in sorted(set(circuit) - set(_CIRCUIT_KEYS[kind])):
            errors.append(
                f"circuit: unknown key '{key}' "
                f"(known keys for '{kind}': {', '.join(_CIRCUIT_KEYS[kind])})"
            )

        if kind == "rl":
            voltage = circuit_field("voltage_v", required=True, positive=False)
            resistance = circuit_field("resistance_ohm", required=True, positive=True)
            inductance = circuit_field("inductance_h", required=True, positive=True)
            initial_current = (
                circuit_field("initial_current_a", required=False, positive=False)
                or 0.0
            )
        else:  # ohm
            voltage = circuit_field("voltage_v", required=False, positive=False)
            current = circuit_field("current_a", required=False, positive=False)
            resistance = circuit_field("resistance_ohm", required=False, positive=False)
            given = [
                k for k in ("voltage_v", "current_a", "resistance_ohm") if k in circuit
            ]
            if len(given) != 2:
                errors.append(
                    "circuit: for type 'ohm' provide exactly two of "
                    "voltage_v, current_a, resistance_ohm"
                )

    # --- simulation (required for rl, forbidden for ohm) -------------------
    duration = step = None
    if kind == "rl":
        sim = data.get("simulation")
        if sim is None:
            errors.append(
                "simulation: missing required object "
                "(rl circuits need duration_s and step_s)"
            )
            sim = {}
        elif not isinstance(sim, dict):
            errors.append("simulation: must be an object")
            sim = {}
        for key in sorted(set(sim) - set(_SIM_KEYS)):
            errors.append(
                f"simulation: unknown key '{key}' (known keys: {', '.join(_SIM_KEYS)})"
            )

        def sim_field(key: str) -> float | None:
            path = f"simulation.{key}"
            if key not in sim:
                errors.append(f"{path}: missing required field")
                return None
            value = number(path, sim[key])
            if value is None:
                return None
            if value <= 0:
                errors.append(f"{path}: must be > 0, got {value:g}")
                return None
            return value

        duration = sim_field("duration_s")
        step = sim_field("step_s")
        if duration is not None and step is not None and step > duration:
            errors.append(
                f"simulation.step_s: must be <= duration_s "
                f"({duration:g}), got {step:g}"
            )
    elif kind == "ohm" and "simulation" in data:
        errors.append("simulation: not used by 'ohm' circuits — remove the block")

    if errors:
        raise CircuitFileError(errors)

    return CircuitSpec(
        name=name,
        kind=kind,
        voltage_v=voltage,
        current_a=current,
        resistance_ohm=resistance,
        inductance_h=inductance,
        initial_current_a=initial_current,
        duration_s=duration,
        step_s=step,
    )


# --- writing -----------------------------------------------------------------


def write_all(
    result: RunResult, out_dir: str | Path, plot: bool = True
) -> list[Path]:
    """Write every output file for *result* into *out_dir*.

    Creates the directory if needed. Returns the list of written paths.
    A run without a time series (ohm) gets JSON + report only.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    written = [write_json(result, out_dir / f"{result.name}.json")]

    plot_path = None
    if result.has_series:
        written.append(write_csv(result, out_dir / f"{result.name}.csv"))
        if plot:
            plot_path = plot_rl(
                np.array(result.times),
                np.array(result.currents),
                result.circuit["voltage_v"],
                result.circuit["resistance_ohm"],
                result.circuit["inductance_h"],
                result.circuit["initial_current_a"],
                out_dir / f"{result.name}.png",
            )
            written.append(plot_path)

    written.append(
        write_report(result, out_dir / f"{result.name}.md", plot_path=plot_path)
    )
    return written


def write_json(result: RunResult, path: Path) -> Path:
    """Write the full machine-readable result (input echo + derived + series)."""
    payload: dict[str, Any] = {"name": result.name, "circuit": result.circuit}
    if result.simulation is not None:
        payload["simulation"] = result.simulation
    payload["derived"] = result.derived
    if result.accuracy is not None:
        payload["accuracy"] = result.accuracy
    if result.has_series:
        payload["series"] = {"times_s": result.times, "currents_a": result.currents}
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def write_csv(result: RunResult, path: Path) -> Path:
    """Write the time series as a simple two-column CSV."""
    lines = ["t_s,I_a"]
    lines += [f"{t},{i}" for t, i in zip(result.times, result.currents)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _md_value(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def write_report(
    result: RunResult, path: Path, plot_path: Path | None = None
) -> Path:
    """Write a human-readable Markdown report (nice for course submissions)."""
    title = "RL circuit" if result.kind == "rl" else "Ohm's law"
    lines = [
        f"# {title}: {result.name}",
        "",
        "_Generated by `rl-circuit-simulator run` — all values in SI units._",
        "",
        "## Circuit input",
        "",
        "| Parameter | Value |",
        "| --- | --- |",
    ]
    lines += [f"| `{key}` | {_md_value(value)} |" for key, value in result.circuit.items()]

    if result.simulation is not None:
        lines += ["", "## Simulation settings", "", "| Parameter | Value |", "| --- | --- |"]
        lines += [
            f"| `{key}` | {_md_value(value)} |"
            for key, value in result.simulation.items()
        ]

    lines += ["", "## Results", "", "| Quantity | Value |", "| --- | --- |"]
    lines += [
        f"| `{key}` | {_md_value(value)} |" for key, value in result.derived.items()
    ]

    if result.accuracy is not None:
        lines += ["", "## Accuracy", ""]
        lines += [
            f"`{key}` = {value:.3e}" for key, value in result.accuracy.items()
        ]

    if result.sparkline:
        lines += ["", "## Current shape", "", "```", result.sparkline, "```"]

    if plot_path is not None:
        lines += ["", f"![{result.name}]({plot_path.name})"]

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path