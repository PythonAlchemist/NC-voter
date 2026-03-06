"""Load extracted data files into DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb

from nc_voter.config import RAW_DIR
from nc_voter.sources.base import SourceConfig


def find_data_file(source: SourceConfig, raw_dir: Path | None = None) -> Path:
    """Find the extracted data file matching the source's glob pattern."""
    search_dir = raw_dir or RAW_DIR
    matches = sorted(search_dir.glob(source.file_glob))
    if not matches:
        raise FileNotFoundError(
            f"No files matching '{source.file_glob}' in {search_dir}"
        )
    # Return the largest match (most likely the full statewide file)
    return max(matches, key=lambda p: p.stat().st_size)


def load_into_duckdb(
    con: duckdb.DuckDBPyConnection,
    source: SourceConfig,
    data_file: Path,
) -> int:
    """Load a data file into DuckDB using read_csv, returning row count."""
    # Build read_csv options
    opts = {
        "delim": source.delimiter,
        "header": source.has_header,
        "auto_detect": True,
        "ignore_errors": True,
        "null_padding": True,
    }
    opts.update(source.csv_options)

    # Format options for SQL
    opt_parts = []
    for k, v in opts.items():
        if isinstance(v, bool):
            opt_parts.append(f"{k} = {str(v).lower()}")
        elif isinstance(v, str):
            opt_parts.append(f"{k} = '{v}'")
        else:
            opt_parts.append(f"{k} = {v}")

    opts_sql = ", ".join(opt_parts)
    file_path = str(data_file).replace("'", "''")

    con.execute(
        f"CREATE OR REPLACE TABLE {source.table_name} AS "
        f"SELECT * FROM read_csv('{file_path}', {opts_sql})"
    )

    row_count = con.execute(f"SELECT count(*) FROM {source.table_name}").fetchone()[0]
    return row_count


def create_indexes(con: duckdb.DuckDBPyConnection, source: SourceConfig) -> None:
    """Create indexes defined in the source config."""
    for idx_sql in source.indexes:
        con.execute(idx_sql)
