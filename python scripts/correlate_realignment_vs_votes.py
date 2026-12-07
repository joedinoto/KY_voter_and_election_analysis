#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 15:12:13 2026

@author: linuxlaptop
"""

import os
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

SHIFT_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_reg_shift_2017_2026.csv"
)
MASTER_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_master_election_and_reg_2020_2024.csv"
)
PARQUET_PATH = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_CORR_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_realignment_vs_vote_swing_2020_2024.csv"
)
MAPS_DIR = os.path.join(BASE_DIR, "maps")

# 1. Load registration shift (2017-2026) and master election table (2020-2024)
shift = pd.read_csv(SHIFT_CSV)
master = pd.read_csv(MASTER_CSV)

pres20 = master[master["race_code"] == "2020_PRES"].set_index("County_Code")
pres24 = master[master["race_code"] == "2024_PRES"].set_index("County_Code")
gov23 = master[master["race_code"] == "2023_GOV"].set_index("County_Code")

# 2. Build county comparison table
comp = shift.set_index("County_Code").copy()
comp["pres20_margin"] = pres20["vote_margin_rep_minus_dem"]
comp["pres24_margin"] = pres24["vote_margin_rep_minus_dem"]
comp["pres_swing_20_to_24"] = (
    comp["pres24_margin"] - comp["pres20_margin"]
).round(2)
comp["gov23_margin"] = gov23["vote_margin_rep_minus_dem"]
comp["gov23_vs_pres24_split"] = (
    comp["pres24_margin"] - comp["gov23_margin"]
).round(2)
comp["turnout_2024"] = pres24["turnout_pct"]

comp.reset_index().to_csv(OUT_CORR_CSV, index=False)

# Print correlation summary
corr_val = comp["margin_shift_toward_rep"].corr(comp["pres_swing_20_to_24"])
print(
    f"Correlation (2017-2026 Reg Shift vs. 2020-2024 Pres Swing): r ="
    f" {corr_val:.3f}"
)

print("\nTop 10 Counties by 2020-to-2024 Presidential Swing Toward Rep:")
print(
    comp.sort_values("pres_swing_20_to_24", ascending=False)[
        [
            "County_Name",
            "margin_shift_toward_rep",
            "pres20_margin",
            "pres24_margin",
            "pres_swing_20_to_24",
            "gov23_vs_pres24_split",
        ]
    ]
    .head(10)
    .to_string(index=False)
)

print("\nTop 10 Ticket-Splitting Counties (2024 Pres Margin Minus 2023 Gov Margin):")
print(
    comp.sort_values("gov23_vs_pres24_split", ascending=False)[
        [
            "County_Name",
            "gov23_margin",
            "pres24_margin",
            "gov23_vs_pres24_split",
            "margin_end",
        ]
    ]
    .head(10)
    .to_string(index=False)
)

# 3. Generate Scatter Plot: Registration Realignment vs. Actual Vote Swing
fig, ax = plt.subplots(figsize=(10, 7), dpi=300)
ax.scatter(
    comp["margin_shift_toward_rep"],
    comp["pres_swing_20_to_24"],
    alpha=0.75,
    color="#b2182b",
    edgecolors="black",
    linewidth=0.5,
    s=55,
)
ax.axhline(0, color="gray", linestyle="--", linewidth=1)
ax.axvline(0, color="gray", linestyle="--", linewidth=1)

# Annotate notable outlier counties
for _, row in comp.iterrows():
  if (
      row["margin_shift_toward_rep"] > 54
      or row["pres_swing_20_to_24"] > 7.5
      or row["pres_swing_20_to_24"] < 0
  ):
    ax.annotate(
        row["County_Name"].title(),
        (row["margin_shift_toward_rep"], row["pres_swing_20_to_24"]),
        fontsize=8,
        xytext=(4, 4),
        textcoords="offset points",
    )

ax.set_title(
    "KY Counties: 2017–2026 Registration Shift vs. 2020–2024 Presidential Swing",
    fontsize=13,
    fontweight="bold",
)
ax.set_xlabel("2017–2026 Registration Margin Shift Toward Rep (Percentage Points)")
ax.set_ylabel("2020–2024 Presidential Margin Shift Toward Rep (Percentage Points)")
ax.grid(True, alpha=0.3)
plt.tight_layout()

scatter_out = os.path.join(MAPS_DIR, "ky_reg_shift_vs_pres_swing_scatter.png")
plt.savefig(scatter_out, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"\nSaved scatter plot -> {scatter_out}")