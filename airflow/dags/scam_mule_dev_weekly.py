"""Weekly dev check of the simulated bank (dev stack on Martins' PC).

Sunday 05:00 America/Chicago, outside every quiet window (Mon 00-13, Wed 00-18, nightly 01-04).
Paused when first loaded. Each task runs one of the project's own commands with the project's
Python (PROJECT_PYTHON, its own virtualenv in the image), from the repository mounted at
PROJECT_DIR. Every task is safe to re-run:

1. calibration targets are complete and valid;
2. a one-month dev simulation runs and its payment rails match the Federal Reserve targets;
3. the same seed gives the same output twice (repeatability, nothing written);
4. the dev feature tables are rebuilt for this run date (the date's folder is replaced).

Each command also checks the quiet windows itself and skips politely inside one.
All data is synthetic (the calibrated simulation).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

RUN = 'cd "$PROJECT_DIR" && "$PROJECT_PYTHON" -m'
FEATURES = "data/airflow/features-dev-{{ ds }}"

with DAG(
    dag_id="scam_mule_dev_weekly",
    description="Weekly dev check: targets, a dev simulation, repeatability, dev features",
    schedule="0 5 * * 0",
    start_date=datetime(2026, 12, 6),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=10)},
    tags=["scam-mule", "dev", "scamsim"],
) as dag:
    targets = BashOperator(task_id="calibration_targets", bash_command=f"{RUN} scamsim.calibration")
    simulate = BashOperator(
        task_id="dev_simulation", bash_command=f"{RUN} scamsim.run --size dev --months 1"
    )
    repeat = BashOperator(
        task_id="repeatability",
        bash_command=f"{RUN} scamsim.repeat --size dev --months 1 --no-files",
    )
    features = BashOperator(
        task_id="dev_features",
        bash_command=(
            f'cd "$PROJECT_DIR" && rm -rf "{FEATURES}" && '
            f'"$PROJECT_PYTHON" -m features.build --size dev --months 2 --out "{FEATURES}"'
        ),
    )
    targets >> simulate >> repeat >> features
