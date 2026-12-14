"""Command-line interface for rl-circuit-simulator.

Commands:
    rl-circuit-simulator ohm   solve Ohm's law — give two of V/I/R, get the third
    rl-circuit-simulator rl    simulate a series RL circuit (charging or decay)
    rl-circuit-simulator run   run a circuit definition from a JSON file

Run ``rl-circuit-simulator <command> --help`` for details.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np

from .files import (
    CircuitFileError,
    CircuitSpec,
    RunResult,
    load_circuit,
    write_all,
)
from .ohm import solve_ohms_law
from .plot import plot_rl
from .rl import current_analytical, max_current, simulate_euler, time_constant

# Characters used for the one-line "sparkline" of the current (low → high)
_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rl-circuit-simulator",
        description="A tiny, learning-first circuit simulator.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- ohm -------------------------------------------------------------
    ohm = subparsers.add_parser(
        "ohm",
        help="solve Ohm's law: give two of V/I/R, get the third",
    )
    ohm.add_argument("-v", "--voltage", type=float, help="voltage in volts (V)")
    ohm.add_argument("-i", "--current", type=float, help="current in amperes (A)")
    ohm.add_argument("-r", "--resistance", type=float, help="resistance in ohms (Ω)")

    # --- rl ----------------------------------------------------------------
    rl = subparsers.add_parser(
        "rl",
        help="simulate a series RL circuit (charging or decay)",
    )
    rl.add_argument(
        "-v", "--voltage", type=float, required=True,
        help="source voltage in volts (V); use 0 to simulate decay",
    )
    rl.add_argument(
        "-r", "--resistance", type=float, required=True,
        help="resistance in ohms (Ω)",
    )
    rl.add_argument(
        "-l", "--inductance", type=float, required=True,
        help="inductance in henries (H)",
    )
    rl.add_argument(
        "--duration", type=float, default=0.05,
        help="simulation length in seconds (default: 0.05)",
    )
    rl.add_argument(
        "--step", type=float, default=1e-4,
        help="time step in seconds (default: 0.0001)",
    )
    rl.add_argument(
        "--i0", type=float, default=0.0,
        help="current at t = 0 in amperes (default: 0)",
    )
    rl.add_argument(
        "--rows", type=int, default=11,
        help="number of rows in the printed table (default: 11)",
    )
    rl.add_argument(
        "--plot", metavar="FILE",
        help="also save a PNG plot of I(t) to FILE",
    )

    # --- run -----------------------------------------------------------------
    run = subparsers.add_parser(
        "run",
        help="run a circuit definition from a JSON file and write result files",
    )
    run.add_argument("input", help="path to a JSON circuit definition file")
    run.add_argument(
        "--out-dir", default="results",
        help="directory for output files (default: results/)",
    )
    run.add_argument(
        "--no-plot", action="store_true",
        help="skip writing the PNG plot",
    )

    return parser


def _fmt(value: float) -> str:
    """Compact number formatting: 0.09, 9, 1234, 1.234e+05 ..."""
    return f"{value:.4g}"


def _sparkline(values: np.ndarray, width: int = 48) -> str:
    """A one-line picture of how a series of values evolves over time."""
    n = len(values)
    if n == 0:
        return ""
    width = min(width, n)
    buckets = np.array_split(values, width)
    sampled = np.array([bucket.max() for bucket in buckets])

    lo, hi = float(sampled.min()), float(sampled.max())
    if hi == lo:  # flat line → constant middle level
        return _SPARK_BLOCKS[len(_SPARK_BLOCKS) // 2] * width

    scaled = (sampled - lo) / (hi - lo) * (len(_SPARK_BLOCKS) - 1)
    return "".join(_SPARK_BLOCKS[int(round(level))] for level in scaled)


# --- running the engine --------------------------------------------------------


def _run_ohm(spec: CircuitSpec) -> RunResult:
    result = solve_ohms_law(spec.voltage_v, spec.current_a, spec.resistance_ohm)

    circuit = {"type": "ohm"}
    for key, value in (
        ("voltage_v", spec.voltage_v),
        ("current_a", spec.current_a),
        ("resistance_ohm", spec.resistance_ohm),
    ):
        if value is not None:
            circuit[key] = value

    return RunResult(
        name=spec.name,
        kind="ohm",
        circuit=circuit,
        derived={
            "voltage_v": result.voltage,
            "current_a": result.current,
            "resistance_ohm": result.resistance,
            "power_w": result.power,
            "formula": result.formula,
        },
    )


def _run_rl(spec: CircuitSpec) -> RunResult:
    resistance = spec.resistance_ohm
    inductance = spec.inductance_h

    tau = time_constant(resistance, inductance)
    i_final = max_current(spec.voltage_v, resistance)
    times, currents = simulate_euler(
        spec.voltage_v, resistance, inductance,
        spec.duration_s, spec.step_s,
        initial_current=spec.initial_current_a,
    )
    exact = current_analytical(
        times, spec.voltage_v, resistance, inductance, spec.initial_current_a
    )

    return RunResult(
        name=spec.name,
        kind="rl",
        circuit={
            "type": "rl",
            "voltage_v": spec.voltage_v,
            "resistance_ohm": resistance,
            "inductance_h": inductance,
            "initial_current_a": spec.initial_current_a,
        },
        derived={
            "time_constant_s": tau,
            "final_current_a": i_final,
            "current_at_tau_a": current_analytical(
                tau, spec.voltage_v, resistance, inductance, spec.initial_current_a
            ),
        },
        accuracy={
            "max_abs_error_vs_analytical_a": float(np.max(np.abs(currents - exact)))
        },
        simulation={
            "duration_s": spec.duration_s,
            "step_s": spec.step_s,
            "num_points": len(times),
        },
        times=[float(t) for t in times],
        currents=[float(i) for i in currents],
        sparkline=_sparkline(currents),
    )


# --- printing --------------------------------------------------------------------


def _print_ohm(result: RunResult) -> None:
    derived = result.derived
    print("Ohm's law")
    print(f"  formula used: {derived['formula']}")
    print(f"  voltage:      {_fmt(derived['voltage_v'])} V")
    print(f"  current:      {_fmt(derived['current_a'])} A")
    print(f"  resistance:   {_fmt(derived['resistance_ohm'])} Ω")
    print(f"  power:        {_fmt(derived['power_w'])} W")


def _print_rl(result: RunResult, rows: int = 11) -> None:
    circuit = result.circuit
    i0 = circuit["initial_current_a"]
    i_final = result.derived["final_current_a"]
    direction = (
        "charging" if i_final > i0
        else "decaying" if i_final < i0
        else "steady (no change)"
    )

    print(f"RL circuit simulation — {direction}")
    print(
        f"  V = {_fmt(circuit['voltage_v'])} V   "
        f"R = {_fmt(circuit['resistance_ohm'])} Ω   "
        f"L = {_fmt(circuit['inductance_h'])} H   "
        f"I(0) = {_fmt(i0)} A"
    )
    print(f"  time constant τ = L/R = {_fmt(result.derived['time_constant_s'])} s")
    print(f"  final current   V/R = {_fmt(i_final)} A")
    print(f"  current at t=τ       = {_fmt(result.derived['current_at_tau_a'])} A")

    # Table: evenly spaced sample of the simulation
    times = np.array(result.times)
    currents = np.array(result.currents)
    n = len(times)
    row_count = max(2, min(rows, n))
    indices = np.unique(np.linspace(0, n - 1, row_count).round().astype(int))
    print()
    print(f"  {'t (s)':>12}   {'I (A)':>12}")
    for k in indices:
        print(f"  {times[k]:>12.6g}   {currents[k]:>12.6g}")

    # Sparkline + accuracy check against the exact solution
    print()
    print(f"  {result.sparkline}")
    error = result.accuracy["max_abs_error_vs_analytical_a"]
    print(f"  max |numerical − analytical| = {error:.3e} A")


# --- commands ----------------------------------------------------------------------


def cmd_ohm(args: argparse.Namespace) -> int:
    spec = CircuitSpec(
        name="cli-ohm",
        kind="ohm",
        voltage_v=args.voltage,
        current_a=args.current,
        resistance_ohm=args.resistance,
    )
    try:
        result = _run_ohm(spec)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _print_ohm(result)
    return 0


def cmd_rl(args: argparse.Namespace) -> int:
    # --- input validation -------------------------------------------------
    if args.resistance <= 0 or args.inductance <= 0:
        print("error: resistance and inductance must be positive", file=sys.stderr)
        return 2
    if args.voltage < 0 or args.i0 < 0:
        print("error: voltage and initial current must be non-negative", file=sys.stderr)
        return 2
    if args.duration <= 0 or args.step <= 0:
        print("error: duration and step must be positive", file=sys.stderr)
        return 2

    spec = CircuitSpec(
        name="cli-rl",
        kind="rl",
        voltage_v=args.voltage,
        resistance_ohm=args.resistance,
        inductance_h=args.inductance,
        initial_current_a=args.i0,
        duration_s=args.duration,
        step_s=args.step,
    )
    result = _run_rl(spec)
    _print_rl(result, rows=args.rows)

    if args.plot:
        path = plot_rl(
            np.array(result.times),
            np.array(result.currents),
            result.circuit["voltage_v"],
            result.circuit["resistance_ohm"],
            result.circuit["inductance_h"],
            result.circuit["initial_current_a"],
            args.plot,
        )
        print(f"  plot written to {path}")

    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        spec = load_circuit(args.input)
    except CircuitFileError as exc:
        for message in exc.errors:
            print(f"error: {message}", file=sys.stderr)
        return 2

    result = _run_ohm(spec) if spec.kind == "ohm" else _run_rl(spec)
    if result.kind == "ohm":
        _print_ohm(result)
    else:
        _print_rl(result)

    written = write_all(result, args.out_dir, plot=not args.no_plot)
    print()
    for path in written:
        print(f"wrote {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ohm":
        return cmd_ohm(args)
    if args.command == "rl":
        return cmd_rl(args)
    if args.command == "run":
        return cmd_run(args)
    parser.error(f"unknown command: {args.command}")
    return 2  # unreachable — parser.error() exits


if __name__ == "__main__":
    sys.exit(main())