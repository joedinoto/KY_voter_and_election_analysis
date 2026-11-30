#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 18:16:50 2026

@author: linuxlaptop
"""
from pathlib import Path
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

vtd_zip = geo_cache_dir / "Ky_SBE_VTD_Boundaries_WM_-967129674520499103.zip"
woodford_cache = geo_cache_dir / "woodford_precincts_3089.parquet"
precinct_csv = csv_dir / "woodford_precincts_2017_vs_2026.csv"
out_img_path = img_dir / "woodford_precinct_partisan_maps_2026-10.png"

# 2. Extract & cache Woodford County VTD polygons in EPSG:3089
if woodford_cache.exists():
    gdf_wf = gpd.read_parquet(woodford_cache)
else:
    gdf_all = gpd.read_file(f"zip://{vtd_zip}")
    gdf_wf = gdf_all[gdf_all["CountyName"].str.upper().str.strip() == "WOODFORD"].copy()
    gdf_wf = gdf_wf.to_crs(epsg=3089)
    gdf_wf.to_parquet(woodford_cache)
    print(f"Cached {len(gdf_wf)} Woodford County precinct polygons -> {woodford_cache}")

gdf_wf["join_code"] = gdf_wf["PrecinctCo"].astype(str).str.upper().str.strip()

# 3. Load October 2026 Woodford County precinct registration data
p_df = pd.read_csv(precinct_csv)
p26 = p_df[p_df["Snapshot"] == "2026-10"].copy()
p26["join_code"] = p26["Precinct_Code"].astype(str).str.upper().str.strip()

# Classify Majority (>=50%) vs Plurality (<50%)
def classify_precinct(row):
    if row["pct_DEM"] >= 50.0:
        return "DEM Majority (≥50%)", "#08519c", "white", row["pct_DEM"]
    elif row["pct_REP"] >= 50.0:
        return "REP Majority (≥50%)", "#a50f15", "white", row["pct_REP"]
    elif row["pct_DEM"] > row["pct_REP"]:
        return "DEM Plurality (<50%)", "#6baed6", "#111111", row["pct_DEM"]
    else:
        return "REP Plurality (<50%)", "#fb6a4a", "#111111", row["pct_REP"]

classified = p26.apply(classify_precinct, axis=1)
p26["Status"] = [c[0] for c in classified]
p26["fill_color"] = [c[1] for c in classified]
p26["text_color"] = [c[2] for c in classified]
p26["leading_pct"] = [c[3] for c in classified]

map_wf = gdf_wf.merge(p26, on="join_code", how="left")
map_wf["label_pt"] = map_wf.geometry.representative_point()

matched = map_wf["Registered"].notna().sum()
print(f"Matched {matched} of {len(map_wf)} Woodford County precinct polygons with Oct 2026 registration data!")

# 4. Build 2-Row Figure (Top = 2 Precinct Maps, Bottom = Full Precinct Roster Table)
fig = plt.figure(figsize=(16.5, 13.8), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[2.35, 1.35])

ax_maj = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_gap = fig.add_subplot(gs.new_subplotspec((0, 1)))
ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0), colspan=2))

# --- Top Left: Majority vs Plurality Party by Precinct ---
map_wf["fill_color"] = map_wf["fill_color"].fillna("#dddddd")
map_wf.plot(color=map_wf["fill_color"], linewidth=0.85, edgecolor="#222222", ax=ax_maj)

for _, row in map_wf.iterrows():
    pt = row["label_pt"]
    code = row["join_code"]
    if pd.notna(row["leading_pct"]):
        lbl = f"{code}\n{row['leading_pct']:.0f}%"
        tcol = row["text_color"]
    else:
        lbl = code
        tcol = "#111111"
    ax_maj.annotate(
        text=lbl,
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=7.6,
        fontweight="bold",
        color=tcol,
    )

legend_patches = [
    mpatches.Patch(facecolor="#08519c", edgecolor="#222222", label="DEM Majority (≥50%)"),
    mpatches.Patch(facecolor="#6baed6", edgecolor="#222222", label="DEM Plurality (<50%)"),
    mpatches.Patch(facecolor="#fb6a4a", edgecolor="#222222", label="REP Plurality (<50%)"),
    mpatches.Patch(facecolor="#a50f15", edgecolor="#222222", label="REP Majority (≥50%)"),
]
ax_maj.legend(handles=legend_patches, loc="lower left", fontsize=8.8, frameon=True, title="Precinct Status", title_fontsize=9.2)
ax_maj.set_title("Woodford County Precincts: Majority vs. Plurality Party (Oct 2026)", fontsize=12.5, fontweight="bold", pad=8)
ax_maj.axis("off")

# --- Top Right: Partisan Registration Margin (REP % - DEM %) ---
max_m = max(abs(map_wf["Margin_R_minus_D"].min()), abs(map_wf["Margin_R_minus_D"].max()))
norm_m = mcolors.TwoSlopeNorm(vmin=-max_m, vcenter=0.0, vmax=max_m)

map_wf.plot(column="Margin_R_minus_D", cmap="RdBu_r", norm=norm_m, linewidth=0.85, edgecolor="#222222", ax=ax_gap)

for _, row in map_wf.iterrows():
    pt = row["label_pt"]
    code = row["join_code"]
    m = row["Margin_R_minus_D"]
    if pd.notna(m):
        tcol = "white" if abs(m) > (max_m * 0.55) else "#111111"
        lbl = f"{code}\n{m:+.0f}"
    else:
        tcol = "#111111"
        lbl = code
    ax_gap.annotate(
        text=lbl,
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=7.6,
        fontweight="bold",
        color=tcol,
    )

sm = plt.cm.ScalarMappable(cmap="RdBu_r", norm=norm_m)
sm._A = []
cbar = fig.colorbar(sm, ax=ax_gap, orientation="horizontal", fraction=0.042, pad=0.02, shrink=0.78)
cbar.set_label("Partisan Margin (REP % − DEM %):  ← DEM Lead  |  REP Lead →", fontsize=9.2, fontweight="bold")
ax_gap.set_title("Woodford County Precincts: Partisan Margin (REP % minus DEM %)", fontsize=12.5, fontweight="bold", pad=8)
ax_gap.axis("off")

fig.suptitle(
    "Woodford County, Kentucky: Precinct-Level Voter Registration Geography (October 2026)",
    fontsize=16.0,
    fontweight="bold",
)

# --- Bottom Panel: Complete Precinct Table Sorted by Margin ---
ax_tbl.axis("off")
ax_tbl.set_title("October 2026 Voter Registration by Woodford County Precinct (Sorted DEM-Strongest to REP-Strongest)", fontsize=11.5, fontweight="bold", pad=6)

tbl_df = map_wf.sort_values("Margin_R_minus_D", ascending=True).reset_index(drop=True)
tbl_rows = []
for _, r in tbl_df.iterrows():
    p_name = r["PrecinctNa"] if pd.notna(r["PrecinctNa"]) else r["join_code"]
    if pd.notna(r["Registered"]):
        tbl_rows.append([
            r["join_code"],
            p_name,
            f"{int(r['Registered']):,}",
            f"{r['pct_DEM']:.1f}%",
            f"{r['pct_REP']:.1f}%",
            f"{r['pct_OTH']:.1f}%",
            f"{r['Margin_R_minus_D']:+.1f} pts",
            r["Status"],
        ])

col_labels = [
    "Code", "Precinct Name", "Registered", "DEM %", "REP %", "Other/Ind %", "Margin (R − D)", "Classification"
]

tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
tbl.auto_set_font_size(False)
tbl.set_fontsize(8.4)
tbl.scale(1.0, 1.22)

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.55)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif c == 7:
        st = tbl_rows[r - 1][7]
        if "DEM Majority" in st:
            cell.set_facecolor("#08519c")
            cell.get_text().set_color("white")
        elif "DEM Plurality" in st:
            cell.set_facecolor("#6baed6")
        elif "REP Plurality" in st:
            cell.set_facecolor("#fb6a4a")
        elif "REP Majority" in st:
            cell.set_facecolor("#a50f15")
            cell.get_text().set_color("white")
        cell.get_text().set_fontweight("bold")

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Woodford County Precinct Map + Table to: {out_img_path}")
plt.show()
