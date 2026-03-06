"""Pull ACS 5-year data from Census API and load into DuckDB."""

from __future__ import annotations

import duckdb
import httpx
from rich.console import Console

console = Console()

ACS_BASE = "https://api.census.gov/data/2023/acs/acs5"

# Variables grouped to stay under the 50-var API limit
VARIABLES = [
    # Race/ethnicity (B03002)
    "B03002_001E",  # Total population
    "B03002_003E",  # NH White
    "B03002_004E",  # NH Black
    "B03002_005E",  # NH American Indian
    "B03002_006E",  # NH Asian
    "B03002_007E",  # NH Pacific Islander
    "B03002_008E",  # NH Other
    "B03002_009E",  # NH Two+
    "B03002_012E",  # Hispanic/Latino
    # Median household income (B19013)
    "B19013_001E",
    # Educational attainment 25+ (B15003)
    "B15003_001E",  # Total 25+
    "B15003_022E",  # Bachelor's
    "B15003_023E",  # Master's
    "B15003_024E",  # Professional
    "B15003_025E",  # Doctorate
    # Poverty (B17001)
    "B17001_001E",  # Total for poverty determination
    "B17001_002E",  # Below poverty
    # Median age (B01002)
    "B01002_001E",
    # Population 18+ (B09021)
    "B09021_001E",
    # Name
    "NAME",
]


def _fetch_acs(geo_for: str, geo_in: str, retries: int = 3) -> list[dict]:
    """Fetch ACS data from Census API and return as list of dicts."""
    import time
    var_str = ",".join(VARIABLES)
    url = f"{ACS_BASE}?get={var_str}&for={geo_for}&in={geo_in}"

    for attempt in range(retries):
        try:
            with httpx.Client(timeout=httpx.Timeout(120, connect=30)) as client:
                resp = client.get(url)
                resp.raise_for_status()
                data = resp.json()
            break
        except (httpx.ReadTimeout, httpx.ConnectTimeout):
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise

    headers = data[0]
    rows = []
    for row in data[1:]:
        rows.append(dict(zip(headers, row)))
    return rows


def _safe_int(val) -> int | None:
    """Convert to int; return None for Census N/A values."""
    if val is None:
        return None
    try:
        v = int(val)
        return None if v < -99999 else v
    except (ValueError, TypeError):
        return None


def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        v = float(val)
        return None if v < -99999 else v
    except (ValueError, TypeError):
        return None


def _enrich(rows: list[dict], geo_type: str) -> list[dict]:
    """Add GEOID and computed fields."""
    enriched = []
    for row in rows:
        d = {}
        if geo_type == "tract":
            d["GEOID"] = row["state"] + row["county"] + row["tract"]
        elif geo_type == "block group":
            d["GEOID"] = row["state"] + row["county"] + row["tract"] + row["block group"]

        d["name"] = row.get("NAME", "")
        d["state_fips"] = row.get("state", "")
        d["county_fips"] = row.get("county", "")
        d["tract_fips"] = row.get("tract", "")
        if geo_type == "block group":
            d["bg_fips"] = row.get("block group", "")

        d["total_pop"] = _safe_int(row.get("B03002_001E"))
        d["nh_white"] = _safe_int(row.get("B03002_003E"))
        d["nh_black"] = _safe_int(row.get("B03002_004E"))
        d["nh_aian"] = _safe_int(row.get("B03002_005E"))
        d["nh_asian"] = _safe_int(row.get("B03002_006E"))
        d["nh_nhpi"] = _safe_int(row.get("B03002_007E"))
        d["nh_other"] = _safe_int(row.get("B03002_008E"))
        d["nh_two_plus"] = _safe_int(row.get("B03002_009E"))
        d["hispanic"] = _safe_int(row.get("B03002_012E"))
        d["median_hh_income"] = _safe_int(row.get("B19013_001E"))
        d["pop_25_plus"] = _safe_int(row.get("B15003_001E"))

        bach = (
            (_safe_int(row.get("B15003_022E")) or 0)
            + (_safe_int(row.get("B15003_023E")) or 0)
            + (_safe_int(row.get("B15003_024E")) or 0)
            + (_safe_int(row.get("B15003_025E")) or 0)
        )
        d["bachelors_plus"] = bach
        edu_total = d["pop_25_plus"]
        d["bachelors_plus_pct"] = (
            round(100.0 * bach / edu_total, 1) if edu_total else None
        )

        d["poverty_universe"] = _safe_int(row.get("B17001_001E"))
        d["poverty_below"] = _safe_int(row.get("B17001_002E"))
        pov_u = d["poverty_universe"]
        pov_b = d["poverty_below"]
        d["poverty_pct"] = (
            round(100.0 * pov_b / pov_u, 1) if pov_u and pov_b is not None else None
        )

        d["median_age"] = _safe_float(row.get("B01002_001E"))
        d["pop_18_plus"] = _safe_int(row.get("B09021_001E"))

        enriched.append(d)
    return enriched


def pull_acs_tracts(con: duckdb.DuckDBPyConnection) -> int:
    """Pull ACS 5-year tract-level data for NC and load into DuckDB."""
    console.print("  Fetching ACS 5-year (2019-2023) tract data for NC...")
    raw = _fetch_acs("tract:*", "state:37")
    console.print(f"  Got {len(raw)} tracts from Census API")

    data = _enrich(raw, "tract")
    import pyarrow as pa
    tbl = pa.Table.from_pylist(data)
    con.execute("CREATE OR REPLACE TABLE acs_tract AS SELECT * FROM tbl")

    row_count = con.execute("SELECT count(*) FROM acs_tract").fetchone()[0]
    con.execute("CREATE INDEX IF NOT EXISTS idx_acs_tract_geoid ON acs_tract(GEOID)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_acs_tract_county ON acs_tract(county_fips)")
    return row_count


def pull_acs_block_groups(con: duckdb.DuckDBPyConnection) -> int:
    """Pull ACS 5-year block group data for NC, iterating by county."""
    console.print("  Fetching ACS 5-year (2019-2023) block group data for NC (100 counties)...")
    # Census API requires county in the geo hierarchy for block groups
    # NC has 100 counties, FIPS 001-199 (odd numbers)
    # Fetch county FIPS list first
    county_url = f"{ACS_BASE}?get=NAME&for=county:*&in=state:37"
    with httpx.Client(timeout=60) as client:
        resp = client.get(county_url)
        resp.raise_for_status()
        county_data = resp.json()
    county_fips_list = [row[2] for row in county_data[1:]]  # skip header

    raw = []
    for i, cfips in enumerate(county_fips_list):
        county_raw = _fetch_acs("block%20group:*", f"state:37&in=county:{cfips}")
        raw.extend(county_raw)
        if (i + 1) % 20 == 0:
            console.print(f"    ... {i + 1}/{len(county_fips_list)} counties ({len(raw)} block groups)")

    console.print(f"  Got {len(raw)} block groups from Census API")

    data = _enrich(raw, "block group")
    import pyarrow as pa
    tbl = pa.Table.from_pylist(data)
    con.execute("CREATE OR REPLACE TABLE acs_block_group AS SELECT * FROM tbl")

    row_count = con.execute("SELECT count(*) FROM acs_block_group").fetchone()[0]
    con.execute("CREATE INDEX IF NOT EXISTS idx_acs_bg_geoid ON acs_block_group(GEOID)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_acs_bg_county ON acs_block_group(county_fips)")
    return row_count
