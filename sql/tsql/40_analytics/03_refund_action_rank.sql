-- Transpiled from sql/duckdb/40_analytics/03_refund_action_rank.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.refund_action_rank;

/* Analytics: the refund action list ranking in SQL (mirrors analytics.refund_triage.action_list; a test checks */
/* both give the same order). Deadline bucket first, then IEEPA duty descending inside the bucket, so an entry */
/* due in 3 days always ranks above one due in 15 days. No deadline yet ranks after every open deadline; a passed */
/* deadline ranks last. */
WITH bucketed AS (
  SELECT
    entry_number AS entry_number,
    importer_id AS importer_id,
    path_id AS path_id,
    ieepa_duty AS ieepa_duty,
    deadline_date AS deadline_date,
    days_remaining AS days_remaining,
    CASE
      WHEN days_remaining IS NULL
      THEN 5
      WHEN days_remaining < 0
      THEN 6
      WHEN days_remaining <= 7
      THEN 1
      WHEN days_remaining <= 30
      THEN 2
      WHEN days_remaining <= 90
      THEN 3
      ELSE 4
    END AS bucket_order
  FROM marts.refund_triage
)
SELECT
  *
INTO marts.refund_action_rank
FROM (
  SELECT
    ROW_NUMBER() OVER (
      ORDER BY CASE WHEN bucket_order IS NULL THEN 1 ELSE 0 END, bucket_order, ieepa_duty DESC, CASE WHEN days_remaining IS NULL THEN 1 ELSE 0 END, days_remaining, CASE WHEN entry_number IS NULL THEN 1 ELSE 0 END, entry_number
    ) AS action_rank,
    *
  FROM bucketed
) AS temp;
