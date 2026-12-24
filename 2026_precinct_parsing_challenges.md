#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 17:49:52 2026

@author: linuxlaptop
"""

# Parsing Kentucky 2026 Primary & General Precinct Results: Technical Notes & Data Engineering Challenges

## Overview
Extracting and joining precinct-level election results across Kentucky's 120 counties for the **2026 Primary (`2026_P`)** and **2026 General (`2026_G`)** elections requires harmonizing heterogeneous county PDF recap sheets against the Kentucky State Board of Elections (SBE) Voting Tabulation District (VTD) boundary shapefile (`3,194` precincts). Unlike states with a single uniform precinct CSV export, Kentucky counties report certified results using different voting system vendors, varying tabulation column counts, inconsistent precinct naming conventions, and occasional image-only scans.

---

## 1. Multi-Vendor PDF Layouts (`ES&S` vs. `Harp / Hart InterCivic`)
Kentucky counties primarily use two distinct election reporting formats, each requiring dedicated parsing logic:

* **Harp Enterprises / Hart InterCivic Layout (~78 Counties)**:
  * Prints candidate results with interleaved vote counts and percentages on a single line across four voting modes plus total (`Absentee Mail-In`, `Walk-In Absentee`, `Early Voting`, `Election Day Voting`, `Total`).
  * **Regex Solution**:
    ```regex
    ^(.+?)(?:\s+(REP|DEM|KY|IND|LIB|GRN|CON|REF|SWP|NON|W))?\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\$
    ```
  * **Primary Party Backfill**: Hart primary recaps frequently omit explicit `REP` / `DEM` party labels on individual candidate rows, requiring a secondary lookup table built from ES&S primary filings to map candidates back to their primary ballot.

* **Election Systems & Software (`ES&S`) Layout (~42 Counties)**:
  * Prints integer vote counts without inline percentages, but varies widely in the number of trailing integer columns depending on how the county clerk configured the summary report:
    * **1 Column**: `TOTAL` only (e.g., Breathitt & Magoffin 2026 Primary).
    * **2 Columns**: `TOTAL` and `Election Day` (e.g., Magoffin 2026 General).
    * **5 Columns**: `TOTAL`, `Mail`, `Early Excused (6-Day)`, `Early No-Excuse (3-Day)`, `Election Day`.
    * **6 Columns**: Adds `Provisional` as a sixth trailing column (e.g., Jefferson, Kenton, Clinton, Madison, and Robertson 2026 General).
  * **Regex Solution**: Expanding the trailing integer group to `{1,6}` and allowing zero or more spaces before the first digit (`(?:\s*[\d,]+){1,6}$`) resolved both variable column counts and tight character kerning in `pypdf` text extraction.

---

## 2. Image-Only Scanned PDFs & OCR Recovery
Several county recap files were uploaded as flat raster scans without an embedded text layer (`extract_text()` returned empty strings):

* **Affected Files**: `2026_p_elliott.pdf` (14 pages) and `2026_p_leslie.pdf` (37 pages).
* **Resolution**: Processed both files using `ocrmypdf --deskew` to inject a searchable text layer before re-running an incremental parser (`patch_missing_2026.py`), bringing `2026_P` coverage from 118/120 to **120/120 counties**.

---

## 3. Omitted County Recap Sheets & Statewide Certification Backfill
On the Kentucky SBE `2026 General Recap Sheets` portal, individual county recap PDFs were omitted for **Breathitt** and **Rowan** counties (118 counties listed), and **Magoffin County**'s uploaded file contained only a 1-page municipal recap (`City of Salyersville Mayor`).

* **Resolution**: Parsed the official statewide certification document (`2026_g_statewide.pdf`) to extract certified countywide totals for **Breathitt**, **Rowan**, and **Magoffin** across U.S. Senate and U.S. House races, achieving **120/120 county coverage** in `ky_2026_county_results.csv` and the unified `2020–2026` master panel.

---

## 4. Precinct Header Variations & VTD Shapefile Join Normalization
Joining extracted precinct rows to the 3,194 polygons in `Ky_SBE_VTD_Boundaries_WM` required resolving multiple county-specific formatting quirks:

* **Standalone Precinct Codes (Jefferson County)**: Jefferson County prints precinct codes alone on a line (`A107`) without a trailing precinct name, whereas most ES&S counties print `A107 PRECINCT NAME`. Updating the precinct regex to `^([A-Z]\d{3})(?:\s+.*)?$` captured all **646 Jefferson County VTDs**.
* **Hyphenated Precinct Names (Fayette County)**: Fayette County appends precinct names directly to the code (`A101-ALEXANDRIA`), while the VTD shapefile stores only `A101`. Normalizing keys via `.str.split("-").str[0]` matched all **286 Fayette County VTDs**.
* **Alternative Turnout Lines (Pike County)**: Pike County's primary recap formatted precinct headers as `A101 166 of 0 registered voters = 0.00%` rather than `A101 166 ballots cast`, requiring an alternation group `(?:ballots cast|of\s+\d)` to capture all **57 Pike County VTDs**.
* **Summary-Only County Uploads (`COUNTY_TOTAL`)**: Roughly 11–21 counties (such as Adair, Crittenden, Knox, Laurel, Lee, Letcher, Madison, and Wolfe) uploaded countywide summary reports without precinct-by-precinct splits. When mapping VTD polygons, these counties appear gray unless a countywide fallback margin is applied underneath the precinct layer.

---

## 5. Office Header Wrapping & Withdrawn Candidate Artifacts
* **Wrapped Table Headers**: In multi-thousand-page PDFs (`2026_g_jefferson.pdf` at 4,771 pages), wrapped header tokens like `Provision` or `U.S. SENATOR` / `District 3` occasionally overwrote the active office state. Matching U.S. Senate and U.S. House contests by both office regex and known candidate surnames (`BARR`, `BOOKER`, `CAMERON`, `MCGRATH`, etc.) prevented valid precinct rows from being dropped.
* **Summary Rows & Withdrawn Labels**: Filtered out ES&S subtotal lines (`Total Votes Cast`, `Contest Totals`, `Write-In Totals`) and normalized withdrawn/punctuation variants (`Nate MORRIS (Withdrawn)` -> `Nate MORRIS`, `A.Nick SHELLEY` -> `A. Nick SHELLEY`).
* **Memory-Safe Streaming**: Large multi-thousand-page PDFs triggered out-of-memory (`OOM`) kills when parsed in bulk with `pdfplumber`; switching to page-by-page streaming with `pypdf.PdfReader` reduced runtime from ~30 minutes to under 10 seconds with minimal RAM usage.

---

## 6. Eliminating Remaining Choropleth Map Gaps & Primary Party Backfills
Even after matching **2,606 / 3,194** VTD polygons for the 2026 General Election and **2,781 / 3,194** VTD polygons for the 2026 Primary Election, initial choropleth renders (`ky_2026g_senate_precincts.png` and `ky_2026p_senate_primary_precincts.png`) displayed gray polygons across three distinct edge cases:

* **District-Suffixed Primary Office Headers (Jefferson County)**:
  * **Problem**: In `2026_p_jefferson.pdf`, Republican primary Senate headers appeared as `REP U.S. SENATOR District 3` (and `District 4`), leaving `primary_party` or `party` blank on `645` precinct polygons and causing the Republican Primary map to render Jefferson County in gray even though `23,195` Andy Barr primary votes had been extracted.
  * **Resolution**: Applied a candidate-surname party backfill across both `ky_2026_precinct_results.csv` and `ky_2026_county_results.csv` (mapping `BARR`, `CAMERON`, `FARIS`, `MORRIS`, etc. to `REP` and `BOOKER`, `McGRATH`, `STEVENSON`, `ROMANS`, etc. to `DEM`), immediately lighting up all **646 Jefferson County VTDs** in both primary panels.
* **Countywide Fallback Layer for Summary-Only Uploads (`COUNTY_TOTAL`)**:
  * **Problem**: Roughly 11 to 21 counties (such as Adair, Bracken, Clinton, Crittenden, Knox, Laurel, Lee, Letcher, Madison, and Wolfe) uploaded countywide summary PDFs without precinct-by-precinct splits. Relying strictly on precinct-level joins left those counties blank on statewide VTD maps, and wrapped office headers in Bracken (`2026_p_bracken.pdf`) and Madison (`2026_p_madison.pdf`) caused office-string filters to miss their countywide primary totals.
  * **Resolution**: Matched countywide primary Senate totals by candidate surname rather than office string and joined certified countywide margins underneath the precinct layer (`sen26_g_margin_filled`, `sen26_p_barr_margin_filled`, `sen26_p_booker_margin_filled`).
* **Zero-Turnout Primary Precincts (`0 / 0` Division)**:
  * **Problem**: Roughly 30 individual precincts (primarily in Jefferson and Leslie counties) recorded zero Democratic primary ballots cast (`0 / 0 = NaN`), leaving isolated gray specks on the Democratic Primary map.
  * **Resolution**: Applied `.fillna(0.0)` after countywide fallback mapping, reducing unmapped gray polygons from **700** down to **0 across all 3,194 VTDs** (`120/120` counties) on both the 2026 General and 2026 Primary maps.

---

## Final Verified Coverage Summary
* **Certified Countywide Results (`ky_2026_county_results.csv`)**: **120 / 120** counties (`2026_P` and `2026_G`).
* **Unified Master Panel (`ky_master_election_and_reg_2020_2026.csv`)**: **1,080** rows (`120` counties × `9` federal/statewide races, `0` null metrics).
* **Matched VTD Polygons (`ky_2026_precincts_merged_3089.parquet`)**: **2,606 / 3,194** true precinct polygons for `2026_G` and **2,781 / 3,194** true precinct polygons for `2026_P`, with **3,194 / 3,194** polygons rendered cleanly after countywide fallback fills.
