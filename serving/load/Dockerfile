# The load generator (Phase 6): Locust in its own image, so the scoring image never carries it.
# Built on the scoring image to reuse its Python and libraries; adds only the 'load' group.
#   docker compose --profile load build loadtest   (see docs/runbooks/realtime.md)
FROM scam-mule-realtime:0.6.0
USER root
RUN uv sync --frozen --no-default-groups --group serve --group load --no-install-project --no-cache
USER app
CMD ["locust", "-f", "serving/load/locustfile.py", "--headless", "--only-summary", "--host", "http://scoring:8000"]
