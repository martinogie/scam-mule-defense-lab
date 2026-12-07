# Airflow image for the Scam & Mule Defense Lab (dev on Martins' PC first, as in Bank Health).
FROM apache/airflow:3.3.2-python3.12

# LightGBM needs the OpenMP runtime.
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*
USER airflow

# The project's own libraries (numpy, pyarrow, scikit-learn, LightGBM, ...) in their own
# virtualenv, pinned by uv.lock (exported to requirements-project.txt), so they can't clash with
# Airflow's own pinned versions. Tasks run the project's commands with this Python.
COPY requirements-project.txt /tmp/requirements-project.txt
RUN python -m venv /home/airflow/project_venv \
 && /home/airflow/project_venv/bin/pip install --no-cache-dir -r /tmp/requirements-project.txt

ENV PROJECT_PYTHON=/home/airflow/project_venv/bin/python \
    PROJECT_DIR=/opt/airflow/project
