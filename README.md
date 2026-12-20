# Kentucky Voter Registration & 2026 Election Turnout Analysis (2017–2026)

A county-level, legislative-district, and precinct-level analysis of Kentucky voter registration trends (February 2017 – October 2026) cross-referenced with 2026 Primary turnout, November 3, 2026 General Election results, and U.S. Census socioeconomic data across all 120 counties, 6 U.S. Congressional districts, 38 State Senate districts, 100 State House districts, and Woodford County precincts.

## Interactive County Explorer & Election Realignment

- **Historical Voter Turnout Explorer (1998–2026):** [Interactive Kentucky County Turnout Map & Time-Series Dashboard](https://joedinoto.github.io/KY_voter_and_election_analysis/ky_historical_turnout_explorer.html) — Click any of Kentucky's 120 counties to compare General vs. Primary turnout, gender gaps, age cohorts, and party participation against statewide averages.

* **Live Interactive Map:** [Explore Kentucky County Registration & Election Results](https://joedinoto.github.io/KY_voter_and_election_analysis/)

### Election Visuals

**Partisan Registration Shift**
![Kentucky Partisan Registration Shift](https://github.com/joedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_reg_shift_2017_2026_3089.png)

**Registration Shift vs. Presidential Vote Swing**
![Registration Shift vs Presidential Vote Swing](https://github.com/joedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_reg_shift_vs_pres_swing_scatter.png)

## Directory Structure

* **`data/`**: Raw monthly and election-snapshot registration spreadsheets (`.xls` / `.xlsx`), official State Board of Elections / Secretary of State turnout and results PDFs (`2026P Turnout Age Gender.pdf`, `woodford_2026g_cumulative.pdf`), and U.S. Census Bureau ACS exports (`ACSDT5Y2023.B19013-*.csv`).
* **`python scripts/`**: Data cleaning, PDF/Census parsing, statistical analysis, and mapping scripts.
* **`output_csv/`**: Cleaned master registration datasets, party/age/sex turnout tables, legislative district summaries, Census cross-reference tables, and Woodford County precinct/race CSVs.
* **`output_png/`**: Exported charts, choropleth maps, scatter plots, and summary tables.
* **`shapefiles/`**: Cached U.S. Census Cartographic Boundary geometries and Kentucky SBE Voting Tabulation District (`Ky_SBE_VTD_Boundaries_WM`) precinct boundaries projected to **EPSG:3089** (NAD83 / Kentucky Single Zone).

## Data Sources

* **Voter Registration Statistics (2017–2026):** [Kentucky State Board of Elections Registration Statistics](https://ky.gov) (126 monthly and pre-election county and district reports).
* **2026 Primary Turnout by Party, Age & Sex:** [Kentucky State Board of Elections Turnout Page](https://ky.gov) (`2026P Turnout Age Gender.pdf`, 137-page report dated `6/30/2026`).
* **November 3, 2026 General Election Turnout & Results:** [Kentucky Secretary of State Election Night Reporting](https://ky.gov) county cumulative PDFs (`https://ky.gov{id}`, e.g., ID `122` for Woodford County) and the [Kentucky State Board of Elections 2026 Results](https://ky.gov) repository.
* **Socioeconomic Data:** U.S. Census Bureau (`data.census.gov`) **2023 ACS 5-Year Estimates Table B19013** (Median Household Income across all 120 Kentucky counties).
* **Geographic Boundaries:** U.S. Census Bureau `cb_2025_us_all_500k.zip` Cartographic Boundary Shapefiles (Counties, Congressional Districts, State Senate `SLDU`, State House `SLDL`) and Kentucky Geography Network / SBE `Ky_SBE_VTD_Boundaries_WM` precinct shapefile, projected to **EPSG:3089**.

## Data Anomalies & Processing Notes

### 1. SBE "Voter Turnout by Age and Sex" PDF Structure (Reusable Blueprint for 2026G General Election)
When the Kentucky State Board of Elections publishes the corresponding **2026 General Election (`2026G`) Turnout by Age and Sex PDF**, `python scripts/parse_2026_turnout_by_party.py` can parse it directly using these exact structural rules:
* **137-Page Multi-Entity Layout (2 Entities per Page):** Pages 2–137 each contain **two geographic blocks per page** (e.g., two counties or two legislative districts per page) in sequential order:
  * **Page 1:** `Statewide` (1 entity)
  * **Pages 2–4:** `Congressional District 1` through `6` (3 pages, 2 districts/page)
  * **Pages 5–23:** `Senate District 1` through `38` (19 pages, 2 districts/page)
  * **Pages 24–73:** `House District 1` through `100` (50 pages, 2 districts/page)
  * **Pages 74–77:** `Supreme Court District 1` through `7` (4 pages)
  * **Pages 78–137:** `Adair` through `Woodford` Counties (60 pages, 2 alphabetical counties/page)
  * **Parser Rule:** Track `current_geo_type` and `current_geo_name` **line-by-line** rather than once per page, switching entities whenever a new geographic header appears mid-page.
* **5 Age Brackets & Sex Sub-Rows:** Each entity block reports **5 Age Groups** (`Age Group 1 (17-24)`, `Age Group 2 (25-34)`, `Age Group 3 (35-49)`, `Age Group 4 (50-61)`, `Age Group 5 (62 & over)`), each broken down into `All` (bracket header line), `Females`, `Males`, and `None`, followed by a **Page Total** summary block (`Total`, `Females`, `Males`, `None`).
  * **Parser Rule:** Always filter on `(Age_Group == "Total") & (Sex == "All")` when extracting entity-level totals so `Females`, `Males`, and `None` summary rows are not double-counted.
* **12-Column Numeric Row Format:** Every data row contains 12 numeric fields across four registration groups (`Total`, `Dem`, `Rep`, `Other`): `Reg.`, `Number voting`, and `Percent turnout` (`([\d,]+)\s+([\d,]+)\s+([\d.]+)%` repeated 4 times).

### 2. County Cumulative Results PDF Structure (Woodford County ID `122` / Harp Enterprises Format)
`python scripts/analyze_woodford_2026g_results.py` parses county cumulative results reports (`CumulativePdf/{id}`, cached locally as `data/woodford_2026g_cumulative.pdf` due to TLS cipher constraints in Python `urllib`):
* **15-Page Countywide Race Report (Not Split by Precinct):** Every page repeats the countywide header (`OFFICIAL BALLOT FOR WOODFORD COUNTY`, `Ballots Cast 12352`, `Polling Places Reporting 7 of 7 = 100.00%`) followed by sequential contest blocks (`STRAIGHT PARTY`, `UNITED STATES SENATOR`, `UNITED STATES REPRESENTATIVE...`, `STATE SENATOR`, `STATE REPRESENTATIVE`, county offices, judicial races, and ballot measures).
* **5 Voting-Mode Columns per Candidate Line:** Every candidate row contains an optional party code (`REP`, `DEM`, `KY`, `IND`, `LIB`, `GRN`, `CON`, `REF`, `SWP`, `NON`, `W`) followed by **5 pairs of `(Votes, Percent)`** in exact order:
  1. `Absentee` (In-Person / Excused)
  2. `Mail-In Absentee`
  3. `Walk-in Early Voting`
  4. `Election Day Voting`
  5. `Total`
* **Contest Footer Rows:** Each contest concludes with `Cast Votes:`, `Undervotes:`, and `Overvotes:` lines across the same 5 columns, allowing exact drop-off and straight-ticket rate calculations.

### 3. Precinct Boundaries & U.S. Census CSV Processing
* **Kentucky SBE VTD Precinct Shapefile (`Ky_SBE_VTD_Boundaries_WM`):** Updated October 2026 (`created_da = 2026-10-13`), providing statewide precinct polygons across all 120 counties. Joins cleanly to monthly SBE precinct Excel tabs on `CountyName` and `PrecinctCo` (`A101`, `B101`, etc.).
* **Transposed `data.census.gov` CSV Exports:** Web table downloads from `data.census.gov` (`ACSDT5Y2023.B19013-*.csv`) place each county in a separate `<County> County, Kentucky!!Estimate` column. `python scripts/analyze_ky_census_vs_turnout.py` parses all 120 `!!Estimate` columns directly without requiring live API access.

### 4. County & Election Night Reporting Anomalies
* **County Code vs. Federal FIPS Numbering:** Kentucky's internal `County_Code` numbers the 120 alphabetical counties sequentially (`001` Adair through `120` Woodford), whereas U.S. Census county FIPS codes use odd numbers only (`21001` through `21239`). All spatial joins match on normalized `County_Name` to prevent 50% join loss.
* **Election Night Reporting PDF ID Offset:** On `vrsws.sos.ky.gov/liveresults/CumulativePdf/{id}`, IDs `1` and `2` are statewide/federal summary placeholders; the 120 alphabetical counties run from **ID `3` (Adair)** through **ID `122` (Woodford)**.
* **Vendor PDF Layout Differences (ES&S vs. Harp / Hart):**
  * **6 counties** (`Breathitt`, `Clay`, `Floyd`, `Johnson`, `Leslie`, and `Rockcastle`) use ES&S reporting layouts (`"<County> County, Kentucky"` with `"Ballots Cast - Total"`).
  * **114 counties** use Harp Enterprises / Hart InterCivic layouts (`"OFFICIAL BALLOT FOR <COUNTY> COUNTY"` or `"Registered Voters <cast> of <reg>"`).
* **Laurel County Scanned Image PDF (ID `65`):** Laurel County uploaded a scanned paper printout (`516 KB`) with no embedded text layer (`First line: []`). Its total ballots cast figure was transcribed manually from PDF ID `65`.
* **Elliott County Precinct-Only PDF (ID `34`):** Elliott County's cumulative PDF reported only a single precinct (`226` ballots cast of `696` registered). Complete countywide totals (`1,797` ballots cast across Precincts `A101`–`G101`) were retrieved from `Elliott_2026g_summary.csv` on the [Kentucky State Board of Elections 2026 Results](https://ky.gov) portal (indexed via [Paper Trail Politics](https://papertrailpolitics.com)).
* **2022 Legislative Redistricting:** Kentucky enacted updated U.S. House, State Senate, and State House district boundaries in January 2022 following the 2020 U.S. Census, marked by vertical reference lines in longitudinal district charts.
* **LibreOffice Calc UTF-7 Header Encoding:** Editing `.csv` files in LibreOffice Calc on Linux encoded underscores (`_`) as `+AF8-`; downstream scripts normalize column headers automatically.

### 5. Historical Turnout Archive Anomalies (1998–2026)

- **Three Distinct SBE Report Eras:**
  - **2014–2026 (Modern Layout PDFs):** 100% digital text extraction (`src/pdf_parser.py`) with exact voter-for-voter agreement between 120-county sums and statewide totals.
  - **2006–2012 (`PROGRAM: SBNVRSAG` Mainframe Reports):** Fixed-width mainframe reports (`src/legacy_sbnvrsag_parser.py`) covering Statewide, Congressional, Senatorial, Legislative, and County blocks.
  - **1998–2004 (Scanned Dot-Matrix PDFs):** Image-only scans processed via Tesseract OCR (`src/ocr_parser.py`) with mathematical cross-checks (`Total = Dem + Rep + Other`).
- **Swapped & Mislinked SBE Portal Files:**
  - For **2007G, 2008G, 2008P, 2010G, and 2010P**, the Statewide and County download links on the SBE archive page are swapped; `src/validator.py` classifies each file by its internal geographic headers rather than its filename.
  - The **2004G Statewide** link points to a precinct voter registration report (`SBNVRSTR`), and **2006G Statewide** is an unreadable scan; both elections are covered via their complete 120-county books.


## Maps & Visual Outputs

### 1. Socioeconomic Cross-Reference (U.S. Census ACS vs. 2026 Turnout)

**Median Household Income (2023 ACS 5-Year) vs. 2026 Voter Turnout Across All 120 Counties**
![Kentucky Counties (N = 120): U.S. Census Median Household Income vs. 2026 Voter Turnout](output_png/ky_census_income_vs_turnout_2026.png)

### 2. Woodford County Deep-Dive Case Study (2017–2026)

**Precinct-Level Voter Registration Geography (October 2026)**
![Woodford County, Kentucky: Precinct-Level Voter Registration Geography (October 2026)](output_png/woodford_precinct_partisan_maps_2026-10.png)

**Longitudinal Registration, Bluegrass Peers, Demographics & Precinct Profile**
![Woodford County, Kentucky: Longitudinal Registration, Regional Context, Demographics & Precinct Profile (2017–2026)](output_png/woodford_county_deep_dive_2017_2026.png)

**November 3, 2026 General Election Ticket-Splitting & Voting Mode Breakdown**
![Woodford County, Kentucky: November 3, 2026 General Election Ticket-Splitting & Voting Mode Breakdown](output_png/woodford_2026g_ticket_splitting_and_modes.png)

**Registered Electorate Breakdown: Votes vs. Did Not Vote (DNV)**
![Woodford County, Kentucky: November 3, 2026 General Election Electorate Breakdown (Votes vs. DNV)](output_png/woodford_2026g_electorate_pie.png)
![Woodford County, Kentucky: 2026 Primary 6-Slice Electorate Breakdown (Voted vs. Did Not Vote by Party)](output_png/woodford_2026p_6slice_electorate_pie.png)

### 3. 2026 Primary Turnout by Registered Party, Age & Sex

**County Turnout Rates by Party & Turnout Gap (`REP % − DEM %`)**
![Kentucky 2026 Primary Voter Turnout by Registered Party Across All 120 Counties](output_png/ky_2026p_party_turnout_maps.png)

**State Senate Districts (38 Seats): Party Turnout Rates & Turnout Gap (`REP % − DEM %`)**
![Kentucky State Senate (38 Seats): Democratic 2026 Primary Turnout Rate](output_png/ky_2026p_senate_01_dem_pct.png)
![Kentucky State Senate (38 Seats): Republican 2026 Primary Turnout Rate](output_png/ky_2026p_senate_02_rep_pct.png)
![Kentucky State Senate (38 Seats): Party Turnout Rate Gap](output_png/ky_2026p_senate_03_turnout_gap.png)

**Statewide Turnout by Age Cohort (`17–24` to `62 & over`), Party & Sex**
![Kentucky 2026 Primary Voter Turnout by Age Cohort, Party Affiliation, and Sex](output_png/ky_2026p_turnout_by_age_sex_party.png)

### 4. November 3, 2026 General Election Turnout

**County Voter Turnout Map & Tier Breakdown**
![Kentucky Voter Turnout by County: November 3, 2026 General Election](output_png/ky_county_voter_turnout_2026_11.png)

**Turnout vs. Partisan & Non-Major (`OTH`) Registration**
![Kentucky County Voter Turnout vs. Partisan Registration](output_png/ky_2026_turnout_vs_party_scatter.png)
![Kentucky County Voter Turnout vs. Independent & Unaffiliated Registration](output_png/ky_2026_turnout_vs_oth_scatter.png)

### 5. County Partisan Registration: Majority (≥50%) vs. Plurality (<50%)

**October 2026 County Map & Summary Tables**
![Kentucky Voter Registration: Plurality vs. Majority Party by County (October 2026)](output_png/ky_plurality_majority_map_with_tables_2026-10.png)

**February 2017 County Map & Summary Tables**
![Kentucky Voter Registration: Plurality vs. Majority Party by County (February 2017)](output_png/ky_plurality_majority_map_with_tables_2017-02.png)

**2017–2026 County Partisan Margin Swing**
![Kentucky County Partisan Registration Swing: February 2017 to October 2026](output_png/ky_county_partisan_swing_2017-02_to_2026-10.png)

### 6. Legislative Districts (Congressional, State Senate & State House)

**U.S. Congressional Districts (6 Seats — 2017–2026 Trends & October 2026 Map)**
![Kentucky Congressional Districts: Voter Registration Share Trends (2017–2026)](output_png/ky_congressional_trends_2017_2026.png)
![Kentucky Congressional Districts: Majority vs. Plurality Party (October 2026)](output_png/ky_congressional_map_2026_10.png)

**Kentucky State Senate Districts (38 Seats — October 2026)**
![Kentucky State Senate Districts (38 Seats): Plurality vs. Majority Party (October 2026)](output_png/ky_senate_plurality_majority_map_with_tables_2026-10.png)

**Kentucky State House Districts (100 Seats — October 2026)**
![Kentucky State House Districts (100 Seats): Plurality vs. Majority Party (October 2026)](output_png/ky_house_plurality_majority_map_with_tables_2026-10.png)

### 7. Statewide Trends & Gender Breakdown

**Statewide Democratic vs. Republican Share (0%–100% Scale)**
![Kentucky Statewide Voter Registration Share (2017–2026)](output_png/ky_dem_rep_registration_share_2017_2026_0_100.png)

**Statewide & County Gender Registration Gap**
![Kentucky Statewide Voter Registration by Gender (2017–2026)](output_png/ky_gender_registration_trends_2017_2026.png)
![Kentucky County Voter Registration Gender Gap (October 2026)](output_png/ky_county_gender_gap_map_2026_10.png)


### 8. Historical Turnout Trends & County Dispersion (2006–2026)

**Statewide Turnout by Election Cycle (Presidential, Midterm & Gubernatorial)**
![Kentucky Statewide Voter Turnout by Election Cycle (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_turnout_by_election_cycle_2006_2026.png)

**Generational Turnout Gap & Partisan/Gender Trends**
![Kentucky General Election Turnout by Age Cohort (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_generational_turnout_gap_2006_2026.png)
![Kentucky General Election Turnout by Party Affiliation & Sex (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_partisan_and_gender_turnout_2006_2026.png)

**120-County Dispersion vs. Statewide Average: By Party (General & Primary)**
![Kentucky General Election Turnout by Party Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_general_by_party_2006_2026.png)
![Kentucky Primary Election Turnout by Party Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_primary_by_party_2006_2026.png)

**120-County Dispersion vs. Statewide Average: By Sex (General & Primary)**
![Kentucky General Election Turnout by Sex Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_general_by_sex_2006_2026.png)
![Kentucky Primary Election Turnout by Sex Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_primary_by_sex_2006_2026.png)

**120-County Dispersion vs. Statewide Average: By Age Cohort (General & Primary)**
![Kentucky General Election Turnout by Age Cohort Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_general_by_age_2006_2026.png)
![Kentucky Primary Election Turnout by Age Cohort Across All 120 Counties (2006–2026)](https://https://github.comjoedinoto/KY_voter_and_election_analysis/raw/main/output_png/ky_county_spaghetti_primary_by_age_2006_2026.png)
