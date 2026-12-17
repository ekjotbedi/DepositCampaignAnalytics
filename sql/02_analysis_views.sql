-- Monthly performance, with month-over-month change and a running total
DROP VIEW IF EXISTS v_month_performance;
CREATE VIEW v_month_performance AS
WITH monthly AS (
    SELECT f.month_start,
           d.policy_rate,
           COUNT(*)           AS clients,
           SUM(f.calls_made)  AS calls,
           SUM(f.subscribed)  AS deposits,
           1.0 * SUM(f.subscribed) / COUNT(*) AS conversion
    FROM fact_contact f
    JOIN dim_month d USING (month_start)
    GROUP BY f.month_start, d.policy_rate
)
SELECT *,
       conversion - LAG(conversion) OVER (ORDER BY month_start) AS change_vs_prior_month,
       SUM(deposits) OVER (ORDER BY month_start)                AS running_deposits
FROM monthly;

-- What each extra call is worth.
-- A client with calls_made = 4 received calls 1, 2, 3 and 4, so the number of
-- nth calls ever placed is the number of clients with calls_made >= n.
DROP VIEW IF EXISTS v_call_attempts;
CREATE VIEW v_call_attempts AS
WITH RECURSIVE numbers(call_number) AS (   -- 1, 2, 3 ... so no call number is skipped
    SELECT 1
    UNION ALL
    SELECT call_number + 1 FROM numbers
    WHERE call_number < (SELECT MAX(calls_made) FROM fact_contact)
),
ended AS (
    SELECT calls_made       AS call_number,
           COUNT(*)         AS clients_ended,
           SUM(subscribed)  AS deposits
    FROM fact_contact
    GROUP BY calls_made
),
reached AS (
    SELECT n.call_number,
           COALESCE(e.deposits, 0) AS deposits,
           SUM(COALESCE(e.clients_ended, 0)) OVER (ORDER BY n.call_number DESC) AS calls_placed
    FROM numbers n
    LEFT JOIN ended e USING (call_number)
)
SELECT call_number,
       calls_placed,
       deposits,
       1.0 * deposits / calls_placed                 AS deposit_rate,
       SUM(calls_placed) OVER (ORDER BY call_number) AS cumulative_calls,
       SUM(deposits)     OVER (ORDER BY call_number) AS cumulative_deposits
FROM reached;

-- Conversion by client segment, ranked inside each dimension
DROP VIEW IF EXISTS v_segment_performance;
CREATE VIEW v_segment_performance AS
WITH s AS (
    SELECT 'Job' AS dimension, job AS segment, subscribed FROM fact_contact
    UNION ALL SELECT 'Age band', age_band, subscribed FROM fact_contact
    UNION ALL SELECT 'Channel', channel, subscribed FROM fact_contact
    UNION ALL SELECT 'Previous campaign', previous_outcome, subscribed FROM fact_contact
)
SELECT dimension,
       segment,
       COUNT(*)        AS clients,
       SUM(subscribed) AS deposits,
       1.0 * SUM(subscribed) / COUNT(*) AS conversion,
       RANK() OVER (PARTITION BY dimension
                    ORDER BY 1.0 * SUM(subscribed) / COUNT(*) DESC) AS rank_in_dimension
FROM s
GROUP BY dimension, segment;

-- Channel comparison inside each month, because channel mix changed over time
DROP VIEW IF EXISTS v_channel_by_month;
CREATE VIEW v_channel_by_month AS
SELECT month_start,
       SUM(channel = 'cellular')                              AS cellular_clients,
       SUM(channel = 'telephone')                             AS telephone_clients,
       AVG(CASE WHEN channel = 'cellular'  THEN subscribed END) AS cellular_conversion,
       AVG(CASE WHEN channel = 'telephone' THEN subscribed END) AS telephone_conversion
FROM fact_contact
GROUP BY month_start;
