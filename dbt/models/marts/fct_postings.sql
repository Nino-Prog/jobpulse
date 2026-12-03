-- One row per posting ever seen: when it appeared and disappeared, plus its latest attributes.
with spans as (
    select posting_key, min(snapshot_date) as first_seen, max(snapshot_date) as last_seen,
           count(*) as days_seen
    from {{ ref('stg_postings') }}
    group by posting_key
),
latest as (
    select distinct on (posting_key) *
    from {{ ref('stg_postings') }}
    order by posting_key, snapshot_date desc
),
last_snapshot as (
    select max(snapshot_date) as d from {{ source('raw', 'postings') }}
)
select
    l.posting_key,
    l.ats || ':' || l.board                         as company_key,
    l.company, l.title, l.role_family, l.seniority, l.department,
    l.location_text, l.is_remote, l.is_us, l.workplace_type, l.employment_type,
    l.published_at, l.url, l.pay_min, l.pay_max, l.pay_currency,
    s.first_seen, s.last_seen, s.days_seen,
    s.last_seen = (select d from last_snapshot)    as is_open,
    case when s.last_seen < (select d from last_snapshot) then s.last_seen - s.first_seen + 1 end as days_listed_when_closed
from latest l
join spans s using (posting_key)
