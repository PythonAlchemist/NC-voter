"""CLI interface for NC Voter ETL."""

from __future__ import annotations

import time
from datetime import datetime, timezone

import click
from rich.console import Console
from rich.table import Table

from nc_voter.config import DB_PATH, SOURCES
from nc_voter.db import get_connection, init_schema
from nc_voter.pipeline.extract import download_and_extract, head_metadata
from nc_voter.pipeline.load import create_indexes, find_data_file, load_into_duckdb
from nc_voter.pipeline.state import (
    append_sync_log,
    get_sync_state,
    should_sync,
    upsert_sync_state,
)

console = Console()


@click.group()
def cli():
    """NC Voter data pipeline."""


@cli.command()
@click.option("--source", "source_name", help="Source name to sync")
@click.option("--all", "sync_all", is_flag=True, help="Sync all registered sources")
@click.option("--force", is_flag=True, help="Force re-download even if unchanged")
def sync(source_name: str | None, sync_all: bool, force: bool):
    """Download and load data sources into DuckDB."""
    if not source_name and not sync_all:
        raise click.UsageError("Specify --source NAME or --all")

    sources_to_sync = list(SOURCES.values()) if sync_all else [SOURCES[source_name]]

    con = get_connection()
    init_schema(con)

    for source in sources_to_sync:
        if source.name == "ncsbe_results":
            _sync_all_results(con, force=force)
        else:
            _sync_one(con, source, force=force)

    con.close()


def _sync_all_results(con, *, force: bool = False):
    """Sync all historical election results (50 elections, 2004–2024)."""
    import time as _time
    from nc_voter.pipeline.results_bulk import download_and_load_all

    started_at = datetime.now(timezone.utc)
    t0 = _time.monotonic()
    console.print("\n[bold]Syncing all historical election results (2004–2024)[/bold]")

    try:
        total_rows = download_and_load_all(con, force=force)
        duration = _time.monotonic() - t0
        console.print(f"\n  [green]Total: {total_rows:,} rows across all elections in {duration:.1f}s[/green]")

        upsert_sync_state(
            con, "ncsbe_results",
            row_count=total_rows,
            status="ok",
            duration_sec=duration,
        )
        append_sync_log(
            con, "ncsbe_results", started_at,
            status="ok", row_count=total_rows,
        )
    except Exception as e:
        duration = _time.monotonic() - t0
        console.print(f"  [red]Failed: {e}[/red]")
        upsert_sync_state(
            con, "ncsbe_results",
            status="failed",
            error_message=str(e),
            duration_sec=duration,
        )
        append_sync_log(
            con, "ncsbe_results", started_at,
            status="failed", error_message=str(e),
        )


def _sync_one(con, source, *, force: bool = False):
    """Run the full sync pipeline for one source."""
    started_at = datetime.now(timezone.utc)
    t0 = time.monotonic()
    console.print(f"\n[bold]Syncing {source.name}[/bold]: {source.description}")

    try:
        # Step 1: Check remote metadata
        console.print("  Checking remote metadata...")
        meta = head_metadata(source.url)

        # Step 2: Compare with local state
        state = get_sync_state(con, source.name)
        if not should_sync(state, meta["last_modified"], meta["etag"], meta["content_length"], force=force):
            console.print("  [green]Up to date — skipping download[/green]")
            return

        # Step 3: Download and extract
        console.print(f"  Downloading from {source.url}")
        download_and_extract(source.url, source.name)

        # Step 4: Find data file
        data_file = find_data_file(source)
        console.print(f"  Loading {data_file.name} into {source.table_name}...")

        # Step 5: Load into DuckDB
        row_count = load_into_duckdb(con, source, data_file)
        console.print(f"  Loaded {row_count:,} rows")

        # Step 6: Create indexes
        console.print("  Creating indexes...")
        create_indexes(con, source)

        duration = time.monotonic() - t0

        # Step 7: Record state
        upsert_sync_state(
            con, source.name,
            last_modified=meta["last_modified"],
            etag=meta["etag"],
            file_size=meta["content_length"],
            row_count=row_count,
            status="ok",
            duration_sec=duration,
        )
        append_sync_log(
            con, source.name, started_at,
            status="ok", row_count=row_count,
        )
        console.print(f"  [green]Done in {duration:.1f}s[/green]")

    except Exception as e:
        duration = time.monotonic() - t0
        error_msg = str(e)
        console.print(f"  [red]Failed: {error_msg}[/red]")
        upsert_sync_state(
            con, source.name,
            status="failed",
            error_message=error_msg,
            duration_sec=duration,
        )
        append_sync_log(
            con, source.name, started_at,
            status="failed", error_message=error_msg,
        )


@cli.command("export-geometry")
def export_geometry():
    """Export VTD polygons to GeoJSON for the map frontend."""
    from nc_voter.api.geometry import export_vtd_geojson

    console.print("Exporting VTD geometry to GeoJSON...")
    path = export_vtd_geojson()
    size_mb = path.stat().st_size / (1024 * 1024)
    console.print(f"[green]Written {path} ({size_mb:.1f} MB, 2,666 VTDs)[/green]")


@cli.command("build-crosswalk")
def build_crosswalk():
    """Build precinct-to-VTD crosswalk table for map layers."""
    from nc_voter.pipeline.crosswalk import build_crosswalks

    con = get_connection()
    console.print("Building precinct-to-VTD crosswalk...")
    build_crosswalks(con)
    con.close()
    console.print("[green]Done[/green]")


@cli.command()
@click.option("--host", default="127.0.0.1", help="Bind host")
@click.option("--port", default=8000, type=int, help="Bind port")
@click.option("--reload", "use_reload", is_flag=True, help="Auto-reload on code changes")
def serve(host: str, port: int, use_reload: bool):
    """Start the FastAPI map server."""
    import uvicorn

    console.print(f"Starting NC Voter Map API on {host}:{port}")
    uvicorn.run(
        "nc_voter.api.app:app",
        host=host,
        port=port,
        reload=use_reload,
    )


@cli.command()
def status():
    """Show sync state for all sources."""
    con = get_connection()
    init_schema(con)

    rows = con.execute(
        "SELECT source_name, status, last_sync_at, row_count, duration_sec, error_message "
        "FROM _sync_state ORDER BY source_name"
    ).fetchall()
    con.close()

    if not rows:
        console.print("No sources have been synced yet.")
        return

    table = Table(title="Sync Status")
    table.add_column("Source", style="bold")
    table.add_column("Status")
    table.add_column("Last Sync")
    table.add_column("Rows", justify="right")
    table.add_column("Duration", justify="right")
    table.add_column("Error")

    for name, st, sync_at, count, dur, err in rows:
        status_style = "green" if st == "ok" else "red"
        table.add_row(
            name,
            f"[{status_style}]{st}[/{status_style}]",
            str(sync_at)[:19] if sync_at else "",
            f"{count:,}" if count else "",
            f"{dur:.1f}s" if dur else "",
            (err or "")[:60],
        )
    console.print(table)


@cli.command()
def sources():
    """List all registered data sources."""
    table = Table(title="Registered Sources")
    table.add_column("Name", style="bold")
    table.add_column("Table")
    table.add_column("Description")
    table.add_column("URL")

    for s in SOURCES.values():
        table.add_row(s.name, s.table_name, s.description, s.url)
    console.print(table)


@cli.group()
def db():
    """Database commands."""


@db.command()
def info():
    """Show table row counts and database size."""
    con = get_connection()
    init_schema(con)

    tables = con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_name NOT LIKE '\\_%' ESCAPE '\\' "
        "ORDER BY table_name"
    ).fetchall()

    table = Table(title="Database Info")
    table.add_column("Table", style="bold")
    table.add_column("Rows", justify="right")

    for (tbl,) in tables:
        count = con.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
        table.add_row(tbl, f"{count:,}")

    con.close()

    # DB file size
    if DB_PATH.exists():
        size_mb = DB_PATH.stat().st_size / (1024 * 1024)
        console.print(table)
        console.print(f"\nDatabase: {DB_PATH} ({size_mb:.1f} MB)")
    else:
        console.print("Database file not found.")


@db.command()
@click.argument("sql")
def query(sql: str):
    """Run an ad-hoc SQL query."""
    con = get_connection()
    init_schema(con)

    try:
        result = con.execute(sql)
        if result.description:
            cols = [desc[0] for desc in result.description]
            rows = result.fetchall()
            table = Table()
            for col in cols:
                table.add_column(col)
            for row in rows:
                table.add_row(*(str(v) for v in row))
            console.print(table)
        else:
            console.print("Query executed.")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
    finally:
        con.close()
