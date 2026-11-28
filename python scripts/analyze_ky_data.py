#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:01:39 2026

@author: linuxlaptop
"""

import pandas as pd

CSV_PATH = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_by_county_2017_2026.csv"
CLEAN_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_clean_120_counties.csv"

df = pd.read_csv(CSV_PATH, dtype={"County_Code": str})

# 1. Inspect what those 126 extra rows were before dropping them
extra_rows = df[df["County_Code"].isna()]
print(f"Found {len(extra_rows)} non-county summary rows (dropping these)...")

# Keep only the 120 valid counties
df = df.dropna(subset=["County_Code"]).copy()

# 2. Fill missing minor-party counts (like 'KY Prty' before it existed) with 0
party_cols = ["Dem", "Rep", "Other", "Ind", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
df[party_cols] = df[party_cols].fillna(0)

# 3. Create a deduplicated monthly view (keep regular monthly reports over election snapshots, and take the latest date if a month had 2 reports)
monthly_df = (
    df.sort_values(["Year_Month", "Is_Election_Snapshot", "Report_Date"], ascending=[True, True, False])
      .drop_duplicates(subset=["Year_Month", "County_Code"], keep="first")
      .sort_values(["Year_Month", "County_Code"])
)

# Save the clean 120-county master file
df.to_csv(CLEAN_CSV, index=False)
print(f"Saved clean 120-county dataset ({len(df):,} rows) to: {CLEAN_CSV}\n")

# 4. Aggregate statewide totals by month and show every January snapshot (2017–2026)
statewide = monthly_df.groupby("Year_Month")[["Dem", "Rep", "Ind", "Other", "Registered"]].sum()
statewide["Dem_%"] = (statewide["Dem"] / statewide["Registered"] * 100).round(2)
statewide["Rep_%"] = (statewide["Rep"] / statewide["Registered"] * 100).round(2)
statewide["Ind_Other_%"] = ((statewide["Ind"] + statewide["Other"]) / statewide["Registered"] * 100).round(2)

print("=== Kentucky Statewide Voter Registration (February/January Snapshots, 2017–2026) ===")
snapshots = statewide[statewide.index.str.endswith("-01") | (statewide.index == "2017-02")]
print(snapshots.to_string())
