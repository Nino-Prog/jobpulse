"""
Extract + load: snapshot every public job posting from the tracked ATS boards into Postgres (raw layer).

Each run writes one row per (snapshot_date, ats, board, job_id) into raw.postings with the untouched JSON payload,
so every transformation lives in dbt and can be replayed from raw. Re-running a day replaces that day's snapshot
(idempotent). Boards that fail are logged in raw.extract_runs and skipped, never failing the whole run.

    python -m jobpulse.extract_load [--date YYYY-MM-DD]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import html
import json
import os
import re
import time
import urllib.request

import psycopg2
import psycopg2.extras

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "jobpulse/1.0 (portfolio data project; public job board APIs)"}
DSN = os.environ.get("JOBPULSE_DSN", "dbname=jobpulse")

DDL = """
create schema if not exists raw;
create table if not exists raw.postings (
    snapshot_date date        not null,
    ats           text        not null,
    board         text        not null,
    job_id        text        not null,
    payload       jsonb       not null,
    loaded_at     timestamptz not null default now(),
    primary key (snapshot_date, ats, board, job_id)
);
create table if not exists raw.extract_runs (
    snapshot_date date, ats text, board text, ok boolean, n_jobs int, error text, seconds real,
    run_at timestamptz default now()
);
"""


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.load(r)


def fetch(ats, board):
    """-> list of (job_id, payload). Only public, documented job-board endpoints."""
    if ats == "greenhouse":
        d = get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
        return [(str(j["id"]), j) for j in d.get("jobs", [])]
    if ats == "ashby":
        d = get(f"https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true")
        return [(str(j["id"]), j) for j in d.get("jobs", [])]
    if ats == "lever":
        return [(str(j["id"]), j) for j in get(f"https://api.lever.co/v0/postings/{board}?mode=json")]
    raise ValueError(ats)


PAY = re.compile(r"\$\s?(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])\s*(?:-|–|—|to)\s*\$?\s?(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])")


def money(x):
    x = x.replace(",", "").replace(" ", "")
    return float(x[:-1]) * 1000 if x[-1] in "kK" else float(x)


def pay_from_text(text):
    """First '$120,000 - $150,000' / '$120K-$150K' style annual range in a description (HTML is unescaped first)."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text or "")))
    for m in PAY.finditer(t):
        lo, hi = money(m.group(1)), money(m.group(2))
        if 20000 <= lo <= hi <= 1500000:
            return {"min": lo, "max": hi, "source": "description"}
    return None


def slim(p):
    """Keep the warehouse small (~70 MB/day otherwise): long text fields (HTML descriptions) are cut to 300
    characters, after pulling out the pay range (pay-transparency sections usually sit at the end)."""
    full = p.get("content") or p.get("descriptionPlain") or ""
    out = {k: (v[:300] if isinstance(v, str) and len(v) > 300 else v) for k, v in p.items()}
    if full:
        out["_pay_from_text"] = pay_from_text(full)
    return out


def boards():
    out = []
    for line in open(os.path.join(HERE, "boards.txt")):
        line = line.strip()
        if line and not line.startswith("#"):
            ats, board = line.split(":", 1)
            out.append((ats, board))
    return out


def run(snapshot_date):
    conn = psycopg2.connect(DSN)
    with conn, conn.cursor() as cur:
        cur.execute(DDL)
    results = []

    def one(ab):
        t = time.time()
        try:
            return ab, fetch(*ab), None, time.time() - t
        except Exception as e:  # noqa: BLE001 - a dead board must not sink the run
            return ab, [], f"{type(e).__name__}: {e}"[:300], time.time() - t

    with cf.ThreadPoolExecutor(12) as ex:
        results = list(ex.map(one, boards()))
    rows, runs = [], []
    for (ats, board), jobs, err, secs in results:
        runs.append((snapshot_date, ats, board, err is None, len(jobs), err, secs))
        rows += [(snapshot_date, ats, board, jid, psycopg2.extras.Json(slim(p))) for jid, p in jobs]
    with conn, conn.cursor() as cur:
        cur.execute("delete from raw.postings where snapshot_date = %s", (snapshot_date,))
        psycopg2.extras.execute_values(
            cur, "insert into raw.postings (snapshot_date, ats, board, job_id, payload) values %s "
                 "on conflict do nothing", rows, page_size=2000)
        psycopg2.extras.execute_values(
            cur, "insert into raw.extract_runs (snapshot_date, ats, board, ok, n_jobs, error, seconds) values %s", runs)
    conn.close()
    ok = sum(r[3] for r in runs)
    print(f"{snapshot_date}: {len(rows)} postings from {ok}/{len(runs)} boards")
    if ok < len(runs) * 0.5:
        raise RuntimeError("more than half the boards failed: check the network")  # lets Airflow retry
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.date.today().isoformat())
    run(ap.parse_args().date)
