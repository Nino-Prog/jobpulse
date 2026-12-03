-- One row per posting per daily snapshot, in one common shape across the three ATS APIs.
with raw as (
    select * from {{ source('raw', 'postings') }}
),

greenhouse as (
    select
        snapshot_date, ats, board, job_id,
        coalesce(payload->>'company_name', board)                         as company,
        btrim(payload->>'title')                                          as title,
        payload->'departments'->0->>'name'                                as department,
        payload->'location'->>'name'                                      as location_text,
        (payload->'location'->>'name') ilike '%remote%'                   as is_remote,
        null::text                                                        as workplace_type,
        null::text                                                        as employment_type,
        (payload->>'first_published')::timestamptz                        as published_at,
        payload->>'absolute_url'                                          as url,
        (payload->'_pay_from_text'->>'min')::numeric                      as pay_min,
        (payload->'_pay_from_text'->>'max')::numeric                      as pay_max,
        case when payload->'_pay_from_text' is not null then 'USD' end    as pay_currency
    from raw where ats = 'greenhouse'
),

ashby as (
    select
        snapshot_date, ats, board, job_id,
        board                                                             as company,
        btrim(payload->>'title')                                          as title,
        payload->>'department'                                            as department,
        payload->>'location'                                              as location_text,
        coalesce((payload->>'isRemote')::boolean, false)                  as is_remote,
        payload->>'workplaceType'                                         as workplace_type,
        payload->>'employmentType'                                        as employment_type,
        (payload->>'publishedAt')::timestamptz                            as published_at,
        payload->>'jobUrl'                                                as url,
        sal.min_value                                                     as pay_min,
        sal.max_value                                                     as pay_max,
        sal.currency                                                      as pay_currency
    from raw
    left join lateral (
        select (c->>'minValue')::numeric as min_value, (c->>'maxValue')::numeric as max_value,
               c->>'currencyCode' as currency
        from jsonb_array_elements(coalesce(payload->'compensation'->'summaryComponents', '[]'::jsonb)) c
        where c->>'compensationType' = 'Salary' and c->>'interval' = '1 YEAR'
        limit 1
    ) sal on true
    where ats = 'ashby'
),

lever as (
    select
        snapshot_date, ats, board, job_id,
        board                                                             as company,
        btrim(payload->>'text')                                           as title,
        coalesce(payload->'categories'->>'department', payload->'categories'->>'team') as department,
        payload->'categories'->>'location'                                as location_text,
        payload->>'workplaceType' = 'remote'                              as is_remote,
        payload->>'workplaceType'                                         as workplace_type,
        payload->'categories'->>'commitment'                              as employment_type,
        to_timestamp((payload->>'createdAt')::bigint / 1000.0)            as published_at,
        payload->>'hostedUrl'                                             as url,
        case when payload->'salaryRange'->>'interval' = 'per-year-salary'
             then (payload->'salaryRange'->>'min')::numeric end           as pay_min,
        case when payload->'salaryRange'->>'interval' = 'per-year-salary'
             then (payload->'salaryRange'->>'max')::numeric end           as pay_max,
        payload->'salaryRange'->>'currency'                               as pay_currency
    from raw where ats = 'lever'
),

unioned as (
    select * from greenhouse
    union all select * from ashby
    union all select * from lever
),

cleaned as (
    -- Pay sanity: annual USD ranges between $20k and $1.5M only (some boards post typos like $315,000,000)
    select u.*,
        (pay_min between 20000 and 1500000 and pay_max between pay_min and 1500000
         and coalesce(pay_currency, 'USD') = 'USD')                       as pay_ok
    from unioned u
)

select
    ats || ':' || board || ':' || job_id                                  as posting_key,
    snapshot_date, ats, board, job_id, company, title, department, location_text, is_remote,
    workplace_type, employment_type, published_at, url,
    case when pay_ok then pay_min end                                     as pay_min,
    case when pay_ok then pay_max end                                     as pay_max,
    case when pay_ok then pay_currency end                                as pay_currency,
    {{ role_family('title') }}                                            as role_family,
    {{ seniority('title') }}                                              as seniority,
    -- US or US-remote: a US state/city/"United States" in the location, or remote without another country named
    (location_text ~* '(united states|\musa?\M|\m(remote|anywhere)\M.*\mus\M|, ?(al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy|dc)\M|new york|san francisco|seattle|austin|boston|chicago|denver|los angeles|atlanta|raleigh|durham|alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming)'
     or (is_remote and location_text !~* '(canada|uk|united kingdom|europe|emea|apac|india|germany|ireland|london|toronto|mexico|brazil|australia|singapore|japan|poland|spain|france|netherlands|israel|latam|amsterdam|berlin|munich|paris|stockholm|copenhagen|zurich|tel aviv|bangalore|bengaluru|hyderabad|sydney|melbourne|tokyo|seoul|sao paulo|são paulo|buenos aires|dublin|lisbon|warsaw|prague|vancouver|montreal|ottawa|manila|cape town|nairobi|lagos|dubai|riyadh)'))
                                                                          as is_us
from cleaned
