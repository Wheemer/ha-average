FROM ghcr.io/home-assistant/home-assistant:2026.12.3@sha256:fa89e5dd48140095bf5294949a4c8fdf5fd1bcf25bd2ef5b94638a68a140bbae
COPY requirements*.txt /tmp/
# Fixture releases can pin an earlier patch. Restore the exact Core version
# shipped by the base image after installing the test-only dependencies.
RUN python -c "from importlib.metadata import version; from pathlib import Path; Path('/tmp/core-version').write_text(version('homeassistant'))" \
    && pip install --no-cache-dir -r /tmp/requirements-dev.txt \
    && pip install --no-cache-dir --no-deps "homeassistant==$(cat /tmp/core-version)"
ARG TEST_LATEST_PLUGINS=0
RUN if [ "$TEST_LATEST_PLUGINS" = "1" ]; then pip install --no-cache-dir --no-deps -r /tmp/requirements-test-latest.txt; fi
WORKDIR /work
ENTRYPOINT ["python"]
