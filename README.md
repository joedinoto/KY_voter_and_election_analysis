# Kentucky Voter Registration & 2026 General Election Turnout Analysis (2017–2026)

A county-level and legislative-district analysis of Kentucky voter registration trends (February 2017 – October 2026) cross-referenced with November 3, 2026 General Election turnout across all 120 counties, 6 U.S. Congressional districts, 38 State Senate districts, and 100 State House districts.

## Directory Structure

* **`data/`**: Raw monthly and election-snapshot registration spreadsheets (`.xls` / `.xlsx`).
* **`python scripts/`**: Data cleaning, PDF parsing, statistical analysis, and mapping scripts.
* **`output_csv/`**: Cleaned master registration datasets, turnout tables, legislative district summaries, and county shift tables.
* **`output_png/`**: Exported charts, choropleth maps, and summary tables.
* **`shapefiles/`**: Cached U.S. Census Cartographic Boundary geometries (`EPSG:3089`, NAD83 / Kentucky Single Zone).

## Data Sources

* **Voter Registration Statistics (2017–2026):** [Kentucky State Board of Elections Registration Statistics](https://ky.gov) (126 monthly and pre-election county and district reports).
* **November 3, 2026 General Election Turnout:** [Kentucky Secretary of State Election Night Reporting](https://ky.gov) county cumulative PDFs (`https://ky.gov{id}`) and the [Kentucky State Board of Elections 2026 Results](https://ky.gov) repository.
* **Geographic Boundaries:** U.S. Census Bureau `cb_2025_us_all_500k.zip` Cartographic Boundary Shapefiles (Counties, Congressional Districts, State Senate `SLDU`, and State House `SLDL`), projected to **EPSG:3089**.

## Data Anomalies & Processing Notes

* **County Code vs. Federal FIPS Numbering:** Kentucky's internal `County_Code` numbers the 120 alphabetical counties sequentially (`001` Adair through `120` Woodford), whereas U.S. Census county FIPS codes use odd numbers only (`21001` through `21239`). All spatial joins were matched on normalized `County_Name` to prevent 50% join loss.
* **Election Night Reporting PDF ID Offset:** On `vrsws.sos.ky.gov/liveresults/CumulativePdf/{id}`, IDs `1` and `2` are statewide/federal summary placeholders; the 120 alphabetical counties run from **ID `3` (Adair)** through **ID `122` (Woodford)**.
* **Vendor PDF Layout Differences (ES&S vs. Harp / Hart):**
  * **6 counties** (`Breathitt`, `Clay`, `Floyd`, `Johnson`, `Leslie`, and `Rockcastle`) use ES&S reporting layouts (`"<County> County, Kentucky"` with `"Ballots Cast - Total"`).
  * **114 counties** use Harp Enterprises / Hart InterCivic layouts (`"OFFICIAL BALLOT FOR <COUNTY> COUNTY"` or `"Registered Voters <cast> of <reg>"`).
* **Laurel County Scanned Image PDF (ID `65`):** Laurel County uploaded a scanned paper printout (`516 KB`) with no embedded text layer (`First line: []`). Its total ballots cast figure was transcribed manually from PDF ID `65`.
* **Elliott County Precinct-Only PDF (ID `34`):** Elliott County's cumulative PDF reported only a single precinct (`226` ballots cast of `696` registered). Complete countywide totals (`1,797` ballots cast across Precincts `A101`–`G101`) were retrieved from `Elliott_2026g_summary.csv` on the [Kentucky State Board of Elections 2026 Results](https://ky.gov) portal (indexed via [Paper Trail Politics](https://papertrailpolitics.com)).
* **2022 Legislative Redistricting:** Kentucky enacted updated U.S. House, State Senate, and State House district boundaries in January 2022 following the 2020 U.S. Census, marked by vertical reference lines in longitudinal district charts.
* **LibreOffice Calc UTF-7 Header Encoding:** Editing `.csv` files in LibreOffice Calc on Linux encoded underscores (`_`) as `+AF8-`; downstream scripts normalize column headers automatically.

## Maps & Visual Outputs

### 1. County Partisan Registration: Majority (≥50%) vs. Plurality (<50%)

**October 2026 County Map & Summary Tables**
![Kentucky Voter Registration: Plurality vs. Majority Party by County (October 2026)](output_png/ky_plurality_majority_map_with_tables_2026-10.png)

**February 2017 County Map & Summary Tables**
![Kentucky Voter Registration: Plurality vs. Majority Party by County (February 2017)](output_png/ky_plurality_majority_map_with_tables_2017-02.png)

**2017–2026 County Partisan Margin Swing**
![Kentucky County Partisan Registration Swing: February 2017 to October 2026](output_png/ky_county_partisan_swing_2017-02_to_2026-10.png)

### 2. November 3, 2026 General Election Turnout

**County Voter Turnout Map & Tier Breakdown**
![Kentucky Voter Turnout by County: November 3, 2026 General Election](output_png/ky_county_voter_turnout_2026_11.png)

**Turnout vs. Partisan & Non-Major (`OTH`) Registration**
![Kentucky County Voter Turnout vs. Partisan Registration](output_png/ky_2026_turnout_vs_party_scatter.png)
![Kentucky County Voter Turnout vs. Independent & Unaffiliated Registration](output_png/ky_2026_turnout_vs_oth_scatter.png)

### 3. Legislative Districts (Congressional, State Senate & State House)

**U.S. Congressional Districts (6 Seats — 2017–2026 Trends & October 2026 Map)**
![Kentucky Congressional Districts: Voter Registration Share Trends (2017–2026)](output_png/ky_congressional_trends_2017_2026.png)
![Kentucky Congressional Districts: Majority vs. Plurality Party (October 2026)](output_png/ky_congressional_map_2026_10.png)

**Kentucky State Senate Districts (38 Seats — October 2026)**
![Kentucky State Senate Districts (38 Seats): Plurality vs. Majority Party (October 2026)](output_png/ky_senate_plurality_majority_map_with_tables_2026-10.png)

**Kentucky State House Districts (100 Seats — October 2026)**
![Kentucky State House Districts (100 Seats): Plurality vs. Majority Party (October 2026)](output_png/ky_house_plurality_majority_map_with_tables_2026-10.png)

### 4. Statewide Trends & Gender Breakdown

**Statewide Democratic vs. Republican Share (0%–100% Scale)**
![Kentucky Statewide Voter Registration Share (2017–2026)](output_png/ky_dem_rep_registration_share_2017_2026_0_100.png)

**Statewide & County Gender Registration Gap**
![Kentucky Statewide Voter Registration by Gender (2017–2026)](output_png/ky_gender_registration_trends_2017_2026.png)
![Kentucky County Voter Registration Gender Gap (October 2026)](output_png/ky_county_gender_gap_map_2026_10.png)
