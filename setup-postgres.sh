#!/usr/bin/env bash
# One-time: install PostgreSQL for the JobPulse portfolio project. Run it yourself:  bash ~/apps/jobpulse/setup-postgres.sh
# - Ubuntu's own PostgreSQL package. It listens on this server only (localhost), no new ports open to the internet.
# - Creates a database user "nino" (logs in as your Linux user, no password) and two databases:
#   jobpulse (the project's data) and airflow (Airflow's own bookkeeping).
set -e
echo "1/3 Installing PostgreSQL (asks for your password once)..."
sudo apt-get update -q
sudo apt-get install -y -q postgresql
echo "2/3 Creating the database user 'nino' and the databases..."
sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nino') THEN CREATE ROLE nino LOGIN; END IF;
END $$;
SQL
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='jobpulse'" | grep -q 1 || sudo -u postgres createdb -O nino jobpulse
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='airflow'" | grep -q 1 || sudo -u postgres createdb -O nino airflow
echo "3/3 Checking..."
psql -d jobpulse -tAc "select 'connected to ' || current_database() || ' as ' || current_user"
sudo ss -ltnp | grep 5432 | awk '{print "listening on " $4 " (local only)"}'
echo "✅ Done. Tell Claude."
