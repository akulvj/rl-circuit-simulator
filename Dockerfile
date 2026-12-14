# Image for the rl-circuit-simulator CLI.
#
# Build:  docker build -t rl-circuit-simulator .
# Run:    docker run --rm rl-circuit-simulator ohm -v 9 -r 100
#   with plot output mounted out to the host:
#         docker run --rm -v "$(pwd)/plots:/plots" rl-circuit-simulator \
#             rl -v 9 -r 100 -l 0.1 --duration 0.005 --plot /plots/rl.png
FROM python:3.14-slim

WORKDIR /app

# Copy dependency metadata first so Docker caches the (slow) install
# layer separately from source-code changes.
COPY pyproject.toml README.md ./
COPY rl_circuit_simulator/ rl_circuit_simulator/
RUN pip install --no-cache-dir .

# Default: show help. Pass a command after the image name, e.g.:
#   docker run --rm rl-circuit-simulator rl -v 9 -r 100 -l 0.1
ENTRYPOINT ["rl-circuit-simulator"]
CMD ["--help"]