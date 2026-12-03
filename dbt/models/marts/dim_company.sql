-- One row per tracked job board (company).
select
    ats || ':' || board                  as company_key,
    ats,
    board,
    max(company)                         as company,
    min(snapshot_date)                   as first_seen,
    max(snapshot_date)                   as last_seen,
    count(distinct posting_key)          as postings_ever
from {{ ref('stg_postings') }}
group by ats, board
