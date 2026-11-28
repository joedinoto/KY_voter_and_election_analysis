#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:46:14 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
data_dir = base_dir / "data"
csv_dir = base_dir / "output_csv"
csv_dir.mkdir(parents=True, exist_ok=True)

excel_files = sorted(
    list(data_dir.glob("*.xls")) + list(data_dir.glob("*.xlsx"))
)
print(f"Found {len(excel_files)} Excel files in {data_dir}")

# Inspect sheet names from the first and last file to verify tab naming
first_sheets = pd.ExcelFile(excel_files[0]).sheet_names
last_sheets = pd.ExcelFile(excel_files[-1]).sheet_names
print(f"First file sheets ({excel_files[0].name}): {first_sheets}")
print(f"Last file sheets  ({excel_files[-1].name}): {last_sheets}\n")

# Helper to extract date & metadata from filename
MONTH_MAP = {
    "january": "01", "february": "02", "march": "03", "april": "04",
    "may": "05", "june": "06", "july": "07", "august": "08",
    "september": "09", "october": "10", "november": "11", "december": "12",
}

def parse_file_metadata(filename):
    stem = Path(filename).stem
    is_election = "primary" in stem.lower() or "general" in stem.lower()
    year_match = re.search(r"(20\d{2})", stem)
    year = year_match.group(1) if year_match else "0000"

    month = "00"
    for m_name, m_num in MONTH_MAP.items():
        if m_name in stem.lower():
            month = m_num
            break

    # Extract exact report date if present (e.g., 10_31_2026 or 10-31-2026)
    date_match = re.search(r"(\d{1,2})[_-](\d{1,2})[_-](20\d{2})", stem)
    if date_match:
        m, d, y = date_match.groups()
        report_date = f"{y}-{int(m):02d}-{int(d):02d}"
    else:
        report_date = f"{year}-{month}-01"

    return report_date, f"{year}-{month}", is_election

# Helper to clean a single district sheet
def parse_district_sheet(xls_path, sheet_name, level_label):
    raw = pd.read_excel(xls_path, sheet_name=sheet_name, header=None)

    # Locate the header row containing 'Dem' and 'Rep'
    header_idx = None
    for idx, row in raw.iterrows():
        row_strs = [str(v).strip().lower() for v in row.values]
        if "dem" in row_strs and "rep" in row_strs:
            header_idx = idx
            break

    if header_idx is None:
        return pd.DataFrame()

    df = raw.iloc[header_idx + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[header_idx].values]

    # Identify the district identifier column (first column)
    dist_col = df.columns[0]
    df = df.dropna(subset=[dist_col]).copy()
    df[dist_col] = df[dist_col].astype(str).str.strip()

    # Filter out 'Total', 'Statewide', or empty rows; keep rows containing a district number
    df = df[~df[dist_col].str.lower().str.contains("total|state|precinct|district", na=False) | df[dist_col].str.contains(r"\d", na=False)]
    df["District_Num"] = df[dist_col].str.extract(r"(\d+)").astype(float)
    df = df.dropna(subset=["District_Num"]).copy()
    df["District_Num"] = df["District_Num"].astype(int)
    df["District_Label"] = df[dist_col]

    # Convert numeric columns
    meta_cols = {dist_col, "District_Num", "District_Label"}
    for col in df.columns:
        if col not in meta_cols and not col.lower().startswith("unnamed"):
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "", regex=False),
                errors="coerce"
            ).fillna(0)

    # Drop any unnamed blank columns
    keep_cols = ["District_Num", "District_Label"] + [
        c for c in df.columns if c not in meta_cols and not c.lower().startswith("unnamed")
    ]
    return df[keep_cols]

# 2. Loop through all 126 files and collect Congressional, Senate, and House tables
collections = {"Congressional": [], "Senate": [], "House": []}

for fpath in excel_files:
    report_date, year_month, is_election = parse_file_metadata(fpath.name)
    xl = pd.ExcelFile(fpath)

    for sname in xl.sheet_names:
        s_low = sname.lower()
        target_key = None
        if "congress" in s_low:
            target_key = "Congressional"
        elif "senate" in s_low:
            target_key = "Senate"
        elif "house" in s_low:
            target_key = "House"

        if target_key:
            sub_df = parse_district_sheet(fpath, sname, target_key)
            if not sub_df.empty:
                sub_df.insert(0, "Source_File", fpath.name)
                sub_df.insert(0, "Is_Election_Snapshot", is_election)
                sub_df.insert(0, "Year_Month", year_month)
                sub_df.insert(0, "Report_Date", report_date)
                collections[target_key].append(sub_df)

# 3. Save clean master CSVs for each legislative level
saved_dfs = {}
for level, frames in collections.items():
    if not frames:
        print(f"Warning: No sheets matched for {level}")
        continue
    master = pd.concat(frames, ignore_index=True)

    # Fill minor party columns with 0 where absent in earlier years
    party_cols = ["Dem", "Rep", "Other", "Ind", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
    for pcol in party_cols:
        if pcol in master.columns:
            master[pcol] = master[pcol].fillna(0)

    out_path = csv_dir / f"ky_{level.lower()}_districts_2017_2026.csv"
    master.to_csv(out_path, index=False)
    saved_dfs[level] = master
    print(f"Saved {level:<14} master CSV ({len(master):,} rows) -> {out_path}")

# 4. Print October 2026 Congressional District Breakdown in Console
if "Congressional" in saved_dfs:
    cong = saved_dfs["Congressional"]
    oct_cong = (
        cong[cong["Year_Month"] == "2026-10"]
        .sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
        .drop_duplicates(subset=["District_Num"], keep="first")
        .sort_values("District_Num")
        .copy()
    )
    other_cols = [c for c in ["Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"] if c in oct_cong.columns]
    oct_cong["OTH"] = oct_cong[other_cols].sum(axis=1)
    oct_cong["Dem_%"] = (oct_cong["Dem"] / oct_cong["Registered"] * 100).round(2)
    oct_cong["Rep_%"] = (oct_cong["Rep"] / oct_cong["Registered"] * 100).round(2)
    oct_cong["OTH_%"] = (oct_cong["OTH"] / oct_cong["Registered"] * 100).round(2)
    oct_cong["Margin_(R-D)"] = (oct_cong["Rep_%"] - oct_cong["Dem_%"]).round(2)

    print("\n=== Kentucky Congressional Districts (October 2026) ===")
    print(oct_cong[["District_Num", "Registered", "Dem", "Rep", "OTH", "Dem_%", "Rep_%", "OTH_%", "Margin_(R-D)"]].to_string(index=False))
