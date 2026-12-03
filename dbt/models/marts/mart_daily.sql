-- Daily market pulse: open, new and closed postings per role family (US + US-remote only).
with days as (
    select distinct snapshot_date from {{ ref('stg_postings') }}
),
daily as (
    select snapshot_date, role_family, count(*) as open_postings,
           count(*) filter (where is_remote) as open_remote,
           count(*) filter (where pay_min is not null) as with_pay
    from {{ ref('stg_postings') }}
    where is_us
    group by 1, 2
),
f as (select * from {{ ref('fct_postings') }} where is_us),
new_ as (select first_seen as snapshot_date, role_family, count(*) as new_postings from f group by 1, 2),
closed as (
    -- closed on day D = last seen on the snapshot before D
    select d.snapshot_date, f.role_family, count(*) as closed_postings
    from days d
    join lateral (select max(snapshot_date) as prev from days p where p.snapshot_date < d.snapshot_date) p on true
    join f on f.last_seen = p.prev   -- seen on the previous snapshot, gone on day D
    group by 1, 2
)
select
    daily.snapshot_date, daily.role_family, daily.open_postings, daily.open_remote, daily.with_pay,
    coalesce(new_.new_postings, 0)       as new_postings,
    coalesce(closed.closed_postings, 0)  as closed_postings
from daily
left join new_   using (snapshot_date, role_family)
left join closed using (snapshot_date, role_family)
