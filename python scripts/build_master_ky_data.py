#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 10:57:34 2026

@author: linuxlaptop
"""
import os
import re
import pandas as pd

DATA_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/data"
OUTPUT_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_by_county_2017_2026.csv"

files = sorted([f for f in os.listdir(DATA_DIR) if f.lower().endswith((".xls", ".xlsx"))])

all_frames = []

for filename in files:
    path = os.path.join(DATA_DIR, filename)
    
    # Extract the YYYY-MM or YYYY-MM-DD prefix we added earlier
    date_match = re.match(r"^(\d{4}-\d{2}(?:-\d{2})?)_(.*)\.xls", filename, re.IGNORECASE)
    if not date_match:
        print(f"Skipping unrecognized filename format: {filename}")
        continue
        
    report_date = date_match.group(1)
    original_name = date_match.group(2)
    is_election_snapshot = bool(re.search(r"primary|general", original_name, re.IGNORECASE))

    try:
        df = pd.read_excel(path, sheet_name="By County")
    except Exception as e:
        print(f"Error reading {filename}: {e}")
        continue

    # Clean column names (strip extra whitespace)
    df.columns = [str(c).strip() for c in df.columns]

    # Drop empty spacer rows and any statewide 'Total' summary rows at the bottom
    df = df.dropna(subset=["County"]).copy()
    df["County"] = df["County"].astype(str).str.strip()
    df = df[~df["County"].str.lower().str.startswith("total")]

    # Split '001  ADAIR' into County_Code ('001') and County_Name ('ADAIR')
    extracted = df["County"].str.extract(r"^(?P<County_Code>\d{3})\s+(?P<County_Name>.*)$")
    df["County_Code"] = extracted["County_Code"]
    df["County_Name"] = extracted["County_Name"].str.strip()

    # Add metadata columns
    df["Report_Date"] = report_date
    df["Year_Month"] = report_date[:7]
    df["Is_Election_Snapshot"] = is_election_snapshot
    df["Source_File"] = filename

    all_frames.append(df)

# Combine all 126 files; missing columns in older years automatically become NaN
master_df = pd.concat(all_frames, ignore_index=True)

# Reorder metadata columns to the front
meta_cols = ["Report_Date", "Year_Month", "Is_Election_Snapshot", "County_Code", "County_Name", "Source_File"]
other_cols = [c for c in master_df.columns if c not in meta_cols and c != "County"]
master_df = master_df[meta_cols + other_cols]

# Save to CSV
master_df.to_csv(OUTPUT_CSV, index=False)

print(f"Successfully merged {len(all_frames)} files!")
print(f"Total rows: {len(master_df):,} (Expected: ~120 counties x {len(all_frames)} files = {120 * len(all_frames):,})")
print(f"Columns ({len(master_df.columns)}): {list(master_df.columns)}")
print(f"Saved master file to: {OUTPUT_CSV}")
