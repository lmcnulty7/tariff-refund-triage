-- Dimension: country of origin with the trade program context used in the analysis.
CREATE OR REPLACE TABLE marts.dim_country AS
SELECT
    c.country_code,
    c.country_name,
    CASE WHEN c.country_code IN ('CA', 'MX') THEN TRUE ELSE FALSE END AS usmca_partner,
    CASE WHEN c.country_code = 'CN' THEN TRUE ELSE FALSE END          AS section_301_country
FROM ref.country AS c;
