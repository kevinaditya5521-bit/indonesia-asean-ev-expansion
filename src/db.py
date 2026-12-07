"""Database helper: one interface for DuckDB (default) and PostgreSQL.

The backend is chosen with DB_BACKEND in .env (see .env.example):
- duckdb   -> local file data/ev_market.duckdb, no server or password needed
- postgres -> PostgreSQL via SQLAlchemy + psycopg2

All SQL files in sql/ are written in the subset of SQL that both engines
understand, so the same scripts run on either backend.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DUCKDB_PATH = PROJECT_ROOT / "data" / "ev_market.duckdb"

load_dotenv(PROJECT_ROOT / ".env")


def backend() -> str:
    return os.getenv("DB_BACKEND", "duckdb").strip().lower()


def load_named_queries(path: str | Path) -> dict[str, str]:
    """Split a .sql file into {name: query} using '-- name: <id>' markers."""
    queries, name, buf = {}, None, []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip().lower().startswith("-- name:"):
            if name:
                queries[name] = "\n".join(buf).strip().rstrip(";")
            name, buf = line.split(":", 1)[1].strip(), []
        elif name:
            buf.append(line)
    if name:
        queries[name] = "\n".join(buf).strip().rstrip(";")
    return queries


class Database:
    """Thin wrapper so notebooks do not care which engine is underneath."""

    def __init__(self, read_only: bool = False):
        self.backend = backend()
        if self.backend == "duckdb":
            import duckdb

            self._con = duckdb.connect(str(DUCKDB_PATH), read_only=read_only)
        elif self.backend == "postgres":
            from sqlalchemy import create_engine

            url = (
                "postgresql+psycopg2://"
                f"{os.getenv('PG_USER', 'postgres')}:{os.getenv('PG_PASSWORD', '')}"
                f"@{os.getenv('PG_HOST', 'localhost')}:{os.getenv('PG_PORT', '5432')}"
                f"/{os.getenv('PG_DATABASE', 'ev_market')}"
            )
            self._engine = create_engine(url)
        else:
            raise ValueError(f"Unknown DB_BACKEND: {self.backend!r}")

    # -- reading -----------------------------------------------------------
    def query(self, sql: str) -> pd.DataFrame:
        if self.backend == "duckdb":
            return self._con.execute(sql).df()
        return pd.read_sql(sql, self._engine)

    # -- writing -----------------------------------------------------------
    def execute(self, sql: str) -> None:
        """Run one or more SQL statements (a whole .sql file is fine)."""
        if self.backend == "duckdb":
            self._con.execute(sql)
        else:
            with self._engine.begin() as conn:
                conn.exec_driver_sql(sql)

    def run_file(self, path: str | Path) -> None:
        self.execute(Path(path).read_text(encoding="utf-8"))

    def insert_df(self, df: pd.DataFrame, table: str) -> None:
        """Append a DataFrame into an existing table (schema.table)."""
        if self.backend == "duckdb":
            self._con.register("_df_to_insert", df)
            cols = ", ".join(df.columns)
            self._con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM _df_to_insert")
            self._con.unregister("_df_to_insert")
        else:
            schema, name = table.split(".")
            df.to_sql(name, self._engine, schema=schema, if_exists="append",
                      index=False, method="multi", chunksize=5000)

    def close(self) -> None:
        if self.backend == "duckdb":
            self._con.close()
        else:
            self._engine.dispose()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
