# Source this before running airflow by hand:  source ~/apps/jobpulse/env.sh
export AIRFLOW_HOME="$HOME/apps/jobpulse/airflow-home"
export AIRFLOW__CORE__DAGS_FOLDER="$HOME/apps/jobpulse/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=LocalExecutor
export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="postgresql+psycopg2:///airflow?host=/var/run/postgresql"
export AIRFLOW__API__HOST=127.0.0.1
export AIRFLOW__API__PORT=8794
export AIRFLOW__CORE__EXECUTION_API_SERVER_URL=http://127.0.0.1:8794/execution/
export AIRFLOW__CORE__DEFAULT_TIMEZONE=America/New_York
export PATH="$HOME/apps/jobpulse/.venv/bin:$PATH"
