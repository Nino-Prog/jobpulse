-- Posted annual USD pay ranges for open US roles, by role family and seniority (only where the posting lists pay).
select
    role_family,
    seniority,
    count(*)                                                              as postings_with_pay,
    percentile_cont(0.5) within group (order by pay_min)                  as median_pay_min,
    percentile_cont(0.5) within group (order by pay_max)                  as median_pay_max,
    percentile_cont(0.5) within group (order by (pay_min + pay_max) / 2)  as median_midpoint
from {{ ref('fct_postings') }}
where is_open and is_us and pay_min is not null and coalesce(pay_currency, 'USD') = 'USD'
group by 1, 2
having count(*) >= 5
