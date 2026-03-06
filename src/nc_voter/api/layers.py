"""Layer data endpoints — per-VTD metrics for map coloring."""

from __future__ import annotations

from fastapi import APIRouter, Query

from nc_voter.api.app import get_db

router = APIRouter()

# Map election_date strings used in the DB for general elections
GENERAL_ELECTIONS = {
    2024: "11/05/2024",
    2020: "11/03/2020",
    2016: "11/08/2016",
    2012: "11/06/2012",
    2008: "11/04/2008",
    2004: "11/02/2004",
}

# Presidential contest names vary by year
PRESIDENTIAL_CONTESTS = {
    2024: "US PRESIDENT",
    2020: "US PRESIDENT",
    2016: "US PRESIDENT",
    2012: "PRESIDENT AND VICE PRESIDENT OF THE UNITED STATES",
    2008: "PRESIDENT AND VICE PRESIDENT OF THE UNITED STATES",
    2004: "PRESIDENT",
}


@router.get("/layers/swing")
def swing_layer(
    year1: int = Query(default=2020, description="Base election year"),
    year2: int = Query(default=2024, description="Comparison election year"),
):
    """Per-VTD presidential vote swing between two elections."""
    con = get_db()

    sql = f"""
        WITH y1 AS (
            SELECT
                '37' || pc.county_fips || pc.vtdst20 AS geoid,
                SUM(CASE WHEN er.choice_party = 'REP' THEN er.total_votes ELSE 0 END) AS rep_votes,
                SUM(er.total_votes) AS total_votes
            FROM election_results er
            JOIN county_geo cg ON UPPER(cg.NAME) = er.county
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND er.precinct = pc.precinct
            WHERE er.election_date = '{GENERAL_ELECTIONS[year1]}'
              AND er.contest_name = '{PRESIDENTIAL_CONTESTS[year1]}'
              AND (er.real_precinct = 'Y' OR er.real_precinct IS NULL)
            GROUP BY pc.county_fips, pc.vtdst20
            HAVING SUM(er.total_votes) > 0
        ),
        y2 AS (
            SELECT
                '37' || pc.county_fips || pc.vtdst20 AS geoid,
                SUM(CASE WHEN er.choice_party = 'REP' THEN er.total_votes ELSE 0 END) AS rep_votes,
                SUM(er.total_votes) AS total_votes
            FROM election_results er
            JOIN county_geo cg ON UPPER(cg.NAME) = er.county
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND er.precinct = pc.precinct
            WHERE er.election_date = '{GENERAL_ELECTIONS[year2]}'
              AND er.contest_name = '{PRESIDENTIAL_CONTESTS[year2]}'
              AND (er.real_precinct = 'Y' OR er.real_precinct IS NULL)
            GROUP BY pc.county_fips, pc.vtdst20
            HAVING SUM(er.total_votes) > 0
        )
        SELECT
            COALESCE(y1.geoid, y2.geoid) AS geoid,
            ROUND(100.0 * y1.rep_votes / y1.total_votes, 1) AS rep_pct_y1,
            ROUND(100.0 * y2.rep_votes / y2.total_votes, 1) AS rep_pct_y2,
            ROUND(100.0 * y2.rep_votes / y2.total_votes
                - 100.0 * y1.rep_votes / y1.total_votes, 1) AS swing,
            COALESCE(y2.total_votes, y1.total_votes) AS total_votes
        FROM y1
        FULL OUTER JOIN y2 ON y1.geoid = y2.geoid
        WHERE y1.geoid IS NOT NULL AND y2.geoid IS NOT NULL
        ORDER BY geoid
    """

    rows = con.execute(sql).fetchall()
    return [
        {
            "geoid": r[0],
            "rep_pct_y1": r[1],
            "rep_pct_y2": r[2],
            "swing": r[3],
            "total_votes": r[4],
        }
        for r in rows
    ]


@router.get("/layers/registration")
def registration_layer():
    """Per-VTD party registration breakdown."""
    con = get_db()

    # Join via precinct_abbrv; fall back to vtd_abbrv for unmatched voters
    sql = """
        WITH reg AS (
            SELECT '37' || pc.county_fips || pc.vtdst20 AS geoid, vr.party_cd
            FROM voter_registration vr
            JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND vr.precinct_abbrv = pc.precinct
            WHERE vr.precinct_abbrv IS NOT NULL AND vr.status_cd = 'A'
            UNION ALL
            SELECT '37' || pc.county_fips || pc.vtdst20 AS geoid, vr.party_cd
            FROM voter_registration vr
            JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND vr.vtd_abbrv = pc.precinct
            WHERE vr.status_cd = 'A' AND vr.vtd_abbrv IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM precinct_crosswalk pc2
                WHERE pc2.county_fips = cg.COUNTYFP AND pc2.precinct = vr.precinct_abbrv
              )
        )
        SELECT
            geoid,
            ROUND(100.0 * SUM(CASE WHEN party_cd = 'DEM' THEN 1 ELSE 0 END) / COUNT(*), 1) AS dem_pct,
            ROUND(100.0 * SUM(CASE WHEN party_cd = 'REP' THEN 1 ELSE 0 END) / COUNT(*), 1) AS rep_pct,
            ROUND(100.0 * SUM(CASE WHEN party_cd = 'UNA' THEN 1 ELSE 0 END) / COUNT(*), 1) AS una_pct,
            COUNT(*) AS total
        FROM reg
        GROUP BY geoid
        HAVING total > 0
        ORDER BY geoid
    """

    rows = con.execute(sql).fetchall()
    return [
        {
            "geoid": r[0],
            "dem_pct": r[1],
            "rep_pct": r[2],
            "una_pct": r[3],
            "total": r[4],
        }
        for r in rows
    ]


@router.get("/layers/turnout")
def turnout_layer(
    year: int = Query(default=2024, description="Election year"),
):
    """Per-VTD turnout rates by party."""
    con = get_db()
    election_date = GENERAL_ELECTIONS.get(year)
    if not election_date:
        return []

    # Parse date for voter_history (stored as DATE type)
    parts = election_date.split("/")
    date_literal = f"{parts[2]}-{parts[0]}-{parts[1]}"

    sql = f"""
        WITH registered AS (
            SELECT '37' || pc.county_fips || pc.vtdst20 AS geoid, vr.ncid, vr.party_cd
            FROM voter_registration vr
            JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND vr.precinct_abbrv = pc.precinct
            WHERE vr.precinct_abbrv IS NOT NULL AND vr.status_cd = 'A'
            UNION ALL
            SELECT '37' || pc.county_fips || pc.vtdst20 AS geoid, vr.ncid, vr.party_cd
            FROM voter_registration vr
            JOIN county_geo cg ON UPPER(cg.NAME) = vr.county_desc
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND vr.vtd_abbrv = pc.precinct
            WHERE vr.status_cd = 'A' AND vr.vtd_abbrv IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM precinct_crosswalk pc2
                WHERE pc2.county_fips = cg.COUNTYFP AND pc2.precinct = vr.precinct_abbrv
              )
        ),
        voted AS (
            SELECT DISTINCT ncid
            FROM voter_history
            WHERE election_lbl = DATE '{date_literal}'
        )
        SELECT
            r.geoid,
            ROUND(100.0 * COUNT(v.ncid) / COUNT(*), 1) AS overall_turnout,
            ROUND(100.0 * SUM(CASE WHEN r.party_cd = 'REP' AND v.ncid IS NOT NULL THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN r.party_cd = 'REP' THEN 1 ELSE 0 END), 0), 1) AS rep_turnout,
            ROUND(100.0 * SUM(CASE WHEN r.party_cd = 'DEM' AND v.ncid IS NOT NULL THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN r.party_cd = 'DEM' THEN 1 ELSE 0 END), 0), 1) AS dem_turnout,
            ROUND(100.0 * SUM(CASE WHEN r.party_cd = 'UNA' AND v.ncid IS NOT NULL THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN r.party_cd = 'UNA' THEN 1 ELSE 0 END), 0), 1) AS una_turnout,
            COUNT(*) AS total_registered
        FROM registered r
        LEFT JOIN voted v ON r.ncid = v.ncid
        GROUP BY r.geoid
        HAVING total_registered > 0
        ORDER BY r.geoid
    """

    rows = con.execute(sql).fetchall()
    return [
        {
            "geoid": r[0],
            "overall_turnout": r[1],
            "rep_turnout": r[2],
            "dem_turnout": r[3],
            "una_turnout": r[4],
            "total_registered": r[5],
        }
        for r in rows
    ]


@router.get("/layers/vap-turnout")
def vap_turnout_layer(
    year: int = Query(default=2024, description="Election year"),
):
    """Per-VTD turnout as percentage of voting age population (18+)."""
    con = get_db()
    election_date = GENERAL_ELECTIONS.get(year)
    contest_name = PRESIDENTIAL_CONTESTS.get(year)
    if not election_date or not contest_name:
        return []

    sql = f"""
        WITH real_votes AS (
            SELECT
                '37' || pc.county_fips || pc.vtdst20 AS geoid,
                pc.county_fips,
                SUM(er.total_votes) AS total_votes
            FROM election_results er
            JOIN county_geo cg ON UPPER(cg.NAME) = er.county
            JOIN precinct_crosswalk pc ON cg.COUNTYFP = pc.county_fips AND er.precinct = pc.precinct
            WHERE er.election_date = '{election_date}'
              AND er.contest_name = '{contest_name}'
              AND (er.real_precinct = 'Y' OR er.real_precinct IS NULL)
            GROUP BY pc.county_fips, pc.vtdst20
        ),
        county_real AS (
            SELECT county_fips, SUM(total_votes) AS real_total
            FROM real_votes GROUP BY county_fips
        ),
        county_all AS (
            SELECT cg.COUNTYFP AS county_fips, SUM(er.total_votes) AS all_total
            FROM election_results er
            JOIN county_geo cg ON UPPER(cg.NAME) = er.county
            WHERE er.election_date = '{election_date}'
              AND er.contest_name = '{contest_name}'
            GROUP BY cg.COUNTYFP
        ),
        county_nonreal AS (
            SELECT ca.county_fips,
                   ca.all_total - cr.real_total AS nonreal_votes,
                   cr.real_total
            FROM county_all ca
            JOIN county_real cr ON ca.county_fips = cr.county_fips
            WHERE cr.real_total > 0
        ),
        vtd_with_vap AS (
            SELECT rv.geoid, rv.county_fips, rv.total_votes AS precinct_votes,
                   vap.pop_18_plus
            FROM real_votes rv
            JOIN vtd_vap vap ON rv.geoid = vap.geoid
            WHERE vap.pop_18_plus > 0
        ),
        county_vtd_vap AS (
            SELECT county_fips, SUM(pop_18_plus) AS county_vap
            FROM vtd_with_vap GROUP BY county_fips
        ),
        allocated AS (
            SELECT vv.geoid,
                   vv.precinct_votes
                     + ROUND(cn.nonreal_votes * 1.0 * vv.pop_18_plus / cv.county_vap) AS total_votes,
                   vv.pop_18_plus
            FROM vtd_with_vap vv
            JOIN county_nonreal cn ON vv.county_fips = cn.county_fips
            JOIN county_vtd_vap cv ON vv.county_fips = cv.county_fips
        )
        SELECT
            COALESCE(a.geoid, vap.geoid) AS geoid,
            COALESCE(a.total_votes, 0) AS total_votes,
            vap.pop_18_plus,
            LEAST(GREATEST(ROUND(100.0 * COALESCE(a.total_votes, 0) / vap.pop_18_plus, 1), 0), 100.0) AS vap_turnout
        FROM vtd_vap vap
        LEFT JOIN allocated a ON vap.geoid = a.geoid
        WHERE vap.pop_18_plus > 0
        ORDER BY vap.geoid
    """

    rows = con.execute(sql).fetchall()
    return [
        {
            "geoid": r[0],
            "total_votes": r[1],
            "pop_18_plus": r[2],
            "vap_turnout": r[3],
        }
        for r in rows
    ]


@router.get("/layers/demographics")
def demographics_layer():
    """Per-VTD demographics from ACS tract data via spatial overlay."""
    con = get_db()

    sql = """
        SELECT
            v.GEOID20 AS geoid,
            ROUND(100.0 * a.nh_white / NULLIF(a.total_pop, 0), 1) AS pct_white,
            ROUND(100.0 * a.nh_black / NULLIF(a.total_pop, 0), 1) AS pct_black,
            ROUND(100.0 * a.hispanic / NULLIF(a.total_pop, 0), 1) AS pct_hispanic,
            a.median_hh_income AS median_income,
            ROUND(a.bachelors_plus_pct, 1) AS pct_bachelors,
            ROUND(a.poverty_pct, 1) AS pct_poverty,
            a.total_pop
        FROM vtd v
        JOIN tract_geo tg
            ON v.COUNTYFP20 = tg.COUNTYFP
            AND ST_Contains(tg.geom, ST_Centroid(v.geom))
        JOIN acs_tract a
            ON a.GEOID = tg.GEOID
        WHERE a.total_pop > 0
        ORDER BY v.GEOID20
    """

    rows = con.execute(sql).fetchall()
    return [
        {
            "geoid": r[0],
            "pct_white": r[1],
            "pct_black": r[2],
            "pct_hispanic": r[3],
            "median_income": r[4],
            "pct_bachelors": r[5],
            "pct_poverty": r[6],
            "total_pop": r[7],
        }
        for r in rows
    ]
