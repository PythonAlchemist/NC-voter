"""Sync state tracking — read, write, and compare."""

from __future__ import annotations

from datetime import datetime, timezone

import duckdb


def get_sync_state(con: duckdb.DuckDBPyConnection, source_name: str) -> dict | None:
    """Return the current sync state for a source, or None if never synced."""
    row = con.execute(
        "SELECT * FROM _sync_state WHERE source_name = ?", [source_name]
    ).fetchone()
    if row is None:
        return None
    cols = [desc[0] for desc in con.description]
    return dict(zip(cols, row))


def should_sync(
    state: dict | None,
    remote_last_modified: str | None,
    remote_etag: str | None,
    remote_size: int | None,
    force: bool = False,
) -> bool:
    """Decide whether a sync is needed based on remote metadata."""
    if force or state is None:
        return True
    if state.get("status") == "failed":
        return True
    # Compare what we have
    if remote_etag and state.get("etag") == remote_etag:
        return False
    if remote_last_modified and state.get("last_modified") == remote_last_modified:
        return False
    if remote_size and state.get("file_size") == remote_size:
        return False
    return True


def upsert_sync_state(
    con: duckdb.DuckDBPyConnection,
    source_name: str,
    *,
    last_modified: str | None = None,
    etag: str | None = None,
    file_size: int | None = None,
    file_hash: str | None = None,
    row_count: int | None = None,
    status: str = "ok",
    error_message: str | None = None,
    duration_sec: float | None = None,
) -> None:
    """Insert or update the sync state for a source."""
    now = datetime.now(timezone.utc)
    con.execute(
        """
        INSERT INTO _sync_state
            (source_name, last_sync_at, last_modified, etag, file_size,
             file_hash, row_count, status, error_message, duration_sec)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (source_name) DO UPDATE SET
            last_sync_at   = excluded.last_sync_at,
            last_modified  = excluded.last_modified,
            etag           = excluded.etag,
            file_size      = excluded.file_size,
            file_hash      = excluded.file_hash,
            row_count      = excluded.row_count,
            status         = excluded.status,
            error_message  = excluded.error_message,
            duration_sec   = excluded.duration_sec
        """,
        [
            source_name, now, last_modified, etag, file_size,
            file_hash, row_count, status, error_message, duration_sec,
        ],
    )


def append_sync_log(
    con: duckdb.DuckDBPyConnection,
    source_name: str,
    started_at: datetime,
    *,
    status: str = "ok",
    row_count: int | None = None,
    error_message: str | None = None,
) -> None:
    """Append an entry to the sync log."""
    now = datetime.now(timezone.utc)
    con.execute(
        """
        INSERT INTO _sync_log (source_name, started_at, finished_at, status, row_count, error_message)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [source_name, started_at, now, status, row_count, error_message],
    )
