"""Build the database from the raw Ember CSV files.

Steps (in order):
    1. sql/01_schema.sql      create schemas + empty tables
    2. CSV -> raw.*           copy as-is, only rename columns to snake_case
    3. sql/02_transform.sql   raw -> analytics (monthly + detail rows only)
    4. sql/03_views.sql       reusable views (EV share, rolling 12m, snapshot)
    5. row-count check        database must match the CSV files

Run from the project root:
    .venv\\Scripts\\python src\\load_data.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db import PROJECT_ROOT, Database  # noqa: E402

RAW_DIR = PROJECT_ROOT / "data" / "raw"
SQL_DIR = PROJECT_ROOT / "sql"

SALES_COLUMNS = {
    "Area": "area",
    "ISO 3 code": "iso3_code",
    "Area type": "area_type",
    "Date": "date",
    "Data frequency": "data_frequency",
    "Drivetrain": "drivetrain",
    "Is aggregate drivetrain": "is_aggregate_drivetrain",
    "Registrations": "registrations",
    "Registrations YoY change": "registrations_yoy_change",
    "Registrations YoY change (%)": "registrations_yoy_change_pct",
    "Share of registrations (%)": "share_of_registrations_pct",
    "Year-to-date registrations": "ytd_registrations",
    "Year-to-date share of registrations (%)": "ytd_share_of_registrations_pct",
    "Rolling 3-month registrations": "rolling_3m_registrations",
    "Rolling 3-month share of registrations (%)": "rolling_3m_share_pct",
    "Rolling 12-month registrations": "rolling_12m_registrations",
    "Rolling 12-month share of registrations (%)": "rolling_12m_share_pct",
    "Continent": "continent",
    "Ember region": "ember_region",
    "EU member": "eu_member",
    "OECD member": "oecd_member",
    "G20 member": "g20_member",
    "G7 member": "g7_member",
    "ASEAN member": "asean_member",
}

FLEET_COLUMNS = {
    "Area": "area",
    "ISO 3 code": "iso3_code",
    "Area type": "area_type",
    "Latest available date": "latest_available_date",
    "EV fleet (vehicles)": "ev_fleet_vehicles",
    "EV fleet electricity demand (GWh per year)": "ev_fleet_electricity_demand_gwh",
    "Oil displaced (thousand barrels of oil equivalent per year)": "oil_displaced_kboe",
    "Value of oil displaced (USD million per year)": "value_oil_displaced_musd",
    "Brent price 6-month average (USD/bbl)": "brent_price_6m_avg_usd",
}

BOOL_COLUMNS = ["is_aggregate_drivetrain", "eu_member", "oecd_member",
                "g20_member", "g7_member", "asean_member"]


def to_bool(s: pd.Series) -> pd.Series:
    """'True'/'False'/empty -> nullable boolean (empty stays NULL for regions)."""
    mapped = s.map({True: True, False: False, "True": True, "False": False})
    return mapped.astype("boolean")


def read_sales() -> pd.DataFrame:
    df = pd.read_csv(RAW_DIR / "monthly_ev_sales.csv")
    missing = set(SALES_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"CSV columns changed, missing: {missing}")
    df = df.rename(columns=SALES_COLUMNS)[list(SALES_COLUMNS.values())]
    df["date"] = pd.to_datetime(df["date"]).dt.date
    for col in BOOL_COLUMNS:
        df[col] = to_bool(df[col])
    return df


def read_fleet() -> pd.DataFrame:
    df = pd.read_csv(RAW_DIR / "monthly_ev_fleet_impact.csv")
    df = df.rename(columns=FLEET_COLUMNS)[list(FLEET_COLUMNS.values())]
    df["latest_available_date"] = pd.to_datetime(df["latest_available_date"]).dt.date
    return df


def main() -> None:
    sales, fleet = read_sales(), read_fleet()
    print(f"CSV rows: sales={len(sales):,}  fleet={len(fleet):,}")

    with Database() as db:
        print(f"Backend: {db.backend}")
        db.run_file(SQL_DIR / "01_schema.sql")
        db.insert_df(sales, "raw.ev_sales_raw")
        db.insert_df(fleet, "raw.ev_fleet_raw")
        db.run_file(SQL_DIR / "02_transform.sql")
        db.run_file(SQL_DIR / "03_views.sql")

        counts = db.query("""
            SELECT 'raw.ev_sales_raw' AS table_name, COUNT(*) AS n FROM raw.ev_sales_raw
            UNION ALL SELECT 'raw.ev_fleet_raw',      COUNT(*) FROM raw.ev_fleet_raw
            UNION ALL SELECT 'analytics.ev_sales',    COUNT(*) FROM analytics.ev_sales
            UNION ALL SELECT 'analytics.ev_totals',   COUNT(*) FROM analytics.ev_totals
        """)
        print(counts.to_string(index=False))

        n = dict(zip(counts["table_name"], counts["n"]))
        assert n["raw.ev_sales_raw"] == len(sales), "sales row count mismatch"
        assert n["raw.ev_fleet_raw"] == len(fleet), "fleet row count mismatch"
        print("OK: raw tables match the CSV files.")


if __name__ == "__main__":
    main()
