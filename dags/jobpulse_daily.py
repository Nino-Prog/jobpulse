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
    schedule="15 12 * * *",  # 12:15 UTC = 7:15 AM New York (winter)
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["jobpulse", "portfolio"],
    doc_md=__doc__,
)
def jobpulse_daily():
    @task
    def extract_load(ds=None):
        sys.path.insert(0, ROOT)
        from jobpulse.extract_load import run
        return run(ds)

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
