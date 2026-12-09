#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 11:52:44 2026

@author: linuxlaptop
"""

import os
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(BASE_DIR, "output_csv")

MASTER_2024_PATH = os.path.join(
    OUT_DIR, "ky_master_election_and_reg_2020_2024.csv"
)
RES_2026_PATH = os.path.join(OUT_DIR, "ky_2026_county_results.csv")
REG_PATH = os.path.join(OUT_DIR, "ky_voter_registration_clean_120_counties.csv")
MASTER_2026_PATH = os.path.join(
    OUT_DIR, "ky_master_election_and_reg_2020_2026.csv"
)

# 1. Load existing 2020-2024 master table
df_master = pd.read_csv(MASTER_2024_PATH)

# 2. Load 2026 General county results (filter out stray blank-party primary bleed-over rows)
df_2026 = pd.read_csv(RES_2026_PATH)
df_2026_g = df_2026[
    (df_2026["election"] == "2026_G") & (df_2026["party"].fillna("") != "")
].copy()
df_2026_g["County_Name"] = df_2026_g["county"].str.strip().str.upper()

# 3. Load November General 2026 registration snapshot
df_reg = pd.read_csv(REG_PATH)
reg_2026_11 = df_reg[
    df_reg["Source_File"] == "2026-11_voterstats-November General 2026.xls"
].copy()
reg_2026_11["County_Name"] = reg_2026_11["County_Name"].str.strip().str.upper()

assert (
    len(reg_2026_11) == 120
), f"Expected 120 counties in 2026-11 registration, found {len(reg_2026_11)}"


def build_2026_race_block(office_regex, race_code):
  sub = df_2026_g[
      df_2026_g["office"].str.contains(office_regex, case=False, na=False)
  ].copy()

  # Sum DEM, REP, and all ballot lines per county
  dem = (
      sub[sub["party"] == "DEM"]
      .groupby("County_Name")["total_votes"]
      .sum()
      .rename("DEM")
  )
  rep = (
      sub[sub["party"] == "REP"]
      .groupby("County_Name")["total_votes"]
      .sum()
      .rename("REP")
  )
  tot = (
      sub.groupby("County_Name")["total_votes"]
      .sum()
      .rename("total_votes_cast")
  )

  votes = pd.concat([dem, rep, tot], axis=1).fillna(0).astype(int).reset_index()
  merged = pd.merge(votes, reg_2026_11, on="County_Name", how="right")

  merged["year"] = 2026
  merged["race_code"] = race_code
  merged["DEM"] = merged["DEM"].fillna(0).astype(int)
  merged["REP"] = merged["REP"].fillna(0).astype(int)
  merged["total_votes_cast"] = (
      merged["total_votes_cast"].fillna(0).astype(int)
  )

  # Derived vote and registration metrics (matching 2020-2024 schema)
  merged["vote_dem_pct"] = (
      merged["DEM"] / merged["total_votes_cast"] * 100
  ).round(2)
  merged["vote_rep_pct"] = (
      merged["REP"] / merged["total_votes_cast"] * 100
  ).round(2)
  merged["vote_margin_rep_minus_dem"] = (
      merged["vote_rep_pct"] - merged["vote_dem_pct"]
  ).round(2)

  merged["reg_dem_pct"] = (merged["Dem"] / merged["Registered"] * 100).round(2)
  merged["reg_rep_pct"] = (merged["Rep"] / merged["Registered"] * 100).round(2)
  merged["reg_margin_rep_minus_dem"] = (
      merged["reg_rep_pct"] - merged["reg_dem_pct"]
  ).round(2)

  merged["turnout_pct"] = (
      merged["total_votes_cast"] / merged["Registered"] * 100
  ).round(2)
  merged["rep_overperformance_vs_reg"] = (
      merged["vote_margin_rep_minus_dem"] - merged["reg_margin_rep_minus_dem"]
  ).round(2)

  # Align column order with df_master
  return merged[df_master.columns]


df_2026_sen = build_2026_race_block(r"UNITED STATES SENATOR", "2026_SEN")
df_2026_house = build_2026_race_block(
    r"CONGRESS", "2026_HOUSE"
)

df_combined = pd.concat(
    [df_master, df_2026_sen, df_2026_house], ignore_index=True
)
df_combined = df_combined.sort_values(
    ["County_Code", "year", "race_code"]
).reset_index(drop=True)
df_combined.to_csv(MASTER_2026_PATH, index=False)

print(f"Saved unified 2020-2026 master dataset -> {MASTER_2026_PATH}")
print(f"Total rows: {len(df_combined):,} | Columns: {len(df_combined.columns)}")
print("\nRow count by race_code:")
print(
    df_combined.groupby(["year", "race_code"])[
        ["DEM", "REP", "total_votes_cast"]
    ].agg({"DEM": "sum", "REP": "sum", "total_votes_cast": "count"})
)
