SELECT * FROM raw_rows;

-- CLEAN UP: what it entails:
	-- The raw rows table has 2 kinds of information - sports and summary metrics (found in labels) 
		-- split this first 

CREATE TABLE sport_tests AS
	SELECT
		fy, 
		quarter, 
		fy || '' || quarter AS period, -- format into easier string to read
		label AS sport_label, 
		COALESCE(ic, 0) as ic, -- any values which are missing replace with 0
		COALESCE(ooc, 0) AS ooc, -- any values which are missing replace with 0
		COALESCE(ic, 0) + COALESCE(ooc, 0) AS total, -- add up IC AND OC - so you get total tests per sport in and out of comp.
		total AS total_published
	FROM raw_rows 
	WHERE label NOT LIKE 'Sub-total%' -- drop any summary row values 
		AND label <> 'International' -- <> - difference frmo 
		AND label NOT LIKE 'Q%Total';-- quarterly totals are removed as well


-- sanity check: - the number of rows = 209 sport rows (34 + 37 + 35 + 36 + 31 + 36)
SELECT COUNT(*) FROM sport_tests;

-- discrepencies between testing stats published and testing stats calculated manually 
SELECT period, sport_label, ic, ooc, total, total_published
FROM sport_tests
WHERE total <> total_published;
-- CLERICAL ERROR - where the IC + OC total testing is incorrect from the testing numbers published

-- CREATE A TABLE WITH QUARTERLY TOTALS 
CREATE TABLE quarter_totals AS
	SELECT 
		fy, 
		quarter, 
		fy || ' ' || quarter AS period, -- format into easier string to read
		-- CASE picks out one summary row; MAX squashes the quarter's rows into one line
			-- ngb - national great britain --
		MAX(CASE WHEN label LIKE 'Sub-total%' THEN ic END) AS ngb_ic, 
		MAX(CASE WHEN label LIKE 'Sub-total%' THEN ooc END) AS ngb_ooc,
		MAX(CASE WHEN label LIKE 'Sub-total%' THEN total END) AS ngb_total, 
			-- international - intl
		MAX(CASE WHEN label = 'International' THEN ic END) AS intl_ic,
		MAX(CASE WHEN label = 'International' THEN ooc END) AS intl_ooc,
		MAX(CASE WHEN label = 'International' THEN total END) AS intl_total, 
    		MAX(CASE WHEN label = quarter || ' Total'  THEN total END) AS quarter_total
	FROM raw_rows
	GROUP BY fy, quarter;

SELECT * FROM quarter_totals ORDER BY period;

-- CREATE SPORT_MAP - one row per distinct sport labelled 
--DROP TABLE sport_map;
CREATE TABLE sport_map AS 
	SELECT
		DISTINCT(sport_label) AS sport_label,
		TRIM(SUBSTR(sport_label, 1, INSTR(sport_label || '(', '(') - 1)) AS sport,
		CASE 
			WHEN INSTR(sport_label, '(') > 0 
        		THEN TRIM(SUBSTR(sport_label, INSTR(sport_label, '(') + 1, INSTR(sport_label, ')') - INSTR(sport_label, '(') - 1))
        		ELSE NULL 
        		END AS ngb_code
    FROM sport_tests;

SELECT * FROM sport_map;
-- error in naming - bobsleigh is same as skeleton so adjust
UPDATE sport_map
SET sport = 'Bobsleigh & Skeleton'
WHERE sport_label = 'Bobsleigh';


-- Tables:
SELECT * FROM quarter_totals;
SELECT * FROM sport_tests;
SELECT * FROM sport_map;


-- SANITY CHECKS --
-- for each quarter, add up IC, OOC and total across all sports in sport_tests. 
-- Compare each sum with the UK NGB figures in quarter_totals. Show only the quarters where something doesn't match.

WITH sums AS (
    SELECT period,
           SUM(ic) AS sum_ic,
           SUM(ooc) AS sum_ooc,
           SUM(total) AS sum_total
    FROM sport_tests
    GROUP BY period
)
SELECT s.period,
       s.sum_ic, q.ngb_ic,
       s.sum_ooc, q.ngb_ooc,
       s.sum_total, q.ngb_total
FROM sums s
JOIN quarter_totals q ON q.period = s.period
WHERE s.sum_ic    <> q.ngb_ic
   OR s.sum_ooc   <> q.ngb_ooc
   OR s.sum_total <> q.ngb_total;
-- this means that all values and sums equate to one another - this is good !

-- Check 2: using only quarter_totals, show any quarter where the UK NGB total plus the International total isn't the quarter total.
SELECT 
	quarter_total, 
	ngb_total,
	intl_total,
	fy, 
	quarter, 
	period
FROM quarter_totals 
WHERE (intl_total + ngb_total) <> quarter_total;
-- they all equal the correct metric - no errors here

-- Final Check 3: list any sport_label in sport_tests that has no row in sport_map.
SELECT
	st.sport_label, 
	sm.sport_label AS map_labels
FROM sport_tests st 
LEFT JOIN sport_map sm 
ON st.sport_label = sm.sport_label
WHERE sm.sport_label IS NULL;
-- all sports labels are present in both tables (map and test)
		
		 
		
