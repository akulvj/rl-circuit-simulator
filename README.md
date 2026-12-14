# rl-circuit-simulator — RL Circuit Simulator 🐍

A small Python CLI that simulates a **series RL circuit** (battery + resistor +
inductor): how current builds up when the circuit closes (*charging*) and falls
away when the source is removed (*decay*). Built as a learning project — every
formula is implemented step by step and validated against the exact analytical
solution.

## The physics in 30 seconds ⚡

An inductor stores energy in a magnetic field and opposes *changes* in current:

```
V_L = L · dI/dt
```

Kirchhoff's voltage law around the loop gives:

```
V = I·R + L·dI/dt
```

an ODE whose exact solution is an exponential approach to `I_final = V/R` with
**time constant** `τ = L/R`:

```
charging:  I(t) = (V/R) · (1 − e^(−t/τ))
decay:     I(t) = I₀ · e^(−t/τ)
```

After one τ the current has covered ~63.2 % of the way to its final value;
after ~5τ it has essentially arrived. `rl-circuit-simulator` computes this **two ways** —
analytically and by numerically integrating with Euler's method — and reports
the difference between them.

## Installation (local)

```bash
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
pip install -e ".[dev]"
```

## Usage

### Ohm's law — give two of V/I/R, get the third

```bash
rl-circuit-simulator ohm -v 9 -r 100
```

```
Ohm's law
  formula used: I = V / R
  voltage:      9 V
  current:      0.09 A
  resistance:   100 Ω
  power:        0.81 W
```

### RL circuit — charging

```bash
rl-circuit-simulator rl -v 9 -r 100 -l 0.1 --duration 0.005 --plot plots/rl_charging.png
```

- `--duration` — how long to simulate (seconds); try `5 × L/R` for one full settle
- `--step` — Euler time step (smaller = more accurate)
- `--i0` — current at t = 0 (default 0)
- `--plot FILE` — save a PNG of I(t): numerical vs analytical curve + τ marker

### RL circuit — decay

Set `V = 0` and give the inductor an initial current:

```bash
rl-circuit-simulator rl -v 0 -r 100 -l 0.1 --i0 0.5 --duration 0.005 --plot plots/rl_decay.png
```

### File-driven runs — input file in, result files out

Define a circuit in JSON and let the simulator write everything to disk:

```bash
rl-circuit-simulator run examples/circuits/rl_charging.json --out-dir results/
```

Input schema (one circuit per file; units live in the key names):

```json
{
  "name": "rl-charging",
  "circuit": {
    "type": "rl",
    "voltage_v": 9.0,
    "resistance_ohm": 100.0,
    "inductance_h": 0.1,
    "initial_current_a": 0.0
  },
  "simulation": {
    "duration_s": 0.005,
    "step_s": 0.00001
  }
}
```

An `"type": "ohm"` circuit carries exactly two of `voltage_v` / `current_a` /
`resistance_ohm` and no `simulation` block. Input is validated strictly:
unknown keys, wrong types, NaN, and `step_s > duration_s` are all rejected
with precise error messages (all errors at once, not one per run).

For each run the command writes to `--out-dir` (default `results/`), named
after the circuit:

| File | Contents | ohm runs |
|---|---|---|
| `<name>.json` | echoed input, derived values, accuracy, full time series | ✅ |
| `<name>.csv` | `t_s,I_a` table of the series | — skipped |
| `<name>.png` | numerical vs analytical curve + τ marker | — skipped |
| `<name>.md` | human-readable report (renders on GitHub) | ✅ |

More runnable examples: `bash examples/demo.sh`

## Docker 🐳

```bash
# build
docker build -t rl_circuit_simulator .

# run a file-driven simulation (input JSON in, result files out);
# --user keeps the outputs writable by your own account
docker run --rm --user "$(id -u):$(id -g)" \
    -v "$(pwd)/examples/circuits:/input:ro" \
    -v "$(pwd)/results:/results" \
    rl_circuit_simulator run /input/rl_charging.json --out-dir /results

# quick one-liners (no display needed — plots are written as files)
docker run --rm rl_circuit_simulator ohm -v 9 -r 100
docker run --rm rl_circuit_simulator rl -v 9 -r 100 -l 0.1 --duration 0.005

# mount your folder so plots land on your machine
docker run --rm -v "$(pwd)/plots:/plots" rl_circuit_simulator \
    rl -v 9 -r 100 -l 0.1 --duration 0.005 --plot /plots/rl.png
```

## Testing

```bash
pytest            # from the project root, venv activated
```

The tests verify the simulator against **hand calculations** (e.g. "after one
time constant the current is 63.2 % of final") and check that the numerical
solution converges to the analytical one as the step size shrinks.

## Project layout

```
├── pyproject.toml        # packaging, deps (numpy, matplotlib), pytest config
├── Dockerfile            # python:3.14-slim image, entrypoint = rl-circuit-simulator CLI
├── PLAN.md               # the build plan (phases + learning notes)
├── rl_circuit_simulator/
│   ├── ohm.py            # Phase 1: Ohm's law solver
│   ├── rl.py             # Phase 2–3: analytical + Euler RL simulation
│   ├── plot.py           # Phase 4: headless matplotlib output
│   ├── files.py          # Phase 6: JSON input + JSON/CSV/PNG/MD output
│   └── cli.py            # Phase 4+6: argparse commands (ohm, rl, run)
├── tests/                # hand-verified tests for every phase
└── examples/
    ├── demo.sh           # ready-to-run example commands
    └── circuits/         # JSON circuit definitions for `run`
```