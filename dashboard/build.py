"""
Build the public JobPulse dashboard from the dbt marts: site/index.html (self-contained) + site/data.json.
"""
import datetime as dt
import html
import json
import os

import psycopg2
import psycopg2.extras

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
DSN = os.environ.get("JOBPULSE_DSN", "dbname=jobpulse")
E = html.escape


def q(cur, sql, *a):
    cur.execute(sql, a)
    return [dict(r) for r in cur.fetchall()]


def fetch():
    with psycopg2.connect(DSN) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        last = q(cur, "select max(snapshot_date) d from marts.mart_daily")[0]["d"]
        days = q(cur, """select snapshot_date, sum(open_postings) open, sum(new_postings) new_, sum(closed_postings) closed,
                                sum(open_remote) remote, sum(with_pay) with_pay
                         from marts.mart_daily group by 1 order by 1""")
        fam = q(cur, """select role_family, open_postings, open_remote, new_postings, closed_postings
                        from marts.mart_daily where snapshot_date = %s order by open_postings desc""", last)
        pay = q(cur, """select role_family, sum(postings_with_pay) n,
                               round(percentile_disc(0.5) within group (order by median_midpoint)) mid
                        from marts.mart_pay group by 1 having sum(postings_with_pay) >= 10 order by mid desc""")
        sen = q(cur, """select role_family, seniority, count(*) n from marts.fct_postings
                        where is_open and is_us and role_family in ('Software engineering','Data engineering',
                              'Analytics & BI','Data science & ML') group by 1, 2""")
        fresh = q(cur, """select title, company, location_text, url, first_seen, pay_min, pay_max from marts.fct_postings
                          where is_open and is_us and seniority in ('Entry','Mid / unspecified')
                            and role_family in ('Data engineering','Analytics & BI','Software engineering')
                          order by first_seen desc, published_at desc nulls last limit 15""")
        cos = q(cur, "select count(*) n from marts.dim_company where last_seen = %s", last)[0]["n"]
    return dict(last=last, days=days, fam=fam, pay=pay, sen=sen, fresh=fresh, companies=cos)


def money(x):
    return f"${x / 1000:,.0f}k" if x else "–"


def line_svg(days):
    pts = [(d["snapshot_date"], int(d["open"])) for d in days]
    W, H, L, B, T = 760, 230, 56, 30, 16
    if len(pts) < 2:
        return ("<p class='muted'>The trend line appears from the second daily snapshot onward: history builds up "
                "every morning.</p>")
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    pad = max(1, (hi - lo) * 0.15)
    lo, hi = max(0, lo - pad), hi + pad
    x = lambda i: L + i * (W - L - 16) / (len(pts) - 1)  # noqa: E731
    y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    grid = "".join(f"<line x1='{L}' x2='{W - 16}' y1='{y(v):.1f}' y2='{y(v):.1f}' class='grid'/>"
                   f"<text x='{L - 8}' y='{y(v) + 4:.1f}' text-anchor='end' class='axis'>{v:,.0f}</text>"
                   for v in (lo + (hi - lo) * k / 3 for k in range(4)))
    path = " ".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts))
    step = max(1, len(pts) // 6)
    xl = "".join(f"<text x='{x(i):.1f}' y='{H - 8}' text-anchor='middle' class='axis'>{d:%b %-d}</text>"
                 for i, (d, _) in enumerate(pts) if i % step == 0 or i == len(pts) - 1)
    hits = "".join(f"<g class='hit'><rect x='{x(i) - 8:.1f}' y='{T}' width='16' height='{H - T - B}' fill='transparent'/>"
                   f"<circle cx='{x(i):.1f}' cy='{y(v):.1f}' r='4' class='dot'/><title>{d:%a %b %-d}: {v:,} open roles</title></g>"
                   for i, (d, v) in enumerate(pts))
    return (f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='Open US tech-company roles per day'>{grid}{xl}"
            f"<path d='{path}' class='line'/>{hits}</svg>")


def bars(rows, label, value, fmt=lambda v: f"{v:,}", title=""):
    if not rows:
        return "<p class='muted'>No data yet.</p>"
    mx = max(float(r[value]) for r in rows) or 1
    out = [f"<div class='bars' role='img' aria-label='{E(title)}'>"]
    for r in rows:
        w = float(r[value]) / mx * 100
        out.append(f"<div class='bar-row' title='{E(str(r[label]))}: {E(fmt(r[value]))}'><span class='bl'>{E(str(r[label]))}</span>"
                   f"<span class='track'><span class='fill' style='width:{w:.1f}%'></span></span>"
                   f"<span class='bv'>{E(fmt(r[value]))}</span></div>")
    return "".join(out) + "</div>"


def build():
    d = fetch()
    os.makedirs(SITE, exist_ok=True)
    json.dump(d, open(os.path.join(SITE, "data.json"), "w"), default=str, indent=1)
    today = d["days"][-1] if d["days"] else {"open": 0, "new_": 0, "closed": 0, "remote": 0, "with_pay": 0}
    o = int(today["open"] or 0)
    tiles = [("Open US roles", f"{o:,}", f"at {d['companies']} companies"),
             ("New today", f"{int(today['new_'] or 0):,}" if len(d["days"]) > 1 else "–",
              "first seen this morning" if len(d["days"]) > 1 else "day 1 is the baseline"),
             ("Closed since yesterday", f"{int(today['closed'] or 0):,}" if len(d["days"]) > 1 else "–",
              "taken down from the boards" if len(d["days"]) > 1 else "counted from day 2"),
             ("Remote", f"{(today['remote'] or 0) / o:.0%}" if o else "–", "of open US roles"),
             ("Pay posted", f"{(today['with_pay'] or 0) / o:.0%}" if o else "–", "list a salary range")]
    sen_tab = {}
    for r in d["sen"]:
        sen_tab.setdefault(r["role_family"], {})[r["seniority"]] = r["n"]
    levels = ["Intern", "Entry", "Mid / unspecified", "Senior", "Staff+", "Lead & management"]
    sen_rows = "".join("<tr><td>" + E(f) + "</td>" + "".join(
        f"<td>{v.get(l, 0) / max(1, sum(v.values())):.0%}</td>" for l in levels) + f"<td>{sum(v.values()):,}</td></tr>"
        for f, v in sorted(sen_tab.items(), key=lambda kv: -sum(kv[1].values())))
    fresh = "".join(f"<li><a href='{E(r['url'] or '#')}'>{E(r['title'])}</a> · {E(r['company'])} "
                    f"<span class='muted'>· {E((r['location_text'] or '')[:40])}"
                    + (f" · {money(r['pay_min'])}–{money(r['pay_max'])}" if r["pay_min"] else "") + "</span></li>"
                    for r in d["fresh"])
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>JobPulse · live US tech hiring tracker</title>
<meta name="description" content="Daily snapshot of open roles at {d['companies']} US tech companies: what's open, what's new, remote share and posted pay.">
<style>
:root{{--bg:#fbfaf7;--card:#fff;--ink:#191816;--muted:#64605a;--line:#e7e2d8;--s1:#257de0;--track:#eef1f6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#131211;--card:#191919;--ink:#efefef;--muted:#9c9c9c;--line:#302c27;--s1:#338ced;--track:#24272d}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:900px;margin:0 auto;padding:40px 18px 56px}}a{{color:var(--s1);text-decoration:none}}a:hover{{text-decoration:underline}}
h1{{font-size:2rem;margin:0 0 4px;letter-spacing:-.02em}}h2{{font-size:1.05rem;margin:34px 0 10px}}.muted{{color:var(--muted)}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;margin-top:18px}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
.tile b{{display:block;font-size:1.6rem;font-variant-numeric:tabular-nums}}.tile small{{color:var(--muted);font-size:.82rem}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}}
svg{{width:100%;height:auto;display:block}}.line{{fill:none;stroke:var(--s1);stroke-width:2;stroke-linejoin:round}}
.dot{{fill:var(--s1);stroke:var(--card);stroke-width:2;opacity:0}}.hit:hover .dot{{opacity:1}}
.grid{{stroke:var(--line)}}.axis{{fill:var(--muted);font-size:11px;font-variant-numeric:tabular-nums}}
.bar-row{{display:grid;grid-template-columns:190px 1fr 70px;gap:10px;align-items:center;padding:3px 0}}
.bl{{font-size:.9rem}}.bv{{text-align:right;font-variant-numeric:tabular-nums;font-size:.9rem}}
.track{{background:var(--track);border-radius:4px;height:14px;display:block}}.fill{{display:block;height:14px;background:var(--s1);border-radius:0 4px 4px 0}}
.bar-row:hover .fill{{filter:brightness(1.15)}}
table{{border-collapse:collapse;width:100%;font-size:.88rem;font-variant-numeric:tabular-nums}}th,td{{padding:5px 8px;border-bottom:1px solid var(--line);text-align:right}}
th:first-child,td:first-child{{text-align:left}}th{{color:var(--muted);font-weight:600}}.scroll{{overflow-x:auto}}
ul{{padding-left:18px;margin:0}}li{{margin:4px 0}}footer{{margin-top:44px;color:var(--muted);font-size:.88rem}}
@media (max-width:560px){{.bar-row{{grid-template-columns:120px 1fr 56px}}}}
</style></head><body><main>
<p><a href="../">← Nino Ombongi</a></p>
<h1>JobPulse</h1>
<p class="muted">A live tracker of US hiring at {d['companies']} tech companies, rebuilt every morning from their public job boards.
Last snapshot: {d['last']:%A, %B %-d, %Y}.</p>
<div class="tiles">{"".join(f"<div class='tile'><small>{E(a)}</small><b>{E(b)}</b><small>{E(c)}</small></div>" for a, b, c in tiles)}</div>
<h2>Open US roles per day</h2><div class="card">{line_svg(d["days"])}</div>
<h2>Open roles by type (today)</h2><div class="card">{bars(d["fam"], "role_family", "open_postings", title="Open roles by type")}</div>
<h2>Median posted pay, midpoint of the range</h2>
<div class="card">{bars(d["pay"], "role_family", "mid", fmt=money, title="Median posted pay by role type")}
<p class="muted" style="margin:8px 0 0">Only open US roles that list an annual USD range; types with 10+ such postings.</p></div>
<h2>How senior are the openings?</h2>
<div class="card scroll"><table><tr><th>Type</th>{"".join(f"<th>{E(l)}</th>" for l in levels)}<th>Open</th></tr>{sen_rows}</table>
<p class="muted" style="margin:8px 0 0">Seniority is read from the job title; "Mid / unspecified" means the title doesn't say.</p></div>
<h2>Newest entry and mid-level data & software roles</h2><div class="card"><ul>{fresh or "<li class='muted'>None today.</li>"}</ul></div>
<footer>How it works: an Airflow DAG snapshots ~250 Greenhouse, Ashby and Lever job boards each morning into PostgreSQL (raw JSON),
dbt models it into staging → a posting fact table and daily marts (with tests), and this page is generated from the marts.
Code: <a href="https://github.com/Nino-Prog/jobpulse">github.com/Nino-Prog/jobpulse</a> · Data: <a href="data.json">data.json</a></footer>
</main></body></html>"""
    open(os.path.join(SITE, "index.html"), "w").write(page)
    return os.path.join(SITE, "index.html")


if __name__ == "__main__":
    print(build())
