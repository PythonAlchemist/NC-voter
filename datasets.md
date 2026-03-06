# NC Voter Data — Dataset Reference

## Core NCSBE Data

All datasets hosted at [dl.ncsbe.gov](https://dl.ncsbe.gov/data/). Free, no registration required.

### Voter Registration

- **URL**: https://www.ncsbe.gov/results-data/voter-registration-data
- **Direct download**: `https://dl.ncsbe.gov/data/ncvoter_Statewide.zip` (statewide) or `ncvoter##.zip` (per-county)
- **Layout file**: https://s3.amazonaws.com/dl.ncsbe.gov/data/layout_ncvoter.txt
- **Format**: Tab-delimited `.txt` inside ZIP
- **Update frequency**: Weekly
- **Size**: ~2-3 GB uncompressed, ~8 million records, 70 fields
- **Contents**: Voter name, NCID (unique voter ID), voter_reg_num, registration status/reason, residential and mailing address, phone, registration date, race_code, ethnic_code, party_cd, gender_code, birth_year, age_at_year_end, birth_state, precinct, municipality, ward, congressional/senate/house districts, county commission district, township, school/fire/water/sewer/sanitation/rescue/municipal districts, VTD
- **Notes**: SSN, driver's license, and full birthdate are redacted by law. `confidential_ind` flags protected voters. Historical snapshots available in `Voter_Registration/Snapshots/` on dl.ncsbe.gov.

### Voter History

- **URL**: https://www.ncsbe.gov/results-data/voter-history-data
- **Direct download**: `https://dl.ncsbe.gov/data/ncvhis_Statewide.zip` (statewide) or `ncvhis##.zip` (per-county)
- **Layout file**: https://s3.amazonaws.com/dl.ncsbe.gov/data/layout_ncvhis.txt
- **Format**: Tab-delimited `.txt` inside ZIP
- **Update frequency**: Weekly
- **Size**: ~10 years of history, one row per voter per election
- **Contents** (15 fields): county_id, county_desc, voter_reg_num, election_lbl, election_desc, voting_method, voted_party_cd, voted_party_desc, pct_label, pct_description, ncid, voted_county_id, voted_county_desc, vtd_label, vtd_description
- **Linkage**: Joins to voter registration via `ncid` or `county_id` + `voter_reg_num`
- **Notes**: Does NOT include vote choices — only that the voter participated and by what method (in-person, early voting, absentee by mail, etc.)

### Election Results (Precinct-Level)

- **URL**: https://www.ncsbe.gov/results-data/election-results/historical-election-results-data
- **Election Night Reporting**: https://er.ncsbe.gov/
- **Direct download**: `https://dl.ncsbe.gov/ENRS/`
- **Layout file**: https://dl.ncsbe.gov/ENRS/layout_results_pct.txt
- **Format**: CSV
- **Update frequency**: Published after each election; 20+ years of historical data
- **Contents**: Precinct-level vote counts by county, precinct, contest, candidate, and voting method. Includes federal, state, and local primaries, runoffs, and general elections.
- **Notes**: Precinct-sorted files have statistical noise added to protect ballot secrecy; totals may differ slightly from certified results.

### Absentee and Provisional Data

- **URL**: https://www.ncsbe.gov/results-data/absentee-and-provisional-data
- **Direct download**: `https://dl.ncsbe.gov/` (Elections folder by year)
- **Format**: CSV
- **Contents**: Voter-level absentee request and return data including ballot request date, return date, acceptance status, ballot type, and voter demographics. 20+ years available.

### Polling Place Data

- **URL**: https://www.ncsbe.gov/results-data/polling-place-data
- **Contents**: Locations of Election Day and early voting sites by county and precinct.

### Precinct/VTD Shapefiles

- **URL**: https://www.ncsbe.gov/results-data/voting-maps-redistricting
- **Direct download**: `https://dl.ncsbe.gov/ShapeFiles/Precinct/`
- **Format**: ESRI Shapefiles
- **Contents**: Precinct boundary geospatial data. Available for 2006 and 2012-2016+ election cycles.

### Voter Registration Statistics (Aggregated)

- **URL**: https://vt.ncsbe.gov/RegStat/
- **Contents**: Aggregated voter registration counts by county, party, race, gender, and age. Interactive web tool for quick lookups without downloading the full voter file.

### Candidate Filing Data

- **Example download**: `https://s3.amazonaws.com/dl.ncsbe.gov/Elections/2024/Candidate%20Filing/Candidate_Listing_2024.csv`
- **Format**: CSV
- **Contents**: All candidates who filed for each election, including office, party, and district.

---

## Campaign Finance

### NC State Board of Elections (State Races)

- **Transaction search**: https://cf.ncsbe.gov/CFTxnLkup/
- **Committee search**: https://cf.ncsbe.gov/CFOrgLkup/
- **Format**: Web search interface with export capability; no single bulk download
- **Update frequency**: Overnight database updates
- **Access**: Free, no registration
- **Contents**: Receipts and expenditures for all state-level candidates and committees. Searchable by committee, party, office, contributor, date range, job title.
- **Limitation**: No official bulk download. Must query the search tools and export results iteratively.

### FEC — Federal Election Commission (Federal Races)

- **Bulk data**: https://www.fec.gov/data/browse-data/
- **API**: https://api.open.fec.gov/developers/
- **Format**: Bulk CSV (pipe-delimited) and REST API (JSON)
- **Update frequency**: Electronic filings every 15 minutes; summary data daily/weekly
- **Access**: Bulk downloads free with no key. API requires a free API key.
- **Contents**: All contributions, expenditures, and filings for federal candidates (US House, US Senate, President) and PACs. Filter to NC by state field. Individual contribution files include donor name, address, employer, occupation, amount, date.

### ProPublica Campaign Finance API

- **URL**: https://projects.propublica.org/api-docs/campaign-finance/
- **Format**: REST API (JSON)
- **Access**: Free API key required; 5,000 requests/day
- **Contents**: FEC data in a developer-friendly API. Candidate profiles, committee details, filings, independent expenditures.

### OpenSecrets (Center for Responsive Politics)

- **URL**: https://www.opensecrets.org/
- **Format**: Web interface, bulk downloads, API
- **Access**: Bulk data requires free registration
- **Contents**: Aggregated and categorized FEC data. Industry/sector summaries and lobbying data tied to NC federal officeholders.

---

## Census and Demographics

### Decennial Census — PL 94-171 Redistricting Data

- **URL**: https://data.census.gov
- **NC-specific**: https://www.ncleg.gov/Redistricting
- **Format**: CSV, GIS geodatabases, API
- **Access**: Free, no registration
- **Contents**: Total population and voting-age population by race/ethnicity at block, block group, tract, county, and VTD level. NC General Assembly provides PL 94-171 data pre-joined to NC geography.

### American Community Survey (ACS)

- **URL**: https://www.census.gov/programs-surveys/acs/data.html
- **API**: https://www.census.gov/data/developers/data-sets/acs-5year.html
- **API key signup**: https://api.census.gov/data/key_signup.html
- **Format**: CSV via data.census.gov, JSON via API
- **Update frequency**: 1-year estimates (annually, counties 65k+ pop); 5-year estimates (annually, down to block group)
- **Contents**: Income, education, employment, housing, commuting, health insurance, language, poverty, and hundreds more socioeconomic variables. Available at tract and block group levels for NC.

### TIGER/Line Shapefiles

- **URL**: https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html
- **NC VTD file**: https://catalog.data.gov/dataset/tiger-line-shapefile-2020-state-north-carolina-voting-districts
- **Format**: ESRI Shapefiles
- **Contents**: Geographic boundaries for blocks, block groups, tracts, counties, VTDs, congressional districts, state legislative districts, places, and more.

### NC Office of State Budget and Management (OSBM)

- **URL**: https://www.osbm.nc.gov/facts-figures/population-demographics/nc-census-data
- **Format**: Reports, tables, visualizations
- **Contents**: NC-specific Census data summaries, population estimates, and projections.

---

## Academic and Nonpartisan Sources

### VEST (Voting and Election Science Team)

- **URL**: https://dataverse.harvard.edu/dataverse/electionscience
- **Format**: ESRI Shapefiles with election results joined to precinct geometry
- **Access**: Free via Harvard Dataverse
- **Contents**: Precinct-level election results with matching precinct boundary shapefiles (2016, 2018, 2020+). Vote totals by candidate for all statewide and federal races. Gold standard for precinct-level geospatial election analysis.

### MIT Election Data + Science Lab (MEDSL)

- **URL**: https://electionlab.mit.edu/data
- **Harvard Dataverse**: https://dataverse.harvard.edu/dataverse/medsl
- **Format**: CSV
- **Access**: Free, no registration
- **Contents**: Cleaned, standardized county-level and precinct-level election returns for all US states including NC. County presidential returns cover 2000-2020.

### Redistricting Data Hub

- **URL**: https://redistrictingdatahub.org/state/north-carolina/
- **Format**: Shapefiles, CSV
- **Access**: Free, some files require free registration
- **Contents**: NC-specific redistricting data including precinct boundaries matched with election results, PL 94-171 data disaggregated to precincts, voter file summaries by VTD, and crosswalks between redistricting cycles.

### Dave's Redistricting App (DRA) VTD Data

- **GitHub**: https://github.com/dra2020/vtd_data
- **Web app**: https://davesredistricting.org/
- **Format**: CSV aggregated to 2010 and 2020 VTDs
- **Access**: Free
- **Contents**: Census population and election data pre-aggregated to voting tabulation districts. Useful for redistricting analysis with election composites.

### NC General Assembly Redistricting Portal

- **URL**: https://www.ncleg.gov/Redistricting
- **Format**: GIS geodatabases, shapefiles, PDFs, CSV
- **Contents**: Current and historical congressional and state legislative district plans (maps, shapefiles, statistics) going back 30 years. Includes base data packages with Census block-level population data.

---

## Commercial/Enhanced Voter Files (Paid, for Reference)

- **L2 Political** (https://l2political.com/states/north-carolina/) — Enhanced voter file with appended consumer data, modeled partisanship scores, cell phones. ~$0.25/record.
- **TargetSmart** (https://targetsmart.com/) — Similar enhanced voter data with modeled scores. Paid/political subscription.

These are built on top of the public NCSBE voter file.

---

## Key Linkages

| Join | Fields | Notes |
|---|---|---|
| Voter Registration ↔ Voter History | `ncid` or `county_id` + `voter_reg_num` | Core linkage across NCSBE datasets |
| Voter Data ↔ Election Results | County + precinct code | Aggregate-level join |
| NCSBE ↔ Census VTDs | VTD code | VTD codes match between NCSBE and Census |
| Census ↔ ACS Demographics | GEOID (tract/block group) | Requires crosswalk from precinct/VTD to tract |
| Cross-cycle Precinct Matching | Redistricting Data Hub crosswalks | Precinct boundaries change between redistricting cycles |

## Practical Notes

- The statewide voter file is **2-3 GB uncompressed** — use chunked reading (pandas `chunksize`) or Polars/DuckDB for the full file
- VTD codes in NCSBE data correspond to Census VTDs, enabling demographic overlays
- Precinct boundaries change between redistricting cycles — use correct vintage of shapefiles
- The Redistricting Data Hub provides pre-built crosswalks for matching across cycles
- All NCSBE data is free with no registration
- Census API and FEC API both require free API keys
