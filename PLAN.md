# Plan: `rl-circuit-simulator` — RL Circuit Simulator 🐍🐳

> Learning-first build plan. Every phase ends in a working, tested state;
> all test values are verifiable by hand.

## Goal
A Python CLI tool that simulates a **series RL circuit** (battery + resistor +
inductor) and shows how current builds up when the circuit closes and decays
when it opens. Runnable inside Docker.

## Decisions made
- **Interface:** CLI first (`rl-circuit-simulator ohm`, `rl-circuit-simulator rl`); GUI/schemdraw
  is a possible future step — the engine stays decoupled from the interface
- **Plot output:** Matplotlib PNG (headless `Agg` backend, Docker-friendly)
  **plus** an ASCII sparkline in the terminal
- **Circuit input:** CLI flags only (a netlist file format can be added later
  without changing the engine)
- **Docker base image:** `python:3.14-slim` (matches the local dev environment)
- **File format:** JSON for input and machine-readable output (stdlib, strict,
  no new dependencies); the engine never sees JSON — `files.py` is the boundary
- **File-driven runs:** one circuit per input file; outputs = JSON + CSV + PNG
  + Markdown report, written to `results/<name>.*`

## Phases

### Phase 1 — Ohm's law building block ⚡ `rl_circuit_simulator/ohm.py`
- [x] `solve_ohms_law()`: given any two of V/I/R, compute the third
      (unknowns passed as `None`)
- [x] Returns the formula used + power dissipation (learning touches)
- [x] Validation: exactly two inputs, non-negative values,
      guards for R = 0 / I = 0
- [x] Tests in `tests/test_ohm.py` with hand-verified values

### Phase 2 — RL model & the exact answer 📐 `rl_circuit_simulator/rl.py`
- [x] KVL around the loop: `V = I·R + L·dI/dt`
- [x] Analytical solution: `I(t) = V/R + (I₀ − V/R)·e^(−t/τ)`, `τ = L/R`
      - charging: `I(t) = (V/R)·(1 − e^(−t/τ))`
      - decay: `I(t) = I₀·e^(−t/τ)`
- [x] Checkpoint test: at `t = τ` the current is 63.2 % of final

### Phase 3 — Numerical simulation (the actual "simulator") ⏱️ `rl_circuit_simulator/rl.py`
- [x] Euler stepping: `i(n+1) = i(n) + dt·(V − R·i(n))/L`
- [x] `simulate_euler()` returns `(times, currents)` arrays
- [x] Tests: numerical vs analytical; error shrinks as step size shrinks
- [ ] Stretch (later): trapezoidal integration for better accuracy

### Phase 4 — CLI interface ⌨️ `rl_circuit_simulator/cli.py`, `rl_circuit_simulator/plot.py`
- [x] `rl-circuit-simulator ohm -v 9 -r 100`
- [x] `rl-circuit-simulator rl -v 9 -r 100 -l 0.1 --duration 0.005 --plot plots/rl.png`
- [x] Table output, ASCII sparkline, accuracy report (numerical vs analytical)
- [x] PNG plot: numerical curve + exact analytical curve + τ marker
- [x] Smoke tests in `tests/test_cli.py`

### Phase 5 — Docker 🐳 `Dockerfile`, `.dockerignore`
- [x] `python:3.14-slim` image, `ENTRYPOINT ["rl-circuit-simulator"]`
- [x] Dependency layer cached separately from source changes
- [x] Volume-mount pattern for plots:
      `docker run --rm -v "$(pwd)/plots:/plots" rl-circuit-simulator rl ... --plot /plots/rl.png`

### Phase 6 — File I/O: input files → output files 📄 `rl_circuit_simulator/files.py`
- [x] JSON input schema (one circuit per file; units in key names; `name`
      optional, defaults to the file stem)
- [x] Strict validation that collects *all* errors at once: unknown keys,
      wrong types, bools, NaN/Infinity, `step_s > duration_s`, ohm needs
      exactly two of V/I/R, `simulation` forbidden for ohm
- [x] Writers: `<name>.json` (input echo + derived + accuracy + series),
      `<name>.csv` (`t_s,I_a`), `<name>.png` (reuses `plot.py`),
      `<name>.md` (human-readable report with sparkline + plot link)
- [x] `run` subcommand: `rl-circuit-simulator run FILE --out-dir DIR [--no-plot]`
- [x] Tests in `tests/test_files.py`; example circuits in `examples/circuits/`

## Physics cheat sheet

| Symbol | Meaning | Unit | Formula |
|---|---|---|---|
| V | voltage | volt (V) | — |
| I | current | ampere (A) | I = V/R |
| R | resistance | ohm (Ω) | — |
| L | inductance | henry (H) | V_L = L·dI/dt |
| τ | time constant | second (s) | τ = L/R |
| P | power | watt (W) | P = V·I |

Landmark values for a charging RL circuit:

| t | I(t) / I_final |
|---|---|
| τ | 63.2 % |
| 2τ | 86.5 % |
| 3τ | 95.0 % |
| 5τ | 99.3 % |

## Ground rules
- Every phase ships with tests using hand-verifiable values
- Explain every formula in code comments as it's implemented
- Cross-check results against free simulators (Falstad, LTspice) when in doubt