#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:01:23 2026

@author: linuxlaptop
"""

from pathlib import Path
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

turnout_csv_path = csv_dir / "ky_nov_2026_turnout_by_county.csv"
ky_geo_cache = geo_cache_dir / "ky_counties_500k_3089.parquet"
output_img_path = img_dir / "ky_county_voter_turnout_2026_11.png"

# 2. Load cached Kentucky geometry and completed 120-county turnout CSV
gdf_ky = gpd.read_parquet(ky_geo_cache)
gdf_ky["join_name"] = gdf_ky["NAME"].str.upper().str.strip()

df = pd.read_csv(turnout_csv_path, dtype=str)
# Restore underscores if LibreOffice Calc saved the CSV in UTF-7 ('+AF8-')
df.columns = [c.replace("+AF8-", "_").strip() for c in df.columns]

df["County_Display"] = df["County_Name"].str.upper().str.strip()
df["join_name"] = df["County_Display"]

# Clean numeric columns (handles commas if formatted in LibreOffice Calc)
df["Registered"] = pd.to_numeric(df["Registered"].str.replace(",", "", regex=False), errors="coerce")
df["Ballots_Cast"] = pd.to_numeric(df["Ballots_Cast"].str.replace(",", "", regex=False), errors="coerce")
df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100

map_df = gdf_ky.merge(df, on="join_name", how="left")
map_df["label_pt"] = map_df.geometry.representative_point()

# Verify all 120 counties have valid turnout data
missing_count = map_df["Turnout_Pct"].isna().sum()
print(f"Loaded {120 - missing_count} of 120 counties with valid turnout data.")

# 3. Build Bottom Summary Tables
# Table 1: Top 6 Highest-Turnout Counties
top6 = df.sort_values("Turnout_Pct", ascending=False).head(6)
tbl1_df = pd.DataFrame({
    "County": top6["County_Display"],
    "Registered": top6["Registered"].apply(lambda x: f"{int(x):,}"),
    "Ballots Cast": top6["Ballots_Cast"].apply(lambda x: f"{int(x):,}"),
    "Turnout": top6["Turnout_Pct"].apply(lambda x: f"{x:.1f}%"),
})

# Table 2: County Turnout Distribution by Tier (all 120 counties)
bins = (0, 35, 40, 45, 50, 100)
labels = ["Under 35.0%", "35.0% – 39.9%", "40.0% – 44.9%", "45.0% – 49.9%", "50.0% and Over"]
df["Tier"] = pd.cut(df["Turnout_Pct"], bins=bins, labels=labels, right=False)

tier_summary = (
    df.groupby("Tier", observed=False)
    .agg(
        Counties=("join_name", "count"),
        Registered=("Registered", "sum"),
        Ballots_Cast=("Ballots_Cast", "sum"),
    )
    .reindex(labels, fill_value=0)
)
tier_summary.loc["Statewide Total"] = [
    tier_summary["Counties"].sum(),
    tier_summary["Registered"].sum(),
    tier_summary["Ballots_Cast"].sum(),
]

# 4. Create 2-Row Figure (Top = Choropleth Map, Bottom = 2 Summary Tables)
fig = plt.figure(figsize=(16, 11.2), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[3.1, 1.1])

ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((1, 1)))

vmin = df["Turnout_Pct"].min()
vmax = df["Turnout_Pct"].max()
norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
cmap = plt.get_cmap("YlGnBu")

map_df.plot(
    column="Turnout_Pct",
    cmap=cmap,
    norm=norm,
    linewidth=0.5,
    edgecolor="#333333",
    ax=ax_map,
)

# Annotate turnout % inside each county
for pt, pct in zip(map_df["label_pt"], map_df["Turnout_Pct"]):
    col = "white" if pct > (vmin + (vmax - vmin) * 0.55) else "#111111"
    ax_map.annotate(
        text=f"{pct:.0f}%",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.2,
        fontweight="bold",
        color=col,
    )

# Horizontal colorbar in upper-left negative space
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm._A = []
cbar_ax = fig.add_axes([0.06, 0.76, 0.24, 0.022])
cbar = fig.colorbar(sm, cax=cbar_ax, orientation="horizontal")
cbar.set_label("Voter Turnout (% of Registered Voters)", fontsize=9.5, fontweight="bold")
cbar.ax.tick_params(labelsize=8.5)

statewide_pct = (df["Ballots_Cast"].sum() / df["Registered"].sum()) * 100
ax_map.set_title(
    f"Kentucky Voter Turnout by County: November 3, 2026 General Election\n"
    f"(All 120 Counties — Statewide Turnout: {statewide_pct:.2f}% | {int(df['Ballots_Cast'].sum()):,} Ballots Cast)",
    fontsize=15.5,
    fontweight="bold",
    pad=10,
)
ax_map.axis("off")

# --- Bottom Left Table: Top 6 Highest-Turnout Counties ---
ax_tbl1.axis("off")
ax_tbl1.set_title("Highest-Turnout Counties (November 2026)", fontsize=11.5, fontweight="bold", pad=6)
t1 = ax_tbl1.table(
    cellText=tbl1_df.values,
    colLabels=tbl1_df.columns.tolist(),
    loc="center",
    cellLoc="center",
)
t1.auto_set_font_size(False)
t1.set_fontsize(9.0)
t1.scale(1.0, 1.35)
for (r, c), cell in t1.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

# --- Bottom Right Table: Turnout Tier Breakdown ---
ax_tbl2.axis("off")
ax_tbl2.set_title("County Distribution by Turnout Tier (All 120 Counties)", fontsize=11.5, fontweight="bold", pad=6)
formatted_t2 = tier_summary.map(lambda x: f"{int(x):,}").values
t2 = ax_tbl2.table(
    cellText=formatted_t2,
    rowLabels=tier_summary.index.tolist(),
    colLabels=["Counties", "Registered", "Ballots Cast"],
    loc="center",
    cellLoc="right",
    rowLoc="left",
)
t2.auto_set_font_size(False)
t2.set_fontsize(9.0)
t2.scale(1.0, 1.25)
n_r, n_c = tier_summary.shape
for (r, c), cell in t2.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0 or c == -1:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == n_r:
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"Saved complete 120-county turnout map to: {output_img_path}")
plt.show()
