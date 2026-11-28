#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:03:09 2026

@author: linuxlaptop
"""

import pandas as pd

CLEAN_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_clean_120_counties.csv"

df = pd.read_csv(CLEAN_CSV, dtype={"County_Code": str})

# Deduplicate to one regular monthly snapshot per county per month
monthly_df = (
    df.sort_values(["Year_Month", "Is_Election_Snapshot", "Report_Date"], ascending=[True, True, False])
      .drop_duplicates(subset=["Year_Month", "County_Code"], keep="first")
      .sort_values(["Year_Month", "County_Code"])
)

# Every individual party/affiliation column in the dataset
all_parties = ["Dem", "Rep", "Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]

# Aggregate statewide totals by month
statewide = monthly_df.groupby("Year_Month")[all_parties + ["Registered"]].sum()

# Verify that all individual party columns add up to 'Registered'
statewide["Check_Diff"] = statewide["Registered"] - statewide[all_parties].sum(axis=1)

# Show February/January snapshots from 2017 to 2026
snapshots = statewide[statewide.index.str.endswith("-01") | (statewide.index == "2017-02")]

print("=== Statewide Counts for Every Individual Party Column (2017–2026) ===")
print(snapshots.astype(int).to_string())

print("\n=== Percentage Share of Total Registered Voters (%) ===")
pct_df = snapshots[all_parties].div(snapshots["Registered"], axis=0) * 100
print(pct_df.round(3).to_string())
