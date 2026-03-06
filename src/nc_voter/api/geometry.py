"""VTD geometry endpoint — serves GeoJSON FeatureCollection."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse

from nc_voter.config import DATA_DIR

router = APIRouter()

GEOJSON_PATH = DATA_DIR / "vtd_geometry.geojson"


@router.get("/geometry/vtd")
def vtd_geometry():
    """Return VTD GeoJSON from the pre-exported file."""
    if GEOJSON_PATH.exists():
        return FileResponse(
            GEOJSON_PATH,
            media_type="application/geo+json",
            headers={"Cache-Control": "public, max-age=86400"},
        )
    # Fallback: generate on the fly from DuckDB
    from nc_voter.api.app import get_db

    con = get_db()
    rows = con.execute("""
        SELECT GEOID20 AS geoid,
               NAME20 AS name,
               COUNTYFP20 AS county_fips,
               ST_AsGeoJSON(geom) AS geometry
        FROM vtd
        ORDER BY GEOID20
    """).fetchall()

    features = []
    for geoid, name, county_fips, geom_json in rows:
        features.append({
            "type": "Feature",
            "properties": {"geoid": geoid, "name": name, "county_fips": county_fips},
            "geometry": json.loads(geom_json),
        })

    fc = {"type": "FeatureCollection", "features": features}
    return JSONResponse(
        content=fc,
        headers={"Cache-Control": "public, max-age=86400"},
    )


DISTRICT_TABLES = {
    "congress": ("cd_geo", "NAMELSAD", "GEOID"),
    "state_senate": ("sldu_geo", "NAMELSAD", "GEOID"),
    "state_house": ("sldl_geo", "NAMELSAD", "GEOID"),
    "county": ("county_geo", "NAMELSAD", "GEOID"),
}


@router.get("/geometry/districts/{level}")
def district_geometry(level: str):
    """Return district boundary GeoJSON for a given level."""
    if level not in DISTRICT_TABLES:
        return JSONResponse(
            status_code=404,
            content={"error": f"Unknown level: {level}. Use: {list(DISTRICT_TABLES)}"},
        )

    table, name_col, id_col = DISTRICT_TABLES[level]

    # Check for cached file
    cached = DATA_DIR / f"{level}_geometry.geojson"
    if cached.exists():
        return FileResponse(
            cached,
            media_type="application/geo+json",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    from nc_voter.api.app import get_db

    con = get_db()
    rows = con.execute(f"""
        SELECT {id_col} AS id,
               {name_col} AS name,
               ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001)) AS geometry
        FROM {table}
        ORDER BY {id_col}
    """).fetchall()

    features = []
    for row_id, name, geom_json in rows:
        features.append({
            "type": "Feature",
            "properties": {"id": row_id, "name": name},
            "geometry": json.loads(geom_json),
        })

    fc = {"type": "FeatureCollection", "features": features}
    return JSONResponse(
        content=fc,
        headers={"Cache-Control": "public, max-age=86400"},
    )


def export_vtd_geojson(db_path: Path | None = None) -> Path:
    """Export VTD polygons from DuckDB to a GeoJSON file. Used by CLI."""
    import duckdb
    from nc_voter.config import DB_PATH

    path = db_path or DB_PATH
    con = duckdb.connect(str(path), read_only=True)
    con.execute("INSTALL spatial; LOAD spatial")

    rows = con.execute("""
        SELECT GEOID20 AS geoid,
               NAME20 AS name,
               COUNTYFP20 AS county_fips,
               ST_AsGeoJSON(ST_ReducePrecision(geom, 0.00001)) AS geometry
        FROM vtd
        ORDER BY GEOID20
    """).fetchall()
    con.close()

    features = []
    for geoid, name, county_fips, geom_json in rows:
        features.append({
            "type": "Feature",
            "properties": {"geoid": geoid, "name": name, "county_fips": county_fips},
            "geometry": json.loads(geom_json),
        })

    fc = {"type": "FeatureCollection", "features": features}

    GEOJSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(GEOJSON_PATH, "w") as f:
        json.dump(fc, f)

    return GEOJSON_PATH
