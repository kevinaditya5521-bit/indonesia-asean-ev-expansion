-- 02_transform.sql
-- raw -> analytics. Run after src/load_data.py has filled the raw tables.
--
-- Cleaning rules (see notebook 01, section 8):
--   1. Monthly data only        -> Canada & South Africa (quarterly) are dropped
--   2. Detail drivetrains only  -> the two aggregate rows are NOT copied, so
--                                  nothing can be double counted later
--   3. Registrations not null   -> (all nulls are quarterly rows anyway)
--   4. Regions kept, iso3 = ''  -> World/EU are needed as reference lines

DELETE FROM analytics.ev_totals;
DELETE FROM analytics.ev_sales;

INSERT INTO analytics.ev_sales
    (area, iso3_code, is_region, is_asean, month, drivetrain, is_ev, registrations)
SELECT
    area,
    COALESCE(iso3_code, '')                                AS iso3_code,
    area_type = 'Region'                                   AS is_region,
    COALESCE(asean_member, FALSE)                          AS is_asean,
    date                                                   AS month,
    drivetrain,
    drivetrain IN ('Battery electric', 'Plug-in hybrid')   AS is_ev,
    registrations
FROM raw.ev_sales_raw
WHERE data_frequency = 'Monthly'
  AND is_aggregate_drivetrain = FALSE
  AND registrations IS NOT NULL;

-- Totals are rebuilt from the detail rows (not copied from Ember's aggregate
-- rows). Notebook 01 checks that both give the same numbers.
INSERT INTO analytics.ev_totals
    (area, iso3_code, is_region, is_asean, month,
     bev_registrations, phev_registrations, ev_registrations, all_registrations)
SELECT
    area,
    iso3_code,
    is_region,
    is_asean,
    month,
    SUM(CASE WHEN drivetrain = 'Battery electric' THEN registrations ELSE 0 END) AS bev_registrations,
    SUM(CASE WHEN drivetrain = 'Plug-in hybrid'   THEN registrations ELSE 0 END) AS phev_registrations,
    SUM(CASE WHEN is_ev THEN registrations ELSE 0 END)                           AS ev_registrations,
    SUM(registrations)                                                           AS all_registrations
FROM analytics.ev_sales
GROUP BY area, iso3_code, is_region, is_asean, month;
