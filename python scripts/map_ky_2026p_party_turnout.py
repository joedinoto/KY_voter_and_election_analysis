#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:06:30 2026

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

merged_csv = csv_dir / "ky_2026p_county_party_turnout_merged.csv"
ky_geo_cache = geo_cache_dir / "ky_counties_500k_3089.parquet"
output_img_path = img_dir / "ky_2026p_party_turnout_maps.png"

# 2. Load data & cached Kentucky county geometry
df = pd.read_csv(merged_csv, dtype={"County_Code": str})
df["join_name"] = df["County_Name"].str.upper().str.strip()
df["Stronghold"] = df["leading_party"] + " " + df["tier"]

gdf_ky = gpd.read_parquet(ky_geo_cache)
gdf_ky["join_name"] = gdf_ky["NAME"].str.upper().str.strip()

map_df = gdf_ky.merge(df, on="join_name", how="left")
map_df["label_pt"] = map_df.geometry.representative_point()

# Print statewide party turnout & stronghold comparison in console
tot_dem_reg = df["Dem_Reg"].sum()
tot_dem_vote = df["Dem_Voted"].sum()
tot_rep_reg = df["Rep_Reg"].sum()
tot_rep_vote = df["Rep_Voted"].sum()
tot_oth_reg = df["Other_Reg"].sum()
tot_oth_vote = df["Other_Voted"].sum()

print("=== Statewide 2026 Primary Turnout by Registered Party ===")
print(f"Democratic:  {tot_dem_vote:,} / {tot_dem_reg:,} ({tot_dem_vote / tot_dem_reg * 100:.2f}%)")
print(f"Republican:  {tot_rep_vote:,} / {tot_rep_reg:,} ({tot_rep_vote / tot_rep_reg * 100:.2f}%)")
print(f"Other/Ind:   {tot_oth_vote:,} / {tot_oth_reg:,} ({tot_oth_vote / tot_oth_reg * 100:.2f}%)")

# 3. Build Bottom Summary Tables
# Table 1: Top 6 Highest Turnout Counties for DEM vs. REP
top_dem = df.sort_values("Dem_Pct", ascending=False).head(6).reset_index(drop=True)
top_rep = df.sort_values("Rep_Pct", ascending=False).head(6).reset_index(drop=True)

tbl1_rows = []
for i in range(6):
    tbl1_rows.append([
        f"{top_dem.loc[i, 'County_Name'].title()} ({top_dem.loc[i, 'Dem_Pct']:.1f}%)",
        f"{top_rep.loc[i, 'County_Name'].title()} ({top_rep.loc[i, 'Rep_Pct']:.1f}%)",
    ])

# Table 2: Turnout Rates Grouped by County Stronghold Type
stronghold_order = [
    "DEM Majority (≥50%)",
    "DEM Plurality (<50%)",
    "REP Plurality (<50%)",
    "REP Majority (≥50%)",
]
tbl2_rows = []
for sh in stronghold_order:
    sub = df[df["Stronghold"] == sh]
    if sub.empty:
        continue
    d_pct = (sub["Dem_Voted"].sum() / sub["Dem_Reg"].sum()) * 100
    r_pct = (sub["Rep_Voted"].sum() / sub["Rep_Reg"].sum()) * 100
    o_pct = (sub["Other_Voted"].sum() / sub["Other_Reg"].sum()) * 100
    tbl2_rows.append([
        sh,
        f"{len(sub)}",
        f"{d_pct:.1f}%",
        f"{r_pct:.1f}%",
        f"{o_pct:.1f}%",
        f"{r_pct - d_pct:+.1f} pts",
    ])

# 4. Create 3-Row Figure (Row 1 = DEM & REP Maps, Row 2 = Gap Map, Row 3 = 2 Tables)
fig = plt.figure(figsize=(16.5, 14.5), layout="constrained")
gs = fig.add_gridspec(nrows=3, ncols=2, height_ratios=[1.85, 2.35, 1.0])

ax_dem = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_rep = fig.add_subplot(gs.new_subplotspec((0, 1)))
ax_gap = fig.add_subplot(gs.new_subplotspec((1, 0), colspan=2))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((2, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((2, 1)))

# Shared 0%–55% scale so DEM and REP maps are directly comparable
vmax_party = max(df["Dem_Pct"].max(), df["Rep_Pct"].max())
norm_party = mcolors.Normalize(vmin=0, vmax=vmax_party)

# --- Top Left: Democratic Turnout Map ---
map_df.plot(column="Dem_Pct", cmap="Blues", norm=norm_party, linewidth=0.45, edgecolor="#333333", ax=ax_dem)
sm_d = plt.cm.ScalarMappable(cmap="Blues", norm=norm_party)
sm_d._A = []
cbar_d = fig.colorbar(sm_d, ax=ax_dem, orientation="horizontal", fraction=0.045, pad=0.02, shrink=0.75)
cbar_d.set_label("Democratic Turnout (% of Reg. DEM)", fontsize=9.0, fontweight="bold")
ax_dem.set_title(f"Democratic Primary Turnout (Statewide: {tot_dem_vote / tot_dem_reg * 100:.1f}%)", fontsize=12.5, fontweight="bold", pad=6)
ax_dem.axis("off")

# --- Top Right: Republican Turnout Map ---
map_df.plot(column="Rep_Pct", cmap="Reds", norm=norm_party, linewidth=0.45, edgecolor="#333333", ax=ax_rep)
sm_r = plt.cm.ScalarMappable(cmap="Reds", norm=norm_party)
sm_r._A = []
cbar_r = fig.colorbar(sm_r, ax=ax_rep, orientation="horizontal", fraction=0.045, pad=0.02, shrink=0.75)
cbar_r.set_label("Republican Turnout (% of Reg. REP)", fontsize=9.0, fontweight="bold")
ax_rep.set_title(f"Republican Primary Turnout (Statewide: {tot_rep_vote / tot_rep_reg * 100:.1f}%)", fontsize=12.5, fontweight="bold", pad=6)
ax_rep.axis("off")

# --- Middle Full-Width Map: Party Turnout Gap (REP % minus DEM %) ---
max_gap = max(abs(df["Rep_minus_Dem_Turnout_Gap"].min()), abs(df["Rep_minus_Dem_Turnout_Gap"].max()))
norm_gap = mcolors.TwoSlopeNorm(vmin=-max_gap, vcenter=0.0, vmax=max_gap)

map_df.plot(column="Rep_minus_Dem_Turnout_Gap", cmap="RdBu_r", norm=norm_gap, linewidth=0.5, edgecolor="#333333", ax=ax_gap)

for pt, gap in zip(map_df["label_pt"], map_df["Rep_minus_Dem_Turnout_Gap"]):
    col = "white" if abs(gap) > (max_gap * 0.55) else "#111111"
    sign = "+" if gap > 0 else ""
    ax_gap.annotate(
        text=f"{sign}{gap:.0f}",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.2,
        fontweight="bold",
        color=col,
    )

sm_g = plt.cm.ScalarMappable(cmap="RdBu_r", norm=norm_gap)
sm_g._A = []
cbar_g = fig.colorbar(sm_g, ax=ax_gap, orientation="horizontal", fraction=0.038, pad=0.02, shrink=0.55)
cbar_g.set_label("Turnout Rate Gap (REP % − DEM %):  ← Higher DEM Turnout  |  Higher REP Turnout →", fontsize=9.5, fontweight="bold")
ax_gap.set_title("Party Turnout Rate Gap by County (Republican Turnout % minus Democratic Turnout %)", fontsize=13.5, fontweight="bold", pad=8)
ax_gap.axis("off")

fig.suptitle(
    "Kentucky 2026 Primary Voter Turnout by Registered Party Across All 120 Counties",
    fontsize=16.5,
    fontweight="bold",
)

# --- Bottom Left Table: Top 6 Highest Turnout Counties per Party ---
ax_tbl1.axis("off")
ax_tbl1.set_title("Highest Primary Turnout Counties by Party", fontsize=11.5, fontweight="bold", pad=6)
t1 = ax_tbl1.table(
    cellText=tbl1_rows,
    colLabels=["Top Democratic Turnout Counties", "Top Republican Turnout Counties"],
    loc="center",
    cellLoc="center",
)
t1.auto_set_font_size(False)
t1.set_fontsize(9.2)
t1.scale(1.0, 1.38)
for (r, c), cell in t1.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

# --- Bottom Right Table: Party Turnout by County Stronghold Type ---
ax_tbl2.axis("off")
ax_tbl2.set_title("2026 Primary Turnout Rate by County Stronghold Type", fontsize=11.5, fontweight="bold", pad=6)
t2 = ax_tbl2.table(
    cellText=tbl2_rows,
    colLabels=["County Stronghold", "Counties", "DEM Turnout", "REP Turnout", "OTH Turnout", "Gap (R − D)"],
    loc="center",
    cellLoc="center",
)
t2.auto_set_font_size(False)
t2.set_fontsize(9.0)
t2.scale(1.0, 1.48)
for (r, c), cell in t2.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved 3-panel party turnout map + tables to: {output_img_path}")
plt.show()
