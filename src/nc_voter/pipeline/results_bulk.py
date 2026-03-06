"""Bulk download and load all historical NCSBE election results (2004–2024).

Multiple CSV formats across eras, all normalized into a single table.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import duckdb
import httpx
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from nc_voter.config import RAW_DIR

console = Console()

# All known election dates with available results on dl.ncsbe.gov
ELECTION_DATES = [
    "2024_11_05", "2024_03_05",
    "2023_11_07", "2023_10_10", "2023_09_12",
    "2022_11_08", "2022_07_26", "2022_05_17",
    "2021_11_02", "2021_10_05",
    "2020_11_03", "2020_06_23", "2020_03_03",
    "2019_11_05", "2019_10_08", "2019_09_10",
    "2018_11_06", "2018_05_08",
    "2017_11_07", "2017_10_10", "2017_09_12",
    "2016_11_08", "2016_06_07", "2016_03_15",
    "2015_11_03", "2015_10_06", "2015_09_15",
    "2014_11_04", "2014_07_15", "2014_05_06",
    "2013_11_05", "2013_10_08", "2013_09_10",
    "2012_11_06", "2012_07_17", "2012_05_08",
    "2011_11_08", "2011_10_11", "2011_09_13",
    "2010_11_02", "2010_06_22", "2010_05_04",
    "2009_11_03", "2009_10_06", "2009_09_15",
    "2008_11_04", "2008_05_06",
    "2006_11_07", "2006_05_02",
    "2004_11_02", "2004_07_20",
]


def _url_for(date_str: str) -> str:
    compact = date_str.replace("_", "")
    return f"https://dl.ncsbe.gov/ENRS/{date_str}/results_pct_{compact}.zip"


def _download(url: str, dest: Path, label: str) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    with httpx.Client(follow_redirects=True) as client:
        with client.stream("GET", url, timeout=httpx.Timeout(30, read=300)) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length", 0)) or None
            with Progress(
                TextColumn("[bold blue]{task.description}"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
            ) as progress:
                task = progress.add_task(label, total=total)
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=256 * 1024):
                        f.write(chunk)
                        progress.update(task, advance=len(chunk))
    tmp.rename(dest)
    return dest


def _extract(zip_path: Path) -> list[Path]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(zip_path.parent)
        return [zip_path.parent / n for n in zf.namelist() if n.endswith(".txt")]


def _read_header(data_file: Path) -> str:
    """Read the first line of a file to detect column names."""
    with open(data_file, "r", encoding="utf-8", errors="replace") as f:
        return f.readline().strip()


def _date_str_to_election_date(date_str: str) -> str:
    """Convert '2024_11_05' to '11/05/2024' to match NCSBE format."""
    y, m, d = date_str.split("_")
    return f"{m}/{d}/{y}"


def _load_sql(data_file: Path, date_str: str) -> str | None:
    """Generate a SELECT that normalizes the file to unified columns.

    Returns None if the file is a stub/unavailable.
    """
    fp = str(data_file).replace("'", "''")
    header = _read_header(data_file)
    election_date_literal = _date_str_to_election_date(date_str)

    # Detect stub files ("Data Unavailable")
    if "unavailable" in header.lower() or len(header) < 50:
        return None

    # --- Era 1: Tab-delimited, post-2018 style with "Early Voting" column ---
    # Only 2024_11_05 uses "Early Voting"; all others in this tab format use "One Stop"
    if "Early Voting" in header and "Contest Group ID" in header:
        return f"""
            SELECT
                "County" AS county,
                "Election Date" AS election_date,
                "Precinct" AS precinct,
                "Contest Type" AS contest_type,
                "Contest Name" AS contest_name,
                "Choice" AS choice,
                "Choice Party" AS choice_party,
                TRY_CAST("Vote For" AS INTEGER) AS vote_for,
                TRY_CAST("Election Day" AS INTEGER) AS election_day,
                TRY_CAST("Early Voting" AS INTEGER) AS early_voting,
                TRY_CAST("Absentee by Mail" AS INTEGER) AS absentee_by_mail,
                TRY_CAST("Provisional" AS INTEGER) AS provisional,
                TRY_CAST("Total Votes" AS INTEGER) AS total_votes,
                "Real Precinct" AS real_precinct
            FROM read_csv('{fp}', delim='\t', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 2: Tab-delimited with "One Stop" and "Real Precinct" (2018-11 through 2024-03) ---
    if "One Stop" in header and "Contest Group ID" in header and "Real Precinct" in header:
        return f"""
            SELECT
                "County" AS county,
                "Election Date" AS election_date,
                "Precinct" AS precinct,
                "Contest Type" AS contest_type,
                "Contest Name" AS contest_name,
                "Choice" AS choice,
                "Choice Party" AS choice_party,
                TRY_CAST("Vote For" AS INTEGER) AS vote_for,
                TRY_CAST("Election Day" AS INTEGER) AS election_day,
                TRY_CAST("One Stop" AS INTEGER) AS early_voting,
                TRY_CAST("Absentee by Mail" AS INTEGER) AS absentee_by_mail,
                TRY_CAST("Provisional" AS INTEGER) AS provisional,
                TRY_CAST("Total Votes" AS INTEGER) AS total_votes,
                "Real Precinct" AS real_precinct
            FROM read_csv('{fp}', delim='\t', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 3: Tab-delimited with "One Stop" but no "Real Precinct" (2014–2018-05) ---
    if "One Stop" in header and "Contest Group ID" in header:
        return f"""
            SELECT
                "County" AS county,
                "Election Date" AS election_date,
                "Precinct" AS precinct,
                "Contest Type" AS contest_type,
                "Contest Name" AS contest_name,
                "Choice" AS choice,
                "Choice Party" AS choice_party,
                TRY_CAST("Vote For" AS INTEGER) AS vote_for,
                TRY_CAST("Election Day" AS INTEGER) AS election_day,
                TRY_CAST("One Stop" AS INTEGER) AS early_voting,
                TRY_CAST("Absentee by Mail" AS INTEGER) AS absentee_by_mail,
                TRY_CAST("Provisional" AS INTEGER) AS provisional,
                TRY_CAST("Total Votes" AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', delim='\t', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 4: CSV quoted, 2008 ("Absentee / One Stop" combined column) ---
    # Must check BEFORE "One Stop" since "One Stop" is a substring of "Absentee / One Stop"
    if "Absentee / One Stop" in header:
        return f"""
            SELECT
                county,
                '{election_date_literal}' AS election_date,
                precinct,
                contest_type,
                contest AS contest_name,
                choice,
                party AS choice_party,
                NULL AS vote_for,
                TRY_CAST("Election Day" AS INTEGER) AS election_day,
                TRY_CAST("Absentee / One Stop" AS INTEGER) AS early_voting,
                NULL AS absentee_by_mail,
                TRY_CAST("Provisional" AS INTEGER) AS provisional,
                TRY_CAST("total votes" AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 5: CSV quoted, 2010-2013 (separate One Stop + Absentee by Mail columns) ---
    # Header: county, precinct, contest_type, runoff_status, recount_status,
    #         contest, choice, winner_status, party,
    #         Election Day, One Stop, Absentee by Mail, Provisional, total votes, district
    if "One Stop" in header and "contest_type" in header:
        return f"""
            SELECT
                county,
                '{election_date_literal}' AS election_date,
                precinct,
                contest_type,
                contest AS contest_name,
                choice,
                party AS choice_party,
                NULL AS vote_for,
                TRY_CAST("Election Day" AS INTEGER) AS election_day,
                TRY_CAST("One Stop" AS INTEGER) AS early_voting,
                TRY_CAST("Absentee by Mail" AS INTEGER) AS absentee_by_mail,
                TRY_CAST("Provisional" AS INTEGER) AS provisional,
                TRY_CAST("total votes" AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 6: Tab-delimited pre-2008 (2005-2007) ---
    # Header: county, election_dt, precinct_abbrv, precinct, contest_name,
    #         name_on_ballot, party_cd, ballot_count, FTP_Date
    if "election_dt" in header and "\t" in header:
        return f"""
            SELECT
                county,
                election_dt AS election_date,
                precinct_abbrv AS precinct,
                NULL AS contest_type,
                contest_name,
                name_on_ballot AS choice,
                party_cd AS choice_party,
                NULL AS vote_for,
                NULL AS election_day,
                NULL AS early_voting,
                NULL AS absentee_by_mail,
                NULL AS provisional,
                TRY_CAST(ballot_count AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', delim='\t', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 7: CSV comma-delimited pre-2008 (2004) ---
    # Header: county, election_dt, precinct_abbrv, precinct, contest_name,
    #         name_on_ballot, party_cd, ballot_count, FTP_date
    if "election_dt" in header:
        return f"""
            SELECT
                county,
                election_dt AS election_date,
                precinct_abbrv AS precinct,
                NULL AS contest_type,
                contest_name,
                name_on_ballot AS choice,
                party_cd AS choice_party,
                NULL AS vote_for,
                NULL AS election_day,
                NULL AS early_voting,
                NULL AS absentee_by_mail,
                NULL AS provisional,
                TRY_CAST(ballot_count AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', header=true, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # --- Era 8: Headerless tab-delimited (2008-05 primary) ---
    # No header row. Columns by position:
    # county, election_dt, precinct, contest_name, choice, party,
    # election_day, early_voting, provisional, total_votes
    if "\t" in header and not any(kw in header.lower() for kw in ["county", "election", "precinct_abbrv"]):
        return f"""
            SELECT
                column0 AS county,
                column1 AS election_date,
                column2 AS precinct,
                NULL AS contest_type,
                column3 AS contest_name,
                column4 AS choice,
                column5 AS choice_party,
                NULL AS vote_for,
                TRY_CAST(column6 AS INTEGER) AS election_day,
                TRY_CAST(column7 AS INTEGER) AS early_voting,
                NULL AS absentee_by_mail,
                TRY_CAST(column8 AS INTEGER) AS provisional,
                TRY_CAST(column9 AS INTEGER) AS total_votes,
                NULL AS real_precinct
            FROM read_csv('{fp}', delim='\t', header=false, all_varchar=true,
                          ignore_errors=true, null_padding=true)
        """

    # Unknown format
    return None


def download_and_load_all(
    con: duckdb.DuckDBPyConnection,
    force: bool = False,
    dates: list[str] | None = None,
) -> int:
    """Download all election result files and load into a single table."""
    results_dir = RAW_DIR / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    target_dates = dates or ELECTION_DATES
    total_rows = 0
    first = True

    for date_str in target_dates:
        compact = date_str.replace("_", "")
        url = _url_for(date_str)
        zip_path = results_dir / f"results_pct_{compact}.zip"

        # Download if needed
        if not zip_path.exists() or force:
            console.print(f"  [bold]{date_str}[/bold]: downloading...")
            try:
                _download(url, zip_path, date_str)
            except httpx.HTTPStatusError as e:
                console.print(f"  [red]{date_str}: {e}[/red]")
                continue
        else:
            console.print(f"  [bold]{date_str}[/bold]: already downloaded")

        # Extract
        txt_files = _extract(zip_path)
        if not txt_files:
            console.print(f"  [yellow]{date_str}: no .txt files in ZIP[/yellow]")
            continue

        data_file = max(txt_files, key=lambda p: p.stat().st_size)

        # Build SQL based on actual file header
        select_sql = _load_sql(data_file, date_str)
        if select_sql is None:
            console.print(f"  [yellow]{date_str}: data unavailable or unknown format[/yellow]")
            continue

        try:
            if first:
                con.execute(
                    f"CREATE OR REPLACE TABLE election_results AS {select_sql}"
                )
                first = False
            else:
                con.execute(f"INSERT INTO election_results {select_sql}")

            count = con.execute(
                f"SELECT count(*) FROM ({select_sql})"
            ).fetchone()[0]
            total_rows += count
            console.print(f"  [green]{date_str}: {count:,} rows[/green]")

        except Exception as e:
            console.print(f"  [red]{date_str}: load failed — {e}[/red]")
            continue

    # Create indexes
    if total_rows > 0:
        console.print("  Creating indexes...")
        con.execute(
            "CREATE INDEX IF NOT EXISTS idx_er_county ON election_results(county)"
        )
        con.execute(
            "CREATE INDEX IF NOT EXISTS idx_er_election_date ON election_results(election_date)"
        )
        con.execute(
            "CREATE INDEX IF NOT EXISTS idx_er_contest ON election_results(contest_name)"
        )

    return total_rows
