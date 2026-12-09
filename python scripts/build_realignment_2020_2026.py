#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 14:34:00 2026

@author: linuxlaptop
"""

import os
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
OUT_DIR = os.path.join(BASE_DIR, "output_csv")

OLD_CORR = os.path.join(OUT_DIR, "ky_realignment_vs_vote_swing_2020_2024.csv")
MASTER_2026 = os.path.join(OUT_DIR, "ky_master_election_and_reg_2020_2026.csv")
NEW_CORR = os.path.join(OUT_DIR, "ky_realignment_vs_vote_swing_2020_2026.csv")

df_corr = pd.read_csv(OLD_CORR)
df_corr["County_Key"] = df_corr["County_Name"].str.strip().str.upper()

df_m = pd.read_csv(MASTER_2026)
df_m["County_Key"] = df_m["County_Name"].str.strip().str.upper()

sen26 = (
    df_m[df_m["race_code"] == "2026_SEN"]
    .set_index("County_Key")[["vote_margin_rep_minus_dem", "turnout_pct"]]
    .rename(
        columns={
            "vote_margin_rep_minus_dem": "sen26_margin",
            "turnout_pct": "turnout_2026",
        }
    )
)
house26 = (
    df_m[df_m["race_code"] == "2026_HOUSE"]
    .set_index("County_Key")[["vote_margin_rep_minus_dem"]]
    .rename(columns={"vote_margin_rep_minus_dem": "house26_margin"})
)

merged = df_corr.join(sen26, on="County_Key").join(house26, on="County_Key")
merged["pres24_to_sen26_swing"] = (
    merged["sen26_margin"] - merged["pres24_margin"]
).round(2)
merged = merged.drop(columns=["County_Key"])

merged.to_csv(NEW_CORR, index=False)
print(
    f"Saved {NEW_CORR} ({len(merged)} rows, {len(merged.columns)} columns)"
)
print(
    merged[[
        "County_Name",
        "pres24_margin",
        "sen26_margin",
        "house26_margin",
        "pres24_to_sen26_swing",
        "turnout_2026",
    ]].head(5)
)
