-- Dimension: calendar date covering entry, liquidation and deadline dates.
CREATE OR REPLACE TABLE marts.dim_date AS
SELECT
    CAST(d AS DATE)                              AS date_key,
    EXTRACT(year FROM d)                         AS year,
    EXTRACT(quarter FROM d)                      AS quarter,
    EXTRACT(month FROM d)                        AS month,
    STRFTIME(d, '%Y-%m')                         AS year_month,
    EXTRACT(isodow FROM d)                       AS iso_weekday,
    CASE WHEN CAST(d AS DATE) BETWEEN (SELECT ieepa_start FROM ref.params)
                                  AND (SELECT ieepa_end FROM ref.params)
         THEN TRUE ELSE FALSE END                AS in_ieepa_window
FROM generate_series(DATE '2024-01-01', DATE '2029-12-31', INTERVAL 1 DAY) AS g(d);
