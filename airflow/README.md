# airflow/

Schedules for the batch path: run the simulator, build features, train, evaluate, monitor, export.
Every task is safe to re-run. Same pattern as Bank Health and CECL (dev stack on the PC first).

**Start the dev stack** (from the repository root, Docker Desktop running):

    docker compose -f airflow/docker-compose.yaml -f airflow/docker-compose.dev.yaml up -d --build

- Containers: `scam-mule-dev-airflow-apiserver-1`, `-scheduler-1`, `-dag-processor-1`, `-postgres-1`
  (and `-init-1`, which sets up the database and exits). `scam-mule-dev` is the separate Kafka /
  Redis / PostgreSQL stack (`docker-compose.yaml` + `docker-compose.dev.yaml` at the root).
- UI: http://localhost:8085 (local only; user `airflow`, password `airflow`, local-only defaults).
  Ports are chosen not to clash with the other projects: see `docs/runbooks/airflow_dev.md`.
- Stop: `docker compose -f airflow/docker-compose.yaml -f airflow/docker-compose.dev.yaml stop`.

**Image:** `apache/airflow:3.3.2-python3.12` with the project's libraries in their own virtualenv
(`PROJECT_PYTHON`), pinned by `uv.lock`. Refresh the list after changing dependencies:

    uv export --no-default-groups --no-emit-project --no-hashes -o airflow/requirements-project.txt

**DAGs** (paused when first loaded):
- `scam_mule_dev_weekly`: Sunday 05:00 Chicago. Calibration targets, a one-month dev simulation
  with the rail checks, the repeatability check, and the dev feature tables.

Memory: the stack needs about 1.5-2 GB. On the Oracle VM, check the budget first (ADR 0004; Bank
Health comes first). Quiet windows: every command checks them and skips politely inside one.
