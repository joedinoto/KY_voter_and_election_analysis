#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 15:02:54 2026

@author: linuxlaptop
"""

import os
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

# Resolve parent project root automatically from /python_scripts
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

MASTER_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_master_election_and_reg_2020_2024.csv"
)
PARQUET_PATH = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
MAPS_DIR = os.path.join(BASE_DIR, "maps")
os.makedirs(MAPS_DIR, exist_ok=True)

# 1. Load your local EPSG:3089 GeoParquet file and master election/registration CSV
gdf_ky = gpd.read_parquet(PARQUET_PATH)
gdf_ky["fips"] = gdf_ky["fips"].astype(str).str.strip()

df = pd.read_csv(MASTER_CSV)
df["fips"] = (21000 + (df["County_Code"] * 2 - 1)).astype(str)


def plot_ky_choropleth(
    race_code, metric_col, title, legend_label, cmap, vmin, vmax, filename
):
  sub = df[df["race_code"] == race_code].copy()
  merged_geo = gdf_ky.merge(sub, on="fips", how="left")

  fig, ax = plt.subplots(1, 1, figsize=(14, 7), dpi=300)
  merged_geo.plot(
      column=metric_col,
      ax=ax,
      cmap=cmap,
      vmin=vmin,
      vmax=vmax,
      edgecolor="#333333",
      linewidth=0.4,
      legend=True,
      legend_kwds={
          "label": legend_label,
          "orientation": "horizontal",
          "shrink": 0.55,
          "pad": 0.03,
      },
  )

  ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
  ax.set_axis_off()
  plt.tight_layout()

  out_path = os.path.join(MAPS_DIR, filename)
  plt.savefig(out_path, dpi=300, bbox_inches="tight")
  plt.close(fig)
  print(f"Saved map -> {out_path}")


# 1. 2024 Presidential Vote Margin (Rep % - Dem %)
plot_ky_choropleth(
    race_code="2024_PRES",
    metric_col="vote_margin_rep_minus_dem",
    title="Kentucky 2024 Presidential Margin by County (Rep % - Dem %)",
    legend_label="Partisan Margin (Percentage Points)",
    cmap="RdBu_r",
    vmin=-75,
    vmax=75,
    filename="2024_pres_margin_3089.png",
)

# 2. 2024 Presidential Overperformance vs. Party Registration Margin
plot_ky_choropleth(
    race_code="2024_PRES",
    metric_col="rep_overperformance_vs_reg",
    title=(
        "2024 Presidential Margin Minus Party Registration Margin (Ticket"
        " Splitting)"
    ),
    legend_label="Republican Vote Overperformance vs. Registration (Pts)",
    cmap="PuOr",
    vmin=-20,
    vmax=85,
    filename="2024_pres_vs_reg_gap_3089.png",
)

# 3. 2023 Governor Vote Margin (Rep % - Dem %)
plot_ky_choropleth(
    race_code="2023_GOV",
    metric_col="vote_margin_rep_minus_dem",
    title="Kentucky 2023 Governor Margin by County (Rep % - Dem %)",
    legend_label="Partisan Margin (Percentage Points)",
    cmap="RdBu_r",
    vmin=-75,
    vmax=75,
    filename="2023_gov_margin_3089.png",
)

# 4. 2024 General Election Turnout Rate (% of Registered Voters)
plot_ky_choropleth(
    race_code="2024_PRES",
    metric_col="turnout_pct",
    title="Kentucky 2024 General Election Turnout (% of Registered Voters)",
    legend_label="Turnout Rate (%)",
    cmap="YlGnBu",
    vmin=40,
    vmax=75,
    filename="2024_turnout_3089.png",
)