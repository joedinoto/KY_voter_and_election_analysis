#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 15:09:30 2026

@author: linuxlaptop
"""

import os
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

# Resolve parent project root automatically from /python_scripts
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

REG_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_voter_registration_clean_120_counties.csv"
)
PARQUET_PATH = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_SHIFT_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_reg_shift_2017_2026.csv"
)
MAPS_DIR = os.path.join(BASE_DIR, "maps")
os.makedirs(MAPS_DIR, exist_ok=True)

# 1. Load your clean 2017-2026 monthly registration table
reg = pd.read_csv(REG_CSV)
reg["fips"] = (21000 + (reg["County_Code"] * 2 - 1)).astype(str)

# Compute party shares for every monthly snapshot
reg["dem_pct"] = reg["Dem"] / reg["Registered"] * 100
reg["rep_pct"] = reg["Rep"] / reg["Registered"] * 100
reg["other_ind_pct"] = (
    (reg["Registered"] - reg["Dem"] - reg["Rep"]) / reg["Registered"] * 100
)
reg["margin_rep_minus_dem"] = reg["rep_pct"] - reg["dem_pct"]

# 2. Identify earliest and latest snapshots in your dataset
start_ym = reg["Year_Month"].min()
end_ym = reg["Year_Month"].max()

df_start = (
    reg[reg["Year_Month"] == start_ym]
    .drop_duplicates(subset=["County_Code"])
    .set_index("County_Code")
)
df_end = (
    reg[reg["Year_Month"] == end_ym]
    .drop_duplicates(subset=["County_Code"])
    .set_index("County_Code")
)

# 3. Build county-level shift table (2017 vs. 2026)
shift = pd.DataFrame({
    "County_Code": df_end.index,
    "fips": df_end["fips"],
    "County_Name": df_end["County_Name"],
    "reg_start": df_start["Registered"],
    "reg_end": df_end["Registered"],
    "reg_growth_pct": (
        (df_end["Registered"] - df_start["Registered"])
        / df_start["Registered"]
        * 100
    ).round(2),
    "dem_pct_start": df_start["dem_pct"].round(2),
    "dem_pct_end": df_end["dem_pct"].round(2),
    "dem_share_change": (df_end["dem_pct"] - df_start["dem_pct"]).round(2),
    "rep_pct_start": df_start["rep_pct"].round(2),
    "rep_pct_end": df_end["rep_pct"].round(2),
    "rep_share_change": (df_end["rep_pct"] - df_start["rep_pct"]).round(2),
    "other_share_change": (
        df_end["other_ind_pct"] - df_start["other_ind_pct"]
    ).round(2),
    "margin_start": df_start["margin_rep_minus_dem"].round(2),
    "margin_end": df_end["margin_rep_minus_dem"].round(2),
    "margin_shift_toward_rep": (
        df_end["margin_rep_minus_dem"] - df_start["margin_rep_minus_dem"]
    ).round(2),
}).reset_index(drop=True)

shift.to_csv(OUT_SHIFT_CSV, index=False)

# Print console summary
print(f"=== STATEWIDE REGISTRATION TOTALS ({start_ym} vs. {end_ym}) ===")
for label, sub in [(start_ym, df_start), (end_ym, df_end)]:
  tot = sub["Registered"].sum()
  dem = sub["Dem"].sum()
  rep = sub["Rep"].sum()
  oth = tot - dem - rep
  print(
      f"{label}: Total={tot:,} | Dem={dem:,} ({dem/tot*100:.2f}%) | "
      f"Rep={rep:,} ({rep/tot*100:.2f}%) | Other/Ind={oth:,} ({oth/tot*100:.2f}%)"
  )

print("\nTop 10 Counties by Margin Shift Toward Republican Registration:")
print(
    shift.sort_values("margin_shift_toward_rep", ascending=False)[
        [
            "County_Name",
            "margin_start",
            "margin_end",
            "margin_shift_toward_rep",
            "rep_share_change",
            "dem_share_change",
        ]
    ]
    .head(10)
    .to_string(index=False)
)

# 4. Plot Choropleth Map of Partisan Registration Shift (2017 to 2026)
gdf_ky = gpd.read_parquet(PARQUET_PATH)
gdf_ky["fips"] = gdf_ky["fips"].astype(str).str.strip()
merged_geo = gdf_ky.merge(shift, on="fips", how="left")

fig, axes = plt.subplots(2, 1, figsize=(14, 12), dpi=300)

# Top panel: Net Partisan Registration Shift (Percentage Points)
merged_geo.plot(
    column="margin_shift_toward_rep",
    ax=axes[0],
    cmap="YlOrRd",
    edgecolor="#333333",
    linewidth=0.4,
    legend=True,
    legend_kwds={
        "label": "Shift in (Rep % - Dem %) Registration Margin (Percentage Points)",
        "orientation": "horizontal",
        "shrink": 0.55,
        "pad": 0.02,
    },
)
axes[0].set_title(
    f"Kentucky Partisan Registration Shift by County ({start_ym} to {end_ym})",
    fontsize=14,
    fontweight="bold",
)
axes[0].set_axis_off()

# Bottom panel: Total Registered Voter Growth (%)
merged_geo.plot(
    column="reg_growth_pct",
    ax=axes[1],
    cmap="PuBuGn",
    edgecolor="#333333",
    linewidth=0.4,
    legend=True,
    legend_kwds={
        "label": "Total Registered Voter Change (%)",
        "orientation": "horizontal",
        "shrink": 0.55,
        "pad": 0.02,
    },
)
axes[1].set_title(
    f"Kentucky Total Voter Registration Growth by County ({start_ym} to {end_ym})",
    fontsize=14,
    fontweight="bold",
)
axes[1].set_axis_off()

plt.tight_layout()
map_out = os.path.join(MAPS_DIR, "ky_reg_shift_2017_2026_3089.png")
plt.savefig(map_out, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"\nSaved county shift map -> {map_out}")

# 5. Plot Statewide Monthly Time-Series Line Chart (2017-2026)
monthly = (
    reg.drop_duplicates(subset=["Year_Month", "County_Code"])
    .groupby("Year_Month")[["Dem", "Rep", "Registered"]]
    .sum()
    .reset_index()
)
monthly["Other_Ind"] = monthly["Registered"] - monthly["Dem"] - monthly["Rep"]
monthly["Dem_Pct"] = monthly["Dem"] / monthly["Registered"] * 100
monthly["Rep_Pct"] = monthly["Rep"] / monthly["Registered"] * 100
monthly["Other_Pct"] = monthly["Other_Ind"] / monthly["Registered"] * 100
monthly["Date"] = pd.to_datetime(monthly["Year_Month"] + "-01")

fig, ax = plt.subplots(figsize=(13, 6), dpi=300)
ax.plot(monthly["Date"], monthly["Dem_Pct"], label="Democratic %", color="#1f77b4", linewidth=2.2)
ax.plot(monthly["Date"], monthly["Rep_Pct"], label="Republican %", color="#d62728", linewidth=2.2)
ax.plot(monthly["Date"], monthly["Other_Pct"], label="Independent / Other %", color="#7f7f7f", linewidth=1.8, linestyle="--")

ax.set_title(
    f"Kentucky Statewide Party Registration Share ({start_ym} to {end_ym})",
    fontsize=14,
    fontweight="bold",
)
ax.set_ylabel("Share of Registered Voters (%)")
ax.grid(True, alpha=0.3)
ax.legend(frameon=True)
plt.tight_layout()

ts_out = os.path.join(MAPS_DIR, "ky_statewide_reg_timeseries_2017_2026.png")
plt.savefig(ts_out, dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Saved time-series chart -> {ts_out}")