#!/usr/bin/env bash
# Example rl-circuit-simulator runs.
# Execute from the project root:  bash examples/demo.sh
set -euo pipefail

# 1. Ohm's law: how much current does a 9 V battery push through 100 Ω?
rl-circuit-simulator ohm -v 9 -r 100

echo

# 2. RL charging: 9 V, 100 Ω, 0.1 H  →  τ = L/R = 1 ms.
#    Duration 5 ms = 5τ, so the current nearly reaches its final value.
rl-circuit-simulator rl -v 9 -r 100 -l 0.1 --duration 0.005 --plot plots/rl_charging.png

echo

# 3. RL decay: source removed (V = 0), current falls from 0.5 A.
rl-circuit-simulator rl -v 0 -r 100 -l 0.1 --i0 0.5 --duration 0.005 --plot plots/rl_decay.png

echo

# 4. File-driven run: read a JSON definition, write result files
#    (results/rl-charging.{json,csv,png,md}).
rl-circuit-simulator run examples/circuits/rl_charging.json --out-dir results/