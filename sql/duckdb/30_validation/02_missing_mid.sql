-- V02 MISSING_MID: manufacturer ID is blank. Flagged on every line, formal or informal, so the ERP master
-- data can be fixed at the source.
INSERT INTO marts.dq_exceptions
SELECT 'V02_MISSING_MID', importer_id, entry_number, line_number, part_number, 'MID is blank', 0
FROM marts.fct_entry_line
WHERE mid IS NULL;
