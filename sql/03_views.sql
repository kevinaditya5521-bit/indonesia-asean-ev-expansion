-- 03_views.sql
-- Reusable calculations, written once so every notebook / Power BI page uses
-- the same numbers. Runs on PostgreSQL and DuckDB.
--
-- Shares are stored as fractions (0.2739), multiply by 100 only for display.
-- Rolling windows use RANGE on the calendar (not ROWS), so a missing month
-- (e.g. Bulgaria) cannot silently stretch a "12-month" window to 13 months.
-- months_in_window tells how many months were really inside the window.

DROP VIEW IF EXISTS analytics.v_latest_snapshot;
DROP VIEW IF EXISTS analytics.v_ev_monthly;

-- ---------------------------------------------------------------------------
-- v_ev_monthly: one row = area x month
-- ---------------------------------------------------------------------------
CREATE VIEW analytics.v_ev_monthly AS
WITH rolled AS (
    SELECT
        t.area,
        t.iso3_code,
        t.is_region,
        t.is_asean,
        t.month,
        t.bev_registrations,
        t.phev_registrations,
        t.ev_registrations,
        t.all_registrations,
        SUM(t.ev_registrations)  OVER w12 AS ev_roll12,
        SUM(t.all_registrations) OVER w12 AS all_roll12,
        SUM(t.bev_registrations) OVER w12 AS bev_roll12,
        COUNT(*)                 OVER w12 AS months_in_window
    FROM analytics.ev_totals t
    WINDOW w12 AS (
        PARTITION BY t.area
        ORDER BY t.month
        RANGE BETWEEN INTERVAL '11 months' PRECEDING AND CURRENT ROW
    )
)
SELECT
    r.area,
    r.iso3_code,
    r.is_region,
    r.is_asean,
    r.month,
    r.bev_registrations,
    r.phev_registrations,
    r.ev_registrations,
    r.all_registrations,
    r.all_registrations - r.ev_registrations                       AS non_ev_registrations,
    r.ev_registrations / NULLIF(r.all_registrations, 0)            AS ev_share,
    -- same calendar month one year earlier (self-join, safe with gaps)
    p.ev_registrations                                             AS ev_registrations_ly,
    r.ev_registrations / NULLIF(p.ev_registrations, 0) - 1         AS ev_yoy,
    r.months_in_window,
    CASE WHEN r.months_in_window = 12 THEN r.ev_roll12  END        AS ev_roll12,
    CASE WHEN r.months_in_window = 12 THEN r.all_roll12 END        AS all_roll12,
    CASE WHEN r.months_in_window = 12
         THEN r.ev_roll12 / NULLIF(r.all_roll12, 0) END            AS ev_share_roll12,
    CASE WHEN r.months_in_window = 12
         THEN r.bev_roll12 / NULLIF(r.ev_roll12, 0) END            AS bev_ratio_roll12
FROM rolled r
LEFT JOIN analytics.ev_totals p
       ON p.area = r.area
      AND p.month = CAST(r.month - INTERVAL '12 months' AS DATE);

-- ---------------------------------------------------------------------------
-- v_latest_snapshot: one row = area, its own latest month
-- (P1 market today + P5 headroom). Latest month differs by country, so the
-- "last 12 months" are each country's own last 12 months.
-- ---------------------------------------------------------------------------
CREATE VIEW analytics.v_latest_snapshot AS
WITH latest AS (
    SELECT area, MAX(month) AS latest_month
    FROM analytics.ev_totals
    GROUP BY area
),
last6 AS (   -- monthly YoY over the latest 6 months: level + volatility
    SELECT
        m.area,
        AVG(m.ev_yoy)         AS ev_yoy_avg_6m,
        STDDEV_SAMP(m.ev_yoy) AS ev_yoy_std_6m,
        COUNT(m.ev_yoy)       AS n_yoy_months
    FROM analytics.v_ev_monthly m
    JOIN latest l ON l.area = m.area
    WHERE m.month >  CAST(l.latest_month - INTERVAL '6 months' AS DATE)
      AND m.month <= l.latest_month
    GROUP BY m.area
)
SELECT
    m.area,
    m.iso3_code,
    m.is_region,
    m.is_asean,
    m.month                                   AS latest_month,
    m.ev_roll12                               AS ev_registrations_12m,
    m.all_roll12                              AS all_registrations_12m,
    m.all_roll12 - m.ev_roll12                AS headroom_12m,
    m.ev_share_roll12                         AS ev_share_12m,
    m.bev_ratio_roll12                        AS bev_ratio_12m,
    p.ev_roll12                               AS ev_registrations_12m_ly,
    m.ev_roll12 / NULLIF(p.ev_roll12, 0) - 1  AS ev_growth_12m,
    s.ev_yoy_avg_6m,
    s.ev_yoy_std_6m,
    s.n_yoy_months
FROM analytics.v_ev_monthly m
JOIN latest l
  ON l.area = m.area AND l.latest_month = m.month
LEFT JOIN analytics.v_ev_monthly p
  ON p.area = m.area
 AND p.month = CAST(m.month - INTERVAL '12 months' AS DATE)
LEFT JOIN last6 s
  ON s.area = m.area;
