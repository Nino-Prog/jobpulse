"""
JobPulse daily pipeline (Airflow 3).

extract_load ──▶ dbt_build (run + test, staging → marts) ──▶ build_dashboard ──▶ publish
     │                     │                                     │                    │
 raw.postings        staging.* / marts.*                site/index.html       GitHub Pages
"""
import os
import sys
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

ROOT = os.path.expanduser("~/apps/jobpulse")
DBT = f"{ROOT}/.dbt-venv/bin/dbt"


@dag(
    dag_id="jobpulse_daily",
    schedule="15 7 * * *",  # 7:15 AM New York (the deployment's default_timezone)
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["jobpulse", "portfolio"],
    doc_md=__doc__,
)
def jobpulse_daily():
    @task
    def extract_load():
        # The snapshot is labeled with the day it was actually captured (New York), not Airflow's data-interval
        # start (which would be "yesterday" for a daily schedule, and is empty for manual runs in Airflow 3).
        sys.path.insert(0, ROOT)
        from zoneinfo import ZoneInfo
        from jobpulse.extract_load import run
        return run(datetime.now(ZoneInfo("America/New_York")).date().isoformat())

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {ROOT}/dbt && {DBT} build --profiles-dir . --fail-fast",
    )

    @task
    def build_dashboard():
        sys.path.insert(0, ROOT)
        from dashboard.build import build
        return build()

    publish = BashOperator(task_id="publish", bash_command=f"bash {ROOT}/publish.sh ")

    extract_load() >> dbt_build >> build_dashboard() >> publish


jobpulse_daily()
