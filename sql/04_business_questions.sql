-- 04_business_questions.sql
-- Queries for the descriptive business questions (P1 and P5).
-- Each query starts with a "-- name: <id>" line so notebooks can load them
-- one by one (see notebooks/02_market_today_and_headroom.ipynb).
-- Runs on PostgreSQL and DuckDB.

-- name: p1_market_today
-- P1: how big and how fast is the EV market in each ASEAN country today?
-- Each country's OWN last 12 months (latest month differs per country).
SELECT
    area,
    latest_month,
    ev_registrations_12m,
    all_registrations_12m,
    ev_share_12m,
    ev_growth_12m,                 -- last 12m vs the 12m before
    ev_yoy_avg_6m,                 -- average monthly YoY, latest 6 months
    ev_yoy_std_6m,                 -- volatility of that monthly YoY
    RANK() OVER (ORDER BY ev_registrations_12m DESC) AS rank_ev_volume,
    RANK() OVER (ORDER BY ev_share_12m DESC)         AS rank_ev_share,
    RANK() OVER (ORDER BY ev_growth_12m DESC)        AS rank_ev_growth
FROM analytics.v_latest_snapshot
WHERE is_asean
ORDER BY ev_registrations_12m DESC;

-- name: p1_share_trend
-- P1 chart: rolling 12-month EV share over time, ASEAN-5 + World reference
SELECT area, month, ev_share_roll12, ev_roll12, all_roll12
FROM analytics.v_ev_monthly
WHERE (is_asean OR area = 'World')
  AND ev_share_roll12 IS NOT NULL
  AND month >= DATE '2021-01-01'
ORDER BY area, month;

-- name: p1_world_reference
-- World reference: latest and highest rolling-12m EV share
SELECT
    MAX(CASE WHEN month = (SELECT MAX(month) FROM analytics.v_ev_monthly WHERE area = 'World')
             THEN ev_share_roll12 END) AS world_share_latest,
    MAX(ev_share_roll12)                AS world_share_max
FROM analytics.v_ev_monthly
WHERE area = 'World';

-- name: p5_headroom
-- P5: non-EV cars still sold per year = the market EV can still take over
SELECT
    area,
    latest_month,
    all_registrations_12m,
    ev_registrations_12m,
    headroom_12m,
    1 - ev_share_12m                                  AS non_ev_share_12m,
    headroom_12m / SUM(headroom_12m) OVER ()          AS share_of_asean_headroom,
    RANK() OVER (ORDER BY headroom_12m DESC)          AS rank_headroom
FROM analytics.v_latest_snapshot
WHERE is_asean
ORDER BY headroom_12m DESC;
