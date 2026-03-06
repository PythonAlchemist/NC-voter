"""Source registry, paths, and URL constants."""

from __future__ import annotations

from pathlib import Path

from nc_voter.sources.base import SourceConfig

# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "nc_voter.duckdb"

# --- Source Configurations ---

NCSBE_VOTER = SourceConfig(
    name="ncsbe_voter",
    description="NCSBE statewide voter registration (weekly snapshot)",
    url="https://dl.ncsbe.gov/data/ncvoter_Statewide.zip",
    table_name="voter_registration",
    file_glob="ncvoter_Statewide.txt",
    delimiter="\t",
    indexes=[
        "CREATE INDEX IF NOT EXISTS idx_vr_ncid ON voter_registration(ncid)",
        "CREATE INDEX IF NOT EXISTS idx_vr_county_reg ON voter_registration(county_id, voter_reg_num)",
        "CREATE INDEX IF NOT EXISTS idx_vr_party ON voter_registration(party_cd)",
        "CREATE INDEX IF NOT EXISTS idx_vr_county_vtd ON voter_registration(county_id, vtd_abbrv)",
    ],
    csv_options={"all_varchar": True},
)

NCSBE_HISTORY = SourceConfig(
    name="ncsbe_history",
    description="NCSBE statewide voter history (weekly snapshot)",
    url="https://dl.ncsbe.gov/data/ncvhis_Statewide.zip",
    table_name="voter_history",
    file_glob="ncvhis_Statewide.txt",
    delimiter="\t",
    indexes=[
        "CREATE INDEX IF NOT EXISTS idx_vh_ncid ON voter_history(ncid)",
        "CREATE INDEX IF NOT EXISTS idx_vh_election ON voter_history(election_lbl)",
    ],
)

NCSBE_RESULTS = SourceConfig(
    name="ncsbe_results",
    description="NCSBE precinct-level election results (all years)",
    url="https://dl.ncsbe.gov/ENRS/2024_11_05/results_pct_20241105.zip",
    table_name="election_results",
    file_glob="results_pct_*.txt",
    delimiter="\t",
    indexes=[
        "CREATE INDEX IF NOT EXISTS idx_er_county_pct ON election_results(\"County\", \"Precinct\")",
    ],
    csv_options={"all_varchar": True},
)

# --- Source Registry ---

SOURCES: dict[str, SourceConfig] = {
    s.name: s for s in [NCSBE_VOTER, NCSBE_HISTORY, NCSBE_RESULTS]
}
