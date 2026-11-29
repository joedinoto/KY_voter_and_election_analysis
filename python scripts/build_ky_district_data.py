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

MONTH_MAP = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}

def parse_file_metadata(filename):
    stem = Path(filename).stem
    low = stem.lower()
    is_election = ("primary" in low) or ("general" in low)

    # First check for YYYY-MM or YYYY-MM-DD prefix (e.g., 2017-02-15_voterstats...)
    ymd_match = re.search(r"(20\d{2})[-_](0[1-9]|1[0-2])(?:[-_](\d{2}))?", stem)
    if ymd_match:
        y, m, d = ymd_match.groups()
        day = d if d else "01"
        return f"{y}-{m}-{day}", f"{y}-{m}", is_election

    # Otherwise extract 4-digit year and spelled-out/abbreviated month name
    year_match = re.search(r"(20\d{2})", stem)
    year = year_match.group(1) if year_match else "0000"

    month = "00"
    for m_name, m_num in MONTH_MAP.items():
        if re.search(rf"\b{m_name}\b", low):
            month = m_num
            break

    return f"{year}-{month}-01", f"{year}-{month}", is_election

def parse_district_sheet(xls_path, sheet_name):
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

    # First column holds labels like '1 Congressional District', '001 House District', 'Statewide totals'
    dist_col = next(iter(df.columns))
    df = df.dropna(subset=[dist_col]).copy()
    df[dist_col] = df[dist_col].astype(str).str.strip()

    # Keep only rows that start with a district number (excludes 'Statewide totals' & blank footers)
    df = df[df[dist_col].str.match(r"^\d+\s+", na=False)].copy()
    df["District_Num"] = df[dist_col].str.extract(r"^(\d+)")[0].astype(int)
    df["District_Label"] = df[dist_col]

    meta_cols = {dist_col, "District_Num", "District_Label"}
    keep_cols = ["District_Num", "District_Label"]

    for col in df.columns:
        if col not in meta_cols and col != "nan" and not col.lower().startswith("unnamed"):
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "", regex=False),
                errors="coerce"
            ).fillna(0)
            keep_cols.append(col)

    return df[keep_cols]

# 2. Parse all 126 workbooks
collections = {"Congressional": [], "Senate": [], "House": []}

for fpath in excel_files:
    report_date, year_month, is_election = parse_file_metadata(fpath.name)
    if year_month.endswith("-00"):
        print(f"Warning: Could not parse month from {fpath.name}")
        continue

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
            sub_df = parse_district_sheet(fpath, sname)
            if not sub_df.empty:
                sub_df.insert(0, "Source_File", fpath.name)
                sub_df.insert(0, "Is_Election_Snapshot", is_election)
                sub_df.insert(0, "Year_Month", year_month)
                sub_df.insert(0, "Report_Date", report_date)
                collections[target_key].append(sub_df)

# 3. Save master CSVs spanning 2017–2026
for level, frames in collections.items():
    master = pd.concat(frames, ignore_index=True)
    party_cols = ["Dem", "Rep", "Other", "Ind", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
    for pcol in party_cols:
        if pcol in master.columns:
            master[pcol] = master[pcol].fillna(0)

    out_path = csv_dir / f"ky_{level.lower()}_districts_2017_2026.csv"
    master.to_csv(out_path, index=False)
    print(f"Saved {level:<14} ({len(master):,} rows | {master['Year_Month'].min()} to {master['Year_Month'].max()}) -> {out_path}")
