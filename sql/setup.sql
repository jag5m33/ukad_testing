-- One row per line of UKAD's table, exactly as published (no fixes here)
CREATE TABLE raw_rows (
    source_file TEXT,     -- e.g. 2025-26_Q4.pdf
    fy          TEXT,     -- financial year, e.g. 2025-26
    quarter     TEXT,     -- Q1..Q4
    page        INTEGER,  -- PDF page the row came from
    row_order   INTEGER,  -- position in the table, top to bottom
    label       TEXT,     -- sport name, or a summary row (Sub-total, International, Q4 Total...)
    ic          INTEGER,  -- in-competition tests (NULL = blank cell)
    ooc         INTEGER,  -- out-of-competition tests
    total       INTEGER   -- total as printed by UKAD
);
-- import all 6 CSV files 
SELECT * FROM raw_rows;

-- check row counts for each file 
SELECT source_file, COUNT(*) AS n_rows
FROM raw_rows 
GROUP BY source_file
ORDER BY source_file;

-- Totals: 37, 41, 39, 40, 34, 40 = 231 

