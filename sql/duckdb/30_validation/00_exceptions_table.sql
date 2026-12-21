-- Validation: one table collects every exception row; each check file inserts its findings.
CREATE OR REPLACE TABLE marts.dq_exceptions (
    check_id      VARCHAR,
    importer_id   VARCHAR,
    entry_number  VARCHAR,
    line_number   INTEGER,
    part_number   VARCHAR,
    detail        VARCHAR,
    duty_at_stake DECIMAL(18, 2)
);
