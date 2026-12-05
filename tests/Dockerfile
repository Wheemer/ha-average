FROM ghcr.io/home-assistant/home-assistant:2026.12.0@sha256:c9919da0a62f34530d1c640e15c4ec145e86360e22c30d6c55fb59304824f6b6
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
