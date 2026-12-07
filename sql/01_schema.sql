-- 01_schema.sql
-- Creates the two schemas and all base tables.
-- Written in SQL that runs on both PostgreSQL 16+ and DuckDB.
--   raw.*        : CSV copied as-is (only column names changed to snake_case)
--   analytics.*  : cleaned tables used by views, notebooks and Power BI

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;

-- Drop in dependency order so the script can be re-run safely
DROP VIEW  IF EXISTS analytics.v_latest_snapshot;
DROP VIEW  IF EXISTS analytics.v_ev_monthly;
DROP TABLE IF EXISTS analytics.ev_totals;
DROP TABLE IF EXISTS analytics.ev_sales;
DROP TABLE IF EXISTS raw.ev_sales_raw;
DROP TABLE IF EXISTS raw.ev_fleet_raw;

-- ---------------------------------------------------------------------------
-- RAW: one row = area x month x drivetrain (exactly like the Ember CSV)
-- Percent columns stay in Ember's 0-100 format here; analytics uses fractions.
-- ---------------------------------------------------------------------------
CREATE TABLE raw.ev_sales_raw (
    area                               TEXT,
    iso3_code                          TEXT,
    area_type                          TEXT,
    date                               DATE,
    data_frequency                     TEXT,
    drivetrain                         TEXT,
    is_aggregate_drivetrain            BOOLEAN,
    registrations                      DOUBLE PRECISION,
    registrations_yoy_change           DOUBLE PRECISION,
    registrations_yoy_change_pct       DOUBLE PRECISION,
    share_of_registrations_pct         DOUBLE PRECISION,
    ytd_registrations                  DOUBLE PRECISION,
    ytd_share_of_registrations_pct     DOUBLE PRECISION,
    rolling_3m_registrations           DOUBLE PRECISION,
    rolling_3m_share_pct               DOUBLE PRECISION,
    rolling_12m_registrations          DOUBLE PRECISION,
    rolling_12m_share_pct              DOUBLE PRECISION,
    continent                          TEXT,
    ember_region                       TEXT,
    eu_member                          BOOLEAN,
    oecd_member                        BOOLEAN,
    g20_member                         BOOLEAN,
    g7_member                          BOOLEAN,
    asean_member                       BOOLEAN
);

-- RAW: one row = area, latest month only
CREATE TABLE raw.ev_fleet_raw (
    area                               TEXT,
    iso3_code                          TEXT,
    latest_available_date              DATE,
    ev_fleet_vehicles                  DOUBLE PRECISION,
    ev_fleet_electricity_demand_gwh    DOUBLE PRECISION,
    oil_displaced_kboe                 DOUBLE PRECISION,
    value_oil_displaced_musd           DOUBLE PRECISION,
    brent_price_6m_avg_usd             DOUBLE PRECISION,
    area_type                          TEXT
);

-- ---------------------------------------------------------------------------
-- ANALYTICS: detail rows only, monthly only (quarterly Canada/South Africa out)
-- one row = area x month x drivetrain
-- ---------------------------------------------------------------------------
CREATE TABLE analytics.ev_sales (
    area            TEXT    NOT NULL,
    iso3_code       TEXT    NOT NULL,   -- '' for regions (World, EU)
    is_region       BOOLEAN NOT NULL,
    is_asean        BOOLEAN NOT NULL,
    month           DATE    NOT NULL,
    drivetrain      TEXT    NOT NULL,
    is_ev           BOOLEAN NOT NULL,   -- Battery electric or Plug-in hybrid
    registrations   DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (area, month, drivetrain)
);

-- ANALYTICS: one row = area x month
CREATE TABLE analytics.ev_totals (
    area                TEXT    NOT NULL,
    iso3_code           TEXT    NOT NULL,
    is_region           BOOLEAN NOT NULL,
    is_asean            BOOLEAN NOT NULL,
    month               DATE    NOT NULL,
    bev_registrations   DOUBLE PRECISION NOT NULL,
    phev_registrations  DOUBLE PRECISION NOT NULL,
    ev_registrations    DOUBLE PRECISION NOT NULL,
    all_registrations   DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (area, month)
);
