{# Job-title taxonomy. Order matters: the first match wins. #}
{% macro role_family(title) -%}
case
    when {{ title }} ~* '\m(data engineer|analytics engineer|etl|data platform|data infrastructure|data pipeline)' then 'Data engineering'
    when {{ title }} ~* '\m(machine learning|ml engineer|\mml\M|ai engineer|research (engineer|scientist)|data scientist|applied scientist)' then 'Data science & ML'
    when {{ title }} ~* '\m(data analyst|business intelligence|\mbi\M|analytics|insights analyst|reporting analyst)' then 'Analytics & BI'
    when {{ title }} ~* '\m(site reliability|\msre\M|devops|platform engineer|infrastructure engineer|cloud engineer|production engineer)' then 'Platform, DevOps & SRE'
    when {{ title }} ~* '\m(security|privacy engineer|detection|threat)' then 'Security'
    when {{ title }} ~* '\m(software|backend|back-end|front ?end|front-end|full[- ]?stack|mobile|ios|android|web developer|developer|engineer, (product|growth|payments))' then 'Software engineering'
    when {{ title }} ~* '\m(product manager|product owner|designer|ux|ui\M|product design|research(er)?\M)' then 'Product & design'
    when {{ title }} ~* '\m(account executive|account manager|sales|business development|\msdr\M|\mbdr\M|partner(ship)?s?\M|partner development|solutions? (engineer|consultant|architect)|solution consulting|deal desk|revenue)' then 'Sales'
    when {{ title }} ~* '\m(marketing|growth|content|brand|communications|seo|demand gen)' then 'Marketing'
    when {{ title }} ~* '\m(customer|support|success|onboarding|implementation)' then 'Customer'
    when {{ title }} ~* '\m(engineer|engineering)' then 'Other engineering'
    when {{ title }} ~* '\m(recruit|talent|people|hr\M|human resources|payroll|benefits|finance|financial|accounting|accountant|controller|tax|treasury|audit|legal|counsel|attorney|paralegal|compliance|procurement)' then 'People, finance & legal'
    when {{ title }} ~* '\m(operations|strategy|strategist|program manager|project manager|business analyst|chief of staff|analyst|planning|supply chain|logistics|facilities|workplace|consult)' then 'Operations & strategy'
    else 'Other'
end
{%- endmacro %}

{% macro seniority(title) -%}
case
    when {{ title }} ~* '\m(intern|internship|co-op|apprentice)\M' then 'Intern'
    when {{ title }} ~* '\m(vp|vice president|director|head of|chief|manager|lead)\M' then 'Lead & management'
    when {{ title }} ~* '\m(staff|principal|distinguished|architect|fellow)' then 'Staff+'
    when {{ title }} ~* '\m(senior|sr\.?|iii|iv)\M' then 'Senior'
    when {{ title }} ~* '\m(junior|jr|entry[- ]level|new grad|graduate|early career)\M'
      or {{ title }} ~ '\m(Engineer|Developer|Analyst|Scientist|Associate) (I|1)\M' then 'Entry'
    else 'Mid / unspecified'
end
{%- endmacro %}
