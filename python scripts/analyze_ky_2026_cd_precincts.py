#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Dec 10 07:33:29 2026

@author: linuxlaptop
"""

import os
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet"
)
CD_PARQUET = os.path.join(BASE_DIR, "shapefiles", "ky_cd_500k_3089.parquet")
COUNTY_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_2026_cd_precinct_summary.csv"
)
OUT_PNG = os.path.join(
    BASE_DIR, "output_png", "ky_2026g_cd_precinct_grid.png"
)

# 1. Load VTDs and Congressional Districts in EPSG:3089
vtd = gpd.read_parquet(VTD_PARQUET)
cd = gpd.read_parquet(CD_PARQUET)
counties = gpd.read_parquet(COUNTY_PARQUET)

# Identify the district number column in ky_cd_500k_3089.parquet
cd_col = [c for c in cd.columns if "CD" in c.upper() or "DIST" in c.upper() or "NAM" in c.upper()][0]
cd["CD_Num"] = cd[cd_col].astype(str).str.extract(r"(\d+)")[0].astype(int)
cd["CD_Label"] = cd["CD_Num"].apply(lambda d: f"KY-0{d}")

# Spatial join using representative points so border precincts map 1-to-1
vtd_pts = vtd[["PrecinctID", "geometry"]].copy()
vtd_pts["geometry"] = vtd_pts.representative_point()
joined = gpd.sjoin(vtd_pts, cd[["CD_Num", "CD_Label", "geometry"]], how="left", predicate="within")
vtd = vtd.merge(joined[["PrecinctID", "CD_Num", "CD_Label"]], on="PrecinctID", how="left")

# Ticket-splitting metric: positive = House R ran ahead of Senate R
vtd["house_minus_sen_margin"] = (
    vtd["house26_g_margin_filled"] - vtd["sen26_g_margin_filled"]
).round(2)

# Save updated VTD GeoParquet with CD_Label and ticket-splitting attached
vtd.to_parquet(VTD_PARQUET)

# 2. Build District-by-District Precinct Summary Table
summary_rows = []
for dist in sorted(vtd["CD_Label"].dropna().unique()):
  sub = vtd[vtd["CD_Label"] == dist]
  prec_sub = sub[sub["house26_g_tot"].fillna(0) > 0]

  h_rep = int(prec_sub["house26_g_rep"].sum())
  h_dem = int(prec_sub["house26_g_dem"].sum())
  h_tot = int(prec_sub["house26_g_tot"].sum())
  s_rep = int(prec_sub["sen26_g_rep"].sum())
  s_dem = int(prec_sub["sen26_g_dem"].sum())
  s_tot = int(prec_sub["sen26_g_tot"].sum())

  h_margin = round((h_rep - h_dem) / h_tot * 100, 2) if h_tot > 0 else 0.0
  s_margin = round((s_rep - s_dem) / s_tot * 100, 2) if s_tot > 0 else 0.0
  rep_won_vtds = int((sub["house26_g_margin_filled"] > 0).sum())
  dem_won_vtds = int((sub["house26_g_margin_filled"] < 0).sum())

  summary_rows.append({
      "District": dist,
      "Total_VTDs": len(sub),
      "Matched_Precinct_VTDs": len(prec_sub),
      "House_REP_Votes": h_rep,
      "House_DEM_Votes": h_dem,
      "House_Margin_Pct": h_margin,
      "Senate_Margin_Pct": s_margin,
      "House_vs_Sen_Split": round(h_margin - s_margin, 2),
      "VTDs_Won_REP": rep_won_vtds,
      "VTDs_Won_DEM": dem_won_vtds,
  })

df_sum = pd.DataFrame(summary_rows)
df_sum.to_csv(OUT_CSV, index=False)
print("=== 2026 U.S. HOUSE DISTRICT PRECINCT BREAKDOWN (KY-01 THROUGH KY-06) ===")
print(df_sum.to_string(index=False))
print(f"\nSaved district precinct summary -> {OUT_CSV}")

# 3. Render 2x3 6-Panel Congressional District Precinct Map (Blue -> Gold -> Red)
cmap_tricolor = mcolors.LinearSegmentedColormap.from_list(
    "blue_gold_red",
    ["#1e3a8a", "#2563eb", "#facc15", "#dc2626", "#7f1d1d"],
    N=256,
)
norm = mcolors.TwoSlopeNorm(vmin=-65, vcenter=0, vmax=65)

fig, axes = plt.subplots(2, 3, figsize=(18, 11), dpi=300)
axes = axes.flatten()

cd_titles = {
    "KY-01": "KY-01 (West / South-Central)",
    "KY-02": "KY-02 (Owensboro / Bowling Green)",
    "KY-03": "KY-03 (Louisville Metro)",
    "KY-04": "KY-04 (Northern KY / Ohio River)",
    "KY-05": "KY-05 (Eastern / Appalachian KY)",
    "KY-06": "KY-06 (Lexington / Central Bluegrass)",
}

for idx, dist in enumerate(["KY-01", "KY-02", "KY-03", "KY-04", "KY-05", "KY-06"]):
  ax = axes[idx]
  sub = vtd[vtd["CD_Label"] == dist]
  sub.plot(
      ax=ax,
      column="house26_g_margin_filled",
      cmap=cmap_tricolor,
      norm=norm,
      edgecolor="#334155",
      linewidth=0.12,
  )
  # Clip county boundaries to the district extent
  minx, miny, maxx, maxy = sub.total_bounds
  pad_x = (maxx - minx) * 0.04
  pad_y = (maxy - miny) * 0.04
  counties.boundary.plot(ax=ax, color="#0f172a", linewidth=0.5, alpha=0.75)
  cd[cd["CD_Label"] == dist].boundary.plot(ax=ax, color="#000000", linewidth=1.2)
  ax.set_xlim(minx - pad_x, maxx + pad_x)
  ax.set_ylim(miny - pad_y, maxy + pad_y)

  row = df_sum[df_sum["District"] == dist].iloc[0]
  ax.set_title(
      f"{cd_titles[dist]}\nHouse: {row['House_Margin_Pct']:+.2f}% | Sen: {row['Senate_Margin_Pct']:+.2f}% ({row['VTDs_Won_REP']}R / {row['VTDs_Won_DEM']}D VTDs)",
      fontsize=10.5,
      fontweight="bold",
      pad=6,
  )
  ax.axis("off")

sm = plt.cm.ScalarMappable(cmap=cmap_tricolor, norm=norm)
sm._A = []
cbar = fig.colorbar(sm, ax=axes, orientation="horizontal", fraction=0.03, pad=0.03, shrink=0.5)
cbar.set_label(
    "2026 U.S. House Precinct Margin: Republican − Democratic [%]  |  Gold = Competitive Toss-Up (~0%)",
    fontsize=11,
    fontweight="bold",
)

fig.suptitle(
    "Kentucky 2026 General Election — U.S. House Precinct Breakdown by Congressional District (KY-01 to KY-06)",
    fontsize=15,
    fontweight="bold",
    y=0.98,
)
plt.savefig(OUT_PNG, bbox_inches="tight", dpi=300)
plt.close(fig)
print(f"Saved 6-panel U.S. House district precinct map -> {OUT_PNG}")
