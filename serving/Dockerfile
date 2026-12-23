# The real-time image (Phase 6): the stream processor and the scoring service run from it.
# Build (from the repository root):  docker compose build scoring
#
# Only the `serve` dependency group plus the project's own libraries are installed: no torch, no
# Locust, no test tools. The model files are NOT baked in; they are mounted read-only from
# data/models (git-ignored), and the service checks their SHA-256 before it starts.
FROM python:3.12.16-slim-bookworm

# LightGBM needs the OpenMP runtime.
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

# The code and the frozen records it checks against (no data, no secrets: see .dockerignore).
COPY common common
COPY scamsim scamsim
COPY features features
COPY models models
COPY serving serving
COPY streaming streaming
COPY docs/model_cards docs/model_cards
COPY docs/experiments/phase4_estimates.json docs/experiments/phase4_estimates.json

# Run as an ordinary user, never root.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/data/stream && chown -R app /app/data
USER app
EXPOSE 8000
CMD ["uvicorn", "serving.app:app", "--host", "0.0.0.0", "--port", "8000"]
