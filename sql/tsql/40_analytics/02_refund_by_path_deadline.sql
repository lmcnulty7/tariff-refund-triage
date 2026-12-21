-- Transpiled from sql/duckdb/40_analytics/02_refund_by_path_deadline.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
-- Source uses STRFTIME; translated by sqlglot and run on Azure SQL.
-- sqlglot warning: 'NULLS LAST' translation not supported in window function SUM
DROP TABLE IF EXISTS marts.refund_by_path_deadline;

/* Analytics: refund dollars by importer, recovery path and deadline month, with a running total of */
/* refunds at risk in deadline order (window function over the triage output). */
WITH by_month AS (
  SELECT
    importer_id AS importer_id,
    path_id AS path_id,
    COALESCE(FORMAT(deadline_date, 'yyyy-MM'), 'none') AS deadline_month,
    COUNT_BIG(*) AS entries,
    SUM(ieepa_duty) AS ieepa_duty
  FROM marts.refund_triage
  GROUP BY
    importer_id,
    path_id,
    COALESCE(FORMAT(deadline_date, 'yyyy-MM'), 'none')
)
SELECT
  *
INTO marts.refund_by_path_deadline
FROM (
  SELECT
    *,
    SUM(ieepa_duty) OVER (
      PARTITION BY importer_id
      ORDER BY deadline_month, path_id
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_ieepa_duty
  FROM by_month
) AS temp;
