-- Transpiled from sql/duckdb/30_validation/08_usmca_no_spi.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V08 USMCA_NO_SPI: USMCA-eligible part (per the client's origin records) of Canadian or Mexican origin, */
/* declared consistently with the part master, filed without the SPI "S" claim. */
INSERT INTO marts.dq_exceptions
SELECT
  'V08_USMCA_NO_SPI',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'no SPI S on ' + l.country_of_origin + ' origin, base duty ' + CAST(l.base_duty AS VARCHAR(MAX)) + ', IEEPA duty ' + CAST(l.ieepa_duty AS VARCHAR(MAX)),
  l.base_duty + l.ieepa_duty
FROM marts.fct_entry_line AS l
JOIN marts.dim_part AS p
  ON p.importer_id = l.importer_id AND p.part_number = l.part_number
WHERE
  l.country_of_origin IN ('CA', 'MX')
  AND l.country_of_origin = p.origin_country
  AND p.usmca_eligible <> 0
  AND l.spi_code IS NULL;
