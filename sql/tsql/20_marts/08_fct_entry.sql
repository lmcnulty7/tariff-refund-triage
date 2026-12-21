-- Transpiled from sql/duckdb/20_marts/08_fct_entry.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
-- Source uses DATE_DIFF; translated by sqlglot and run on Azure SQL.
DROP TABLE IF EXISTS marts.fct_entry;

/* Fact: one row per entry with totals, liquidation timing as of the analysis date, and reconciliation. */
WITH lines AS (
  SELECT
    entry_number AS entry_number,
    COUNT_BIG(*) AS line_count,
    SUM(entered_value) AS line_entered_value,
    SUM(base_duty) AS base_duty,
    SUM(s301_duty) AS s301_duty,
    SUM(ieepa_duty) AS ieepa_duty,
    SUM(s122_duty) AS s122_duty,
    SUM(s301br_duty) AS s301br_duty,
    SUM(s301fl_duty) AS s301fl_duty,
    SUM(s232_duty) AS s232_duty,
    SUM(total_duty) AS line_total_duty
  FROM marts.fct_entry_line
  GROUP BY
    entry_number
)
SELECT
  *
INTO marts.fct_entry
FROM (
  SELECT
    h.entry_number AS entry_number,
    h.entry_type AS entry_type,
    h.importer_id AS importer_id,
    h.entry_date AS entry_date,
    h.entry_summary_date AS entry_summary_date,
    h.port_code AS port_code,
    h.mode_of_transport AS mode_of_transport,
    h.broker_id AS broker_id,
    h.country_of_export AS country_of_export,
    h.liquidation_status AS liquidation_status,
    h.liquidation_date AS liquidation_date,
    h.scheduled_liquidation_date AS scheduled_liquidation_date,
    h.extension_flag AS extension_flag,
    h.protest_filed AS protest_filed,
    h.protest_date AS protest_date,
    i.cit_action_filed AS cit_action_filed,
    p.as_of_date AS as_of_date,
    CASE
      WHEN NOT h.liquidation_date IS NULL
      THEN DATEDIFF(DAY, h.liquidation_date, p.as_of_date)
    END AS days_since_liquidation,
    l.line_count AS line_count,
    l.line_entered_value AS line_entered_value,
    h.header_total_entered_value AS header_total_entered_value,
    h.header_total_duty AS header_total_duty,
    l.line_total_duty AS line_total_duty,
    l.base_duty AS base_duty,
    l.s301_duty AS s301_duty,
    l.ieepa_duty AS ieepa_duty,
    l.s122_duty AS s122_duty,
    l.s301br_duty AS s301br_duty,
    l.s301fl_duty AS s301fl_duty,
    l.s232_duty AS s232_duty,
    h.mpf_amount AS mpf_amount,
    CASE
      WHEN ABS(l.line_total_duty - h.header_total_duty) > 0.05
      OR ABS(l.line_entered_value - h.header_total_entered_value) > 0.5
      THEN CAST(1 AS BIT)
      ELSE CAST(0 AS BIT)
    END AS header_line_mismatch
  FROM staging.stg_entry_header AS h
  JOIN lines AS l
    ON l.entry_number = h.entry_number
  JOIN staging.stg_importer AS i
    ON i.importer_id = h.importer_id
  CROSS JOIN ref.params AS p
) AS temp;
