-- Analytics: the refund action list ranking in SQL (mirrors analytics.refund_triage.action_list; a test checks
-- both give the same order). Deadline bucket first, then IEEPA duty descending inside the bucket, so an entry
-- due in 3 days always ranks above one due in 15 days. No deadline yet ranks after every open deadline; a passed
-- deadline ranks last.
CREATE OR REPLACE TABLE marts.refund_action_rank AS
WITH bucketed AS (
    SELECT
        entry_number,
        importer_id,
        path_id,
        ieepa_duty,
        deadline_date,
        days_remaining,
        CASE
            WHEN days_remaining IS NULL THEN 5
            WHEN days_remaining < 0     THEN 6
            WHEN days_remaining <= 7    THEN 1
            WHEN days_remaining <= 30   THEN 2
            WHEN days_remaining <= 90   THEN 3
            ELSE 4
        END AS bucket_order
    FROM marts.refund_triage
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY bucket_order, ieepa_duty DESC, days_remaining, entry_number
    ) AS action_rank,
    *
FROM bucketed;
