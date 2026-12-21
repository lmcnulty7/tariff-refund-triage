-- Transpiled from sql/duckdb/20_marts/03_dim_hts.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dim_hts;

/* Dimension: HTS numbers seen in the data. Base 10-digit lines come from the USITC pull; Chapter 99 numbers */
/* come from the IEEPA reference table or the duty stack reference table (Section 122, Section 301, Section 232). */
WITH used AS (
  SELECT DISTINCT
    hts_number AS hts_number
  FROM staging.stg_entry_tariff
)
SELECT
  *
INTO marts.dim_hts
FROM (
  SELECT
    u.hts_number AS hts_number,
    CASE
      WHEN SUBSTRING(u.hts_number, 1, 2) = '99'
      THEN CAST(1 AS BIT)
      ELSE CAST(0 AS BIT)
    END AS is_chapter99,
    SUBSTRING(u.hts_number, 1, 2) AS chapter,
    SUBSTRING(u.hts_number, 1, 4) AS heading,
    COALESCE(
      h.description,
      i.description,
      s.program + ' (' + s.kind + ')',
      'Chapter 99 additional duty'
    ) AS description,
    h.general_rate_pct AS general_rate_pct,
    h.usmca_free AS usmca_free,
    COALESCE(
      i.program,
      CASE
        WHEN s.program = 'SECTION_301_CN'
        THEN 'SECTION_301'
        WHEN NOT s.program IS NULL
        THEN s.program
        WHEN SUBSTRING(u.hts_number, 1, 2) = '99'
        THEN 'OTHER_CH99'
        ELSE 'BASE'
      END
    ) AS duty_program
  FROM used AS u
  LEFT JOIN ref.hts AS h
    ON h.hts10 = u.hts_number
  LEFT JOIN (
    SELECT
      heading_digits AS heading_digits,
      MIN(program) AS program,
      MIN(description) AS description
    FROM ref.ieepa_ch99
    GROUP BY
      heading_digits
  ) AS i
    ON i.heading_digits = u.hts_number
  LEFT JOIN (
    SELECT
      heading_digits AS heading_digits,
      MIN(program) AS program,
      MIN(kind) AS kind
    FROM ref.stack_ch99
    GROUP BY
      heading_digits
  ) AS s
    ON s.heading_digits = u.hts_number
) AS temp;
