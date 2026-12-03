# JobPulse: a live tracker of US tech hiring

**Live dashboard:** https://nino-prog.github.io/jobpulse/

Every morning an Airflow DAG snapshots the public job boards of ~250 tech companies (Greenhouse, Ashby and Lever
APIs), lands the raw JSON in PostgreSQL, models it with dbt, tests it, and publishes a static dashboard:
open roles, new and closed postings, remote share, posted pay and seniority mix by role type.

```
 Greenhouse / Ashby / Lever APIs
            │  extract_load (Python, 12 threads, idempotent per day)
            ▼
   raw.postings (jsonb, one row per posting per day) + raw.extract_runs (per-board status)
            │  dbt build
            ▼
   staging.stg_postings   one shape across 3 ATS APIs · role family + seniority taxonomy · US flag · pay
            ▼
   marts.dim_company · marts.fct_postings (first/last seen, open/closed, days listed)
   marts.mart_daily (open / new / closed per role family per day) · marts.mart_pay (median posted pay)
            │  dashboard/build.py
            ▼
   static HTML + data.json  →  GitHub Pages
```

## Design choices
- **Raw first, transform in dbt.** Payloads are stored untouched (long HTML cut to 2,000 chars after the pay
  range is extracted), so every model can be rebuilt from history.
- **Snapshots, not upserts.** A posting's lifetime (first seen → last seen) falls out of daily snapshots,
  which gives "new" and "closed" counts and time-to-close without relying on the ATS's own dates.
- **Idempotent loads.** Re-running a day replaces that day's snapshot; a board that fails is logged in
  `raw.extract_runs` and skipped. The task fails (and Airflow retries) only if most boards fail.
- **Tests.** Uniqueness of postings per day and of the fact table, accepted role families, referential
  integrity from facts to companies, not-null keys.
- **No secrets in the repo.** Postgres runs locally with peer authentication over the Unix socket.

## Stack
Python 3.12 · Apache Airflow 3.4 (LocalExecutor, Postgres metadata DB) · PostgreSQL 16 · dbt-core 1.12 +
dbt-postgres · static HTML/SVG dashboard (no JS framework) · GitHub Pages · systemd.

## Run it yourself
```bash
python -m venv .venv && .venv/bin/pip install "apache-airflow[postgres]==3.4.0" \
  --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt
python -m venv .dbt-venv && .dbt-venv/bin/pip install dbt-core dbt-postgres
createdb jobpulse && createdb airflow
.venv/bin/python -m jobpulse.extract_load          # one snapshot
cd dbt && ../.dbt-venv/bin/dbt build --profiles-dir .
cd .. && .venv/bin/python -m dashboard.build       # → site/index.html
source env.sh && airflow db migrate && airflow standalone   # schedule it
```

## Caveats
Role family and seniority come from job titles (regex taxonomy in `dbt/macros/classify.sql`), "US" is inferred
from location text, and pay is only what postings disclose. Companies tracked are a fixed list of tech employers,
not the whole market.
