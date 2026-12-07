# Runbook: the scam-mule dev Airflow stack (Martins' PC)

**Ports** (all local only, `127.0.0.1`). Chosen on 5 Dec 2026 so no project clashes with another:

| Project | Where | Airflow UI port |
|---|---|---|
| Bank Health | PC / VM | 8080 (prod), 8081 (dev) |
| CECL Lifetime Loss Lab | PC / VM | 8081, 8082, 8091 |
| AML Transaction Monitoring Lab | VM 8083; PC 8084 and 8093 | |
| **Scam & Mule Defense Lab** | **PC: 8085 (dev stack)** | 8086 in the base file, only if it is ever run without the dev override |

**Start** (from the repository root, Docker Desktop running):

    docker compose -f airflow/docker-compose.yaml -f airflow/docker-compose.dev.yaml up -d --build

Then open http://localhost:8085 (user `airflow`, password `airflow`; local-only defaults, the
containers are not reachable from outside the PC).

**Containers:**
- `scam-mule-dev-airflow-apiserver-1`, `-scheduler-1`, `-dag-processor-1` and `-postgres-1` (Airflow's own
  metadata database).
- `-init-1` sets up the database, then exits.
- `scam-mule-dev` is a different stack: Kafka, Redis and PostgreSQL, from the compose files at the root.

**Stop:** `docker compose -f airflow/docker-compose.yaml -f airflow/docker-compose.dev.yaml stop`

**DAGs** (paused when first loaded; switch on in the UI):
- `scam_mule_dev_weekly`: Sunday 05:00 Chicago. It checks the calibration targets, runs a one-month dev
  simulation with the rail checks, runs the repeatability check, and builds the dev feature tables.

**Memory:** about 1.5-2 GB while running. Stop the stack before full-size simulations or model training
on the PC (7.7 GB RAM). On the Oracle VM, check the memory budget first (ADR 0004; Bank Health comes first).

**Quiet windows:** every project command checks them itself and skips politely inside one (Mon 00:00-13:00,
Wed 00:00-18:00, nightly 01:00-04:00 Chicago).

**After changing Python dependencies:** refresh the image's list with
`uv export --no-dev --no-emit-project --no-hashes -o airflow/requirements-project.txt`, then rebuild.
