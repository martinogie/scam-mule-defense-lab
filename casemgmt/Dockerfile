# The fraud-ops image (Phase 7): the local queue page (casemgmt/api.py) and the one-off jobs
# that fill and measure the queue (casemgmt/fill.py, casemgmt/metrics.py).
# Build (from the repository root):  docker compose --profile fraudops build fraudops
#
# It runs in a container for one reason: the PostgreSQL password then comes from .env through
# Docker Compose and is never typed, printed or seen by anyone. No data or secrets are baked in;
# the simulation output and model files are mounted read-only (docker-compose.yaml).
FROM python:3.12.16-slim-bookworm

# LightGBM (the held payments' reasons) needs the OpenMP runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.13.10

WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app \
    PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-default-groups --group serve --no-install-project --no-cache

COPY common common
COPY scamsim scamsim
COPY intel intel
COPY features features
COPY models models
COPY serving serving
COPY casemgmt casemgmt

# Run as an ordinary user, never root.
RUN useradd --create-home --uid 1000 app
USER app
EXPOSE 8200
CMD ["uvicorn", "casemgmt.api:app", "--host", "0.0.0.0", "--port", "8200", "--no-access-log"]
