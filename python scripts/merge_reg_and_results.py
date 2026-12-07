#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 15:01:03 2026

@author: linuxlaptop
"""

import os
import pandas as pd

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data"
REG_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_voter_registration_clean_120_counties.csv"
)
RES_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_statewide_results_2020_2024.csv"
)
OUT_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_master_election_and_reg_2020_2024.csv"
)

# 1. Load your existing clean registration table
reg = pd.read_csv(REG_CSV)
reg["county_join"] = reg["County_Name"].str.strip().str.upper()
reg["year"] = reg["Year_Month"].str.slice(0, 4).astype(int)

# Keep November general election snapshots for 2020, 2022, 2023, and 2024
nov_snapshots = reg[
    reg["Year_Month"].isin(["2020-11", "2022-11", "2023-11", "2024-11"])
].copy()

# Prefer Is_Election_Snapshot == True if multiple November snapshots exist
nov_snapshots.sort_values(
    by=["year", "county_join", "Is_Election_Snapshot", "Report_Date"],
    ascending=[True, True, False, False],
    inplace=True,
)
nov_snapshots = nov_snapshots.drop_duplicates(
    subset=["year", "county_join"], keep="first"
)

# Calculate registration percentages and partisan advantage
nov_snapshots["reg_dem_pct"] = (
    nov_snapshots["Dem"] / nov_snapshots["Registered"] * 100
).round(2)
nov_snapshots["reg_rep_pct"] = (
    nov_snapshots["Rep"] / nov_snapshots["Registered"] * 100
).round(2)
nov_snapshots["reg_margin_rep_minus_dem"] = (
    nov_snapshots["reg_rep_pct"] - nov_snapshots["reg_dem_pct"]
).round(2)

# 2. Load parsed election results from output_csv
res = pd.read_csv(RES_CSV)
res["county_join"] = res["county"].str.strip().str.upper()

# Fix the 2023 Secretary of State label artifact
res["office"] = res["office"].replace(
    {"November 7, 2023": "Secretary of State"}
)

# Filter to major top-of-ticket statewide races
top_races = {
    (2020, "President and Vice President of the United States"): "2020_PRES",
    (2020, "United States Senator"): "2020_SEN",
    (2022, "United States Senator"): "2022_SEN",
    (2023, "Governor"): "2023_GOV",
    (2023, "Secretary of State"): "2023_SOS",
    (2023, "Attorney General"): "2023_AG",
    (2024, "President and Vice President of the United States"): "2024_PRES",
}

res["race_code"] = res.apply(
    lambda r: top_races.get((r["year"], r["office"])), axis=1
)
top_res = res[res["race_code"].notna()].copy()

# Aggregate votes by year, county, race, and party
race_totals = (
    top_res.groupby(["year", "county_join", "race_code"])["votes"]
    .sum()
    .rename("total_votes_cast")
)
party_votes = (
    top_res[top_res["party"].isin(["REP", "DEM"])]
    .groupby(["year", "county_join", "race_code", "party"])["votes"]
    .sum()
    .unstack(fill_value=0)
)

race_summary = party_votes.join(race_totals).reset_index()
race_summary["vote_dem_pct"] = (
    race_summary["DEM"] / race_summary["total_votes_cast"] * 100
).round(2)
race_summary["vote_rep_pct"] = (
    race_summary["REP"] / race_summary["total_votes_cast"] * 100
).round(2)
race_summary["vote_margin_rep_minus_dem"] = (
    race_summary["vote_rep_pct"] - race_summary["vote_dem_pct"]
).round(2)

# 3. Merge election results with the matching November voter registration snapshot
merged = pd.merge(
    race_summary,
    nov_snapshots,
    on=["year", "county_join"],
    how="left",
)

# Calculate county turnout and ticket-splitting metrics
merged["turnout_pct"] = (
    merged["total_votes_cast"] / merged["Registered"] * 100
).round(2)
merged["rep_overperformance_vs_reg"] = (
    merged["vote_margin_rep_minus_dem"] - merged["reg_margin_rep_minus_dem"]
).round(2)

# Clean up helper column and save
merged.drop(columns=["county_join"], inplace=True)
merged.to_csv(OUT_CSV, index=False)

print(f"Saved merged master dataset to:\n{OUT_CSV}")
print(
    f"Total rows: {len(merged)} ({merged['race_code'].nunique()} races x 120"
    " counties)"
)
print(f"Missing registration matches: {merged['Registered'].isna().sum()}")
print("\nSample cross-referenced rows (2024 Presidential vs. Registration):")
sample_cols = [
    "race_code",
    "County_Code",
    "County_Name",
    "Registered",
    "reg_dem_pct",
    "reg_rep_pct",
    "vote_dem_pct",
    "vote_rep_pct",
    "turnout_pct",
    "rep_overperformance_vs_reg",
]
print(
    merged[merged["race_code"] == "2024_PRES"][sample_cols]
    .head(8)
    .to_string(index=False)
)