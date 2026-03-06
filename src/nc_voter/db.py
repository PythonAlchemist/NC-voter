"""DuckDB connection manager and schema initialization."""

from __future__ import annotations

import duckdb
from pathlib import Path

from nc_voter.config import DB_PATH


def get_connection(db_path: Path | None = None) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection, creating the database file if needed."""
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path))


def init_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Create metadata tables if they don't exist."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS _sync_state (
            source_name    VARCHAR PRIMARY KEY,
            last_sync_at   TIMESTAMP,
            last_modified  VARCHAR,
            etag           VARCHAR,
            file_size      BIGINT,
            file_hash      VARCHAR,
            row_count      BIGINT,
            status         VARCHAR,
            error_message  VARCHAR,
            duration_sec   DOUBLE
        )
    """)
    con.execute("""
        CREATE SEQUENCE IF NOT EXISTS _sync_log_id_seq START 1
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS _sync_log (
            id             BIGINT DEFAULT nextval('_sync_log_id_seq'),
            source_name    VARCHAR,
            started_at     TIMESTAMP,
            finished_at    TIMESTAMP,
            status         VARCHAR,
            row_count      BIGINT,
            error_message  VARCHAR
        )
    """)
