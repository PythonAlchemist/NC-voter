"""Build precinct-to-VTD crosswalk table in DuckDB.

Maps (county_fips, precinct) → VTDST20 (can be 1:many for split precincts).

Used by both election_results (via precinct) and voter_registration (via precinct_abbrv)
since both use the same precinct coding system.

Matching strategies applied in priority order:
  1. Direct LPAD match (existing logic)
  2. Space-to-dash conversion (e.g. "01 BUR" → "01-BUR")
  3. Zero-stripped comparison
  4. Suffix/prefix matching
  5. Abbreviation matching via VTD NAME20
  6. 1:many — code is a prefix of multiple VTDs (e.g. "A" → "A1","A2")
  7. 1:many — VTD name suffix matches code (e.g. Cumberland "G2" → all "-G2" VTDs)
"""

from __future__ import annotations

import re

import duckdb


def build_crosswalks(con: duckdb.DuckDBPyConnection) -> None:
    """Build precinct_crosswalk table mapping precinct codes to VTD VTDST20 codes."""

    vtds = con.execute("""
        SELECT COUNTYFP20, VTDST20, NAME20 FROM vtd ORDER BY COUNTYFP20, VTDST20
    """).fetchall()
    vtd_by_county: dict[str, list[tuple[str, str]]] = {}
    for fips, vtdst, name in vtds:
        vtd_by_county.setdefault(fips, []).append((vtdst, name))

    # Collect all unique precinct codes from both election_results and voter_registration
    precinct_codes = con.execute("""
        SELECT DISTINCT cg.COUNTYFP, er.precinct
        FROM election_results er
        JOIN county_geo cg ON UPPER(cg.NAME) = er.county
        WHERE er.real_precinct = 'Y' OR er.real_precinct IS NULL
        UNION
        SELECT DISTINCT cg.COUNTYFP, vr.precinct_abbrv
        FROM voter_registration vr
        JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
        WHERE vr.precinct_abbrv IS NOT NULL
    """).fetchall()

    mappings = []
    for county_fips, precinct in precinct_codes:
        matched = _match_to_vtds(
            precinct, county_fips, vtd_by_county.get(county_fips, [])
        )
        for vtdst in matched:
            mappings.append((county_fips, precinct, vtdst))

    con.execute("DROP TABLE IF EXISTS precinct_crosswalk")
    con.execute("""
        CREATE TABLE precinct_crosswalk (
            county_fips VARCHAR,
            precinct VARCHAR,
            vtdst20 VARCHAR
        )
    """)
    if mappings:
        con.executemany(
            "INSERT INTO precinct_crosswalk VALUES (?, ?, ?)",
            mappings,
        )

    codes_matched = len({(m[0], m[1]) for m in mappings})
    total_codes = len(precinct_codes)
    print(f"Precinct crosswalk (algorithmic): {codes_matched}/{total_codes} codes"
          f" → {len(mappings)} rows")

    # Bridge phase: for unmatched precinct_abbrv codes, use vtd_abbrv as a bridge.
    # voter_registration has both precinct_abbrv (new) and vtd_abbrv (old).
    # If vtd_abbrv is already in the crosswalk, map precinct_abbrv → same VTDs.
    bridge_rows = con.execute("""
        WITH unmatched AS (
            SELECT DISTINCT cg.COUNTYFP AS county_fips, vr.precinct_abbrv
            FROM voter_registration vr
            JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
            WHERE vr.status_cd = 'A'
              AND vr.precinct_abbrv IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM precinct_crosswalk pc
                WHERE pc.county_fips = cg.COUNTYFP AND pc.precinct = vr.precinct_abbrv
              )
        )
        SELECT DISTINCT u.county_fips, u.precinct_abbrv, pc.vtdst20
        FROM unmatched u
        JOIN voter_registration vr
            ON vr.precinct_abbrv = u.precinct_abbrv AND vr.status_cd = 'A'
        JOIN county_geo cg
            ON UPPER(cg.NAME) = vr.county_desc AND cg.COUNTYFP = u.county_fips
        JOIN precinct_crosswalk pc
            ON pc.county_fips = u.county_fips AND pc.precinct = vr.vtd_abbrv
        WHERE vr.vtd_abbrv IS NOT NULL
    """).fetchall()

    if bridge_rows:
        con.executemany(
            "INSERT INTO precinct_crosswalk VALUES (?, ?, ?)",
            bridge_rows,
        )
    bridged_codes = len({(r[0], r[1]) for r in bridge_rows})
    print(f"Precinct crosswalk (vtd_abbrv bridge): {bridged_codes} additional codes"
          f" → {len(bridge_rows)} rows")

    # Spatial overlay phase: use SBE precinct shapefiles to map remaining gaps.
    # SBE precincts have current precinct polygons; intersect with Census VTD polygons.
    _spatial_overlay(con)

    # Also drop legacy tables if they exist
    con.execute("DROP TABLE IF EXISTS election_crosswalk")
    con.execute("DROP TABLE IF EXISTS registration_crosswalk")


def _match_to_vtds(
    code: str, county_fips: str, vtd_list: list[tuple[str, str]]
) -> list[str]:
    """Try multiple strategies to match a precinct code to VTDST20(s).

    Returns a list (possibly multiple for 1:many mappings like split precincts).
    """
    if not vtd_list:
        return []

    vtdst_set = {v[0] for v in vtd_list}
    vtdst_to_name = {v[0]: v[1] for v in vtd_list}

    # --- 1:1 strategies ---

    # Strategy 1: Direct LPAD match
    if "-" in code:
        parts = code.split("-", 1)
        converted = parts[0].zfill(3) + "-" + parts[1]
    else:
        converted = code.zfill(6)
    if converted in vtdst_set:
        return [converted]

    # Strategy 2: Space-to-dash then LPAD (Yancey: "01 BUR" → "01-BUR")
    # Also handles "RR 3" → "00RR-3", "MAR 1" → "0MAR-1", "KM N" → "00KM-N"
    if " " in code:
        dashed = code.strip().replace(" ", "-", 1)
        if "-" in dashed:
            parts = dashed.split("-", 1)
            converted2 = parts[0].zfill(3) + "-" + parts[1]
        else:
            converted2 = dashed.zfill(6)
        if converted2 in vtdst_set:
            return [converted2]
        # Try zero-padding the whole dashed string
        for pad_len in (6, 5, 4):
            padded = dashed.zfill(pad_len)
            if padded in vtdst_set:
                return [padded]
        # Try stripping leading zeros and matching
        matches = [v for v in vtdst_set if v.lstrip("0") == dashed]
        if len(matches) == 1:
            return matches

    # Strategy 2b: Strip trailing spaces and try LPAD again
    stripped = code.strip()
    if stripped != code:
        if "-" in stripped:
            parts = stripped.split("-", 1)
            converted_s = parts[0].zfill(3) + "-" + parts[1]
        else:
            converted_s = stripped.zfill(6)
        if converted_s in vtdst_set:
            return [converted_s]

    # Strategy 2c: Replace "#" with "" (Greene: "SH#1" → VTD "000SH1")
    if "#" in code:
        no_hash = code.replace("#", "")
        padded_nh = no_hash.zfill(6)
        if padded_nh in vtdst_set:
            return [padded_nh]
        matches = [v for v in vtdst_set if v.lstrip("0") == no_hash]
        if len(matches) == 1:
            return matches

    # Strategy 2d: "S 5" → "000S-5", "S C" → "000S-C" (Cleveland Shelby pattern)
    if " " in code.strip():
        parts = code.strip().split()
        if len(parts) == 2:
            rejoined = parts[0] + "-" + parts[1]
            for pad_len in (6, 5, 4, 3):
                padded_r = rejoined.zfill(pad_len)
                if padded_r in vtdst_set:
                    return [padded_r]
            matches = [v for v in vtdst_set if v.lstrip("0") == rejoined]
            if len(matches) == 1:
                return matches

    # Strategy 2e: Strip trailing letter suffix and retry
    # Gaston: precinct_abbrv "30A" → strip "A" → "30" → match via crosswalk/VTD
    code_stripped = code.strip()
    if re.match(r"^\d+[A-Z]$", code_stripped):
        base = code_stripped[:-1]
        if "-" in base:
            parts = base.split("-", 1)
            conv = parts[0].zfill(3) + "-" + parts[1]
        else:
            conv = base.zfill(6)
        if conv in vtdst_set:
            return [conv]
        # Also try matching base as a suffix
        matches = [v for v in vtdst_set if v.lstrip("0") == base]
        if len(matches) == 1:
            return matches
        # Try as prefix for 1:many
        candidates = [v for v in vtdst_set if v.lstrip("0").startswith(base)]
        # Filter: "4" shouldn't match "40"-derived VTDs
        if candidates:
            exact = [v for v in candidates if v.lstrip("0") == base
                     or v.lstrip("0").startswith(base + "-")
                     or (v.lstrip("0").startswith(base) and not v.lstrip("0")[len(base):len(base)+1].isdigit())]
            if exact:
                return sorted(exact)

    # Strategy 3: Try zero-padding to various lengths
    for pad_len in (6, 5, 4):
        padded = code.zfill(pad_len)
        if padded in vtdst_set:
            return [padded]

    # Strategy 4: Exact match
    if code in vtdst_set:
        return [code]

    # Strategy 5: Strip leading zeros and compare
    stripped_code = code.lstrip("0")
    if stripped_code:
        matches = [v for v in vtdst_set if v.lstrip("0") == stripped_code]
        if len(matches) == 1:
            return matches

    # Strategy 6: Code is a zero-padded suffix of VTD
    matches = [v for v in vtdst_set
               if v.endswith(code) and v[:len(v) - len(code)].replace("0", "") == ""]
    if len(matches) == 1:
        return matches

    # Strategy 7: Numeric code → VTD with prefix + padded number
    if code.isdigit():
        padded2 = code.zfill(2)
        candidates = [v for v in vtdst_set if v.endswith(padded2)]
        if len(candidates) == 1:
            return candidates
        padded3 = code.zfill(3)
        candidates = [v for v in vtdst_set if v.endswith(padded3)]
        if len(candidates) == 1:
            return candidates

    # Strategy 8: Abbreviation matching via VTD NAME20
    result = _match_by_name(code, vtdst_to_name)
    if result:
        return [result]

    # --- 1:many strategies ---

    # Strategy 9: Code is a prefix of VTD codes (Lee: "A" → "0000A1","0000A2")
    if len(code) <= 4:
        candidates = [v for v in vtdst_set if v.lstrip("0").startswith(code)]
        if len(candidates) >= 2:
            return sorted(candidates)

    # Strategy 10: VTD name ends with "-{code}" or VTDST has code as prefix component
    code_upper = code.upper()
    name_suffix_matches = [
        v for v, name in vtdst_to_name.items()
        if name.upper().endswith("-" + code_upper)
    ]
    vtdst_prefix_matches = []
    for v in vtdst_set:
        stripped = v.lstrip("0") or v
        if not stripped.startswith(code):
            continue
        if len(stripped) <= len(code):
            continue
        after = stripped[len(code):]
        # "G1" should match "G1A" but not "G10"
        if after[0].isdigit():
            continue
        vtdst_prefix_matches.append(v)

    combined = sorted(set(name_suffix_matches) | set(vtdst_prefix_matches))
    if combined:
        return combined

    # Strategy 11: Short code embedded in VTD code (single match only)
    if 1 < len(code) <= 3:
        candidates = [v for v in vtdst_set if code in v.lstrip("0")]
        if len(candidates) == 1:
            return candidates

    return []


def _match_by_name(code: str, vtdst_to_name: dict[str, str]) -> str | None:
    """Match a precinct code to a VTD via NAME20 abbreviation patterns."""
    code_upper = code.upper()

    for vtdst, name in vtdst_to_name.items():
        name_upper = name.upper()
        words = name_upper.split()
        if not words:
            continue

        # First N letters of first word (unambiguous)
        if len(code_upper) <= len(words[0]) and words[0].startswith(code_upper):
            other_matches = sum(
                1 for n in vtdst_to_name.values()
                if n.upper().split()[0].startswith(code_upper)
            )
            if other_matches == 1:
                return vtdst

        # First letter of each word
        initials = "".join(w[0] for w in words if w)
        if code_upper == initials and len(code_upper) > 1:
            return vtdst

        # First N chars of first word + first char of remaining words
        if len(words) >= 2 and len(code_upper) >= 2:
            for n in range(2, min(5, len(words[0]) + 1)):
                abbrev = words[0][:n] + "".join(w[0] for w in words[1:])
                if code_upper == abbrev:
                    return vtdst

            # First word abbreviated + last word verbatim
            for n in range(1, min(4, len(words[0]) + 1)):
                abbrev = words[0][:n] + words[-1]
                if code_upper == abbrev:
                    return vtdst

    return None


SBE_PRECINCTS_URL = (
    "https://s3.amazonaws.com/dl.ncsbe.gov/PrecinctMaps/SBE_PRECINCTS_20240723.zip"
)
SBE_PRECINCTS_EPSG = "EPSG:2264"  # NC State Plane NAD83 (feet)


def _spatial_overlay(con: duckdb.DuckDBPyConnection) -> None:
    """Use SBE precinct shapefiles to spatially match precincts to VTDs.

    Downloads the NC SBOE precinct shapefile, transforms to WGS84, and
    intersects with Census VTD polygons. Adds new crosswalk entries for
    precinct→VTD pairs with >5% area overlap.
    """
    import tempfile
    import urllib.request
    import zipfile
    from pathlib import Path

    con.execute("LOAD spatial;")

    # Download and extract shapefile
    tmp_dir = Path(tempfile.mkdtemp())
    zip_path = tmp_dir / "sbe_precincts.zip"
    try:
        urllib.request.urlretrieve(SBE_PRECINCTS_URL, zip_path)
    except Exception as e:
        print(f"Precinct crosswalk (spatial): skipped — download failed: {e}")
        return

    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(tmp_dir / "shp")

    # Find the .shp file
    shp_files = list((tmp_dir / "shp").glob("*.shp"))
    if not shp_files:
        print("Precinct crosswalk (spatial): skipped — no .shp found")
        return

    shp_path = shp_files[0]

    # Load, transform to WGS84, and intersect with VTDs
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE sbe_precincts AS
        SELECT
            prec_id, enr_desc, county_nam,
            ST_FlipCoordinates(
                ST_Transform(geom, '{SBE_PRECINCTS_EPSG}', 'EPSG:4326')
            ) AS geom
        FROM ST_Read('{shp_path}')
    """)

    result = con.execute("""
        SELECT
            cg.COUNTYFP AS county_fips,
            sp.prec_id,
            sp.enr_desc,
            v.VTDST20
        FROM sbe_precincts sp
        JOIN county_geo cg ON UPPER(cg.NAME) = UPPER(sp.county_nam)
        JOIN vtd v ON v.COUNTYFP20 = cg.COUNTYFP AND ST_Intersects(sp.geom, v.geom)
        WHERE ST_Area(ST_Intersection(sp.geom, v.geom))
            / NULLIF(ST_Area(sp.geom), 0) > 0.05
    """).fetchall()

    existing = set(
        con.execute("SELECT county_fips, precinct, vtdst20 FROM precinct_crosswalk").fetchall()
    )
    new_mappings: set[tuple[str, str, str]] = set()
    for county_fips, prec_id, enr_desc, vtdst20 in result:
        if (county_fips, prec_id, vtdst20) not in existing:
            new_mappings.add((county_fips, prec_id, vtdst20))
        if enr_desc and enr_desc != prec_id and (county_fips, enr_desc, vtdst20) not in existing:
            new_mappings.add((county_fips, enr_desc, vtdst20))

    if new_mappings:
        con.executemany(
            "INSERT INTO precinct_crosswalk VALUES (?, ?, ?)", list(new_mappings)
        )

    con.execute("DROP TABLE IF EXISTS sbe_precincts")
    print(f"Precinct crosswalk (spatial overlay): {len(new_mappings)} additional rows")

    # Cleanup
    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)
