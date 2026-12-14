# Image for the rl-circuit-simulator CLI.
#
# Build:  docker build -t rl_circuit_simulator .
# Run:    docker run --rm --user "$(id -u):$(id -g)" \
#             -v "$(pwd)/examples/circuits:/input:ro" \
#             -v "$(pwd)/results:/results" \
#             rl_circuit_simulator run /input/rl_charging.json --out-dir /results
FROM python:3.14-slim

WORKDIR /app

# matplotlib writes its config/cache to $HOME/.config/matplotlib; when the
# container runs as an arbitrary --user, $HOME may not be writable, so point
# it at /tmp instead (silences the "mkdir -p failed" warning).
ENV MPLCONFIGDIR=/tmp/matplotlib

# Copy dependency metadata first so Docker caches the (slow) install
# layer separately from source-code changes.
COPY pyproject.toml README.md ./
COPY rl_circuit_simulator/ rl_circuit_simulator/
RUN pip install --no-cache-dir .

# Default: show help. Pass a command after the image name, e.g.:
#   docker run --rm rl_circuit_simulator rl -v 9 -r 100 -l 0.1
ENTRYPOINT ["rl-circuit-simulator"]
CMD ["--help"]