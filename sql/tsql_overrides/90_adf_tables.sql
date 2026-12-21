-- Azure SQL only: the table the ADF data flow writes (one row per entry line that carries an
-- IEEPA Chapter 99 number and IEEPA duty above zero). The data flow truncates and reloads it on every run.
DROP TABLE IF EXISTS marts.adf_ieepa_line_duty;
CREATE TABLE marts.adf_ieepa_line_duty (
    entry_number       NVARCHAR(40)   NOT NULL,
    line_number        INT            NOT NULL,
    ieepa_tariff_lines INT            NOT NULL,
    ieepa_duty         DECIMAL(18, 2) NOT NULL,
    CONSTRAINT pk_adf_ieepa_line_duty PRIMARY KEY (entry_number, line_number)
);
