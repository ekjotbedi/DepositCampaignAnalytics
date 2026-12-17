-- Turns the two staging tables into a small star schema:
--   dim_month     one row per campaign month, joined to the ECB policy rate
--   fact_contact  one row per client contact record
-- Staging tables (stg_contact, stg_policy_rate) are loaded by src/load.py.

DROP TABLE IF EXISTS dim_month;
CREATE TABLE dim_month AS
SELECT
    c.month_start,
    CAST(strftime('%Y', c.month_start) AS INTEGER) AS year,
    -- Policy rate in force mid-month: the latest change on or before the 15th
    (SELECT r.policy_rate
       FROM stg_policy_rate r
      WHERE r.effective_date <= date(c.month_start, '+14 days')
      ORDER BY r.effective_date DESC
      LIMIT 1) AS policy_rate,
    ROUND(AVG(c.euribor3m), 3) AS avg_euribor3m
FROM stg_contact c
GROUP BY c.month_start;

DROP TABLE IF EXISTS fact_contact;
CREATE TABLE fact_contact AS
SELECT
    contact_id,
    month_start,
    age,
    CASE WHEN age < 30 THEN 'Under 30'
         WHEN age < 45 THEN '30-44'
         WHEN age < 60 THEN '45-59'
         ELSE '60 and over' END AS age_band,
    job,
    marital,
    education,
    housing,
    loan,
    contact     AS channel,
    day_of_week,
    campaign    AS calls_made,          -- calls to this client in this campaign
    poutcome    AS previous_outcome,
    previous    AS previous_contacts,
    CASE WHEN y = 'yes' THEN 1 ELSE 0 END AS subscribed
FROM stg_contact;

CREATE INDEX ix_fact_month ON fact_contact (month_start);
