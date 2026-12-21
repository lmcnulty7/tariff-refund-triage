-- V09 HEADER_LINE_RECON: header totals do not equal the sum of the lines (informational; often a
-- symptom of duplicate or dropped lines).
INSERT INTO marts.dq_exceptions
SELECT
    'V09_HEADER_LINE_RECON',
    importer_id,
    entry_number,
    NULL,
    NULL,
    'header duty ' || CAST(header_total_duty AS VARCHAR) || ' vs lines ' || CAST(line_total_duty AS VARCHAR),
    line_total_duty - header_total_duty
FROM marts.fct_entry
WHERE header_line_mismatch;
