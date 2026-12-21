-- V01 MULTI_HTS_PART: line filed under an HTS number different from the part master classification,
-- restricted to parts that were filed under more than one HTS number in the period.
INSERT INTO marts.dq_exceptions
WITH part_hts AS (
    SELECT importer_id, part_number, COUNT(DISTINCT hts10) AS n_hts
    FROM marts.fct_entry_line
    GROUP BY importer_id, part_number
)
SELECT
    'V01_MULTI_HTS_PART',
    l.importer_id,
    l.entry_number,
    l.line_number,
    l.part_number,
    'filed ' || l.hts10 || ', part master ' || p.expected_hts10 || ', ' || CAST(ph.n_hts AS VARCHAR) || ' HTS used',
    l.base_duty
FROM marts.fct_entry_line AS l
JOIN marts.dim_part AS p ON p.importer_id = l.importer_id AND p.part_number = l.part_number
JOIN part_hts AS ph ON ph.importer_id = l.importer_id AND ph.part_number = l.part_number
WHERE l.hts10 <> p.expected_hts10
  AND ph.n_hts > 1;
