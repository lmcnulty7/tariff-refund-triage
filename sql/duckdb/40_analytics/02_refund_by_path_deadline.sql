-- Analytics: refund dollars by importer, recovery path and deadline month, with a running total of
-- refunds at risk in deadline order (window function over the triage output).
CREATE OR REPLACE TABLE marts.refund_by_path_deadline AS
WITH by_month AS (
    SELECT
        importer_id,
        path_id,
        COALESCE(STRFTIME(deadline_date, '%Y-%m'), 'none') AS deadline_month,
        COUNT(*)            AS entries,
        SUM(ieepa_duty)     AS ieepa_duty
    FROM marts.refund_triage
    GROUP BY importer_id, path_id, COALESCE(STRFTIME(deadline_date, '%Y-%m'), 'none')
)
SELECT
    *,
    SUM(ieepa_duty) OVER (PARTITION BY importer_id ORDER BY deadline_month, path_id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_ieepa_duty
FROM by_month;
