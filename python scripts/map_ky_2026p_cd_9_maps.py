#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:28:44 2026

@author: linuxlaptop
"""

from pathlib import Path
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

full_csv = csv_dir / "ky_2026p_turnout_by_party_age_sex_full.csv"
cd_geo_cache = geo_cache_dir / "ky_cd_500k_3089.parquet"

# 2. Load Congressional District rows from parsed 2026 Primary CSV
df_full = pd.read_csv(full_csv)
cd_df = df_full[
    (df_full["Geography_Type"] == "Congressional")
    & (df_full["Age_Group"] == "Total")
    & (df_full["Sex"] == "All")
].copy()

cd_df["District_Num"] = cd_df["Geography_Name"].str.extract(r"(\d+)").astype(int)
cd_df = (
    cd_df.drop_duplicates(subset=["District_Num"], keep="first")
    .sort_values("District_Num")
    .reset_index(drop=True)
)

# Recalculate exact percentages from raw counts
cd_df["Calc_Tot_Pct"] = (cd_df["Total_Voted"] / cd_df["Total_Reg"]) * 100
cd_df["Calc_Dem_Pct"] = (cd_df["Dem_Voted"] / cd_df["Dem_Reg"]) * 100
cd_df["Calc_Rep_Pct"] = (cd_df["Rep_Voted"] / cd_df["Rep_Reg"]) * 100
cd_df["Calc_Oth_Pct"] = (cd_df["Other_Voted"] / cd_df["Other_Reg"]) * 100
cd_df["Turnout_Gap_R_minus_D"] = cd_df["Calc_Rep_Pct"] - cd_df["Calc_Dem_Pct"]

CD_DESCRIPTIONS = {
    1: "KY-01 (Western KY & Frankfort)",
    2: "KY-02 (West-Central & Bowling Green)",
    3: "KY-03 (Louisville Metro)",
    4: "KY-04 (Northern KY & Ohio River)",
    5: "KY-05 (Eastern & Southern KY)",
    6: "KY-06 (Lexington & Central KY)",
}
cd_df["District_Desc"] = cd_df["District_Num"].map(CD_DESCRIPTIONS)

# 3. Merge with cached Congressional District boundaries
gdf_cd = gpd.read_parquet(cd_geo_cache)
map_cd = gdf_cd.merge(cd_df, on="District_Num", how="left")
map_cd["label_pt"] = map_cd.geometry.representative_point()

# Build shared 6-district + Statewide summary table
tbl_rows = []
for _, r in cd_df.iterrows():
    tbl_rows.append([
        r["District_Desc"],
        f"{int(r['Total_Voted']):,} ({r['Calc_Tot_Pct']:.1f}%)",
        f"{int(r['Dem_Voted']):,} ({r['Calc_Dem_Pct']:.1f}%)",
        f"{int(r['Rep_Voted']):,} ({r['Calc_Rep_Pct']:.1f}%)",
        f"{int(r['Other_Voted']):,} ({r['Calc_Oth_Pct']:.1f}%)",
        f"{r['Turnout_Gap_R_minus_D']:+.1f} pts",
    ])

tot_v, tot_r = cd_df["Total_Voted"].sum(), cd_df["Total_Reg"].sum()
dem_v, dem_r = cd_df["Dem_Voted"].sum(), cd_df["Dem_Reg"].sum()
rep_v, rep_r = cd_df["Rep_Voted"].sum(), cd_df["Rep_Reg"].sum()
oth_v, oth_r = cd_df["Other_Voted"].sum(), cd_df["Other_Reg"].sum()

sw_tot_pct = (tot_v / tot_r) * 100
sw_dem_pct = (dem_v / dem_r) * 100
sw_rep_pct = (rep_v / rep_r) * 100
sw_oth_pct = (oth_v / oth_r) * 100

tbl_rows.append([
    "Statewide Total",
    f"{int(tot_v):,} ({sw_tot_pct:.1f}%)",
    f"{int(dem_v):,} ({sw_dem_pct:.1f}%)",
    f"{int(rep_v):,} ({sw_rep_pct:.1f}%)",
    f"{int(oth_v):,} ({sw_oth_pct:.1f}%)",
    f"{sw_rep_pct - sw_dem_pct:+.1f} pts",
])

col_labels = [
    "Congressional District",
    "Overall Votes (%)",
    "DEM Votes (%)",
    "REP Votes (%)",
    "Other/Ind Votes (%)",
    "Gap (R − D)",
]

# Shared normalizations so DEM vs REP % and DEM vs REP Votes use identical scales
max_major_pct = max(cd_df["Calc_Dem_Pct"].max(), cd_df["Calc_Rep_Pct"].max())
norm_major_pct = mcolors.Normalize(vmin=0, vmax=max_major_pct)

max_major_votes = max(cd_df["Dem_Voted"].max(), cd_df["Rep_Voted"].max())
norm_major_votes = mcolors.Normalize(vmin=0, vmax=max_major_votes)

norm_oth_pct = mcolors.Normalize(vmin=0, vmax=cd_df["Calc_Oth_Pct"].max())
norm_oth_votes = mcolors.Normalize(vmin=0, vmax=cd_df["Other_Voted"].max())

norm_tot_pct = mcolors.Normalize(vmin=0, vmax=cd_df["Calc_Tot_Pct"].max())
norm_tot_votes = mcolors.Normalize(vmin=0, vmax=cd_df["Total_Voted"].max())

max_gap = max(abs(cd_df["Turnout_Gap_R_minus_D"].min()), abs(cd_df["Turnout_Gap_R_minus_D"].max()))
norm_gap = mcolors.TwoSlopeNorm(vmin=-max_gap, vcenter=0.0, vmax=max_gap)

# Define all 9 map configurations
MAP_SPECS = [
    {
        "filename": "ky_2026p_cd_01_dem_pct.png",
        "col": "Calc_Dem_Pct",
        "mode": "pct",
        "cmap": "Blues",
        "norm": norm_major_pct,
        "cbar_label": "Democratic Turnout Rate (% of Registered DEM)",
        "title": f"Kentucky 2026 Primary: Democratic Turnout Rate (%) by Congressional District (Statewide: {sw_dem_pct:.1f}%)",
        "highlight_col": 2,
    },
    {
        "filename": "ky_2026p_cd_02_dem_votes.png",
        "col": "Dem_Voted",
        "mode": "votes",
        "cmap": "Blues",
        "norm": norm_major_votes,
        "cbar_label": "Democratic Ballots Cast (Absolute Count)",
        "title": f"Kentucky 2026 Primary: Democratic Votes Cast by Congressional District (Statewide: {int(dem_v):,})",
        "highlight_col": 2,
    },
    {
        "filename": "ky_2026p_cd_03_rep_pct.png",
        "col": "Calc_Rep_Pct",
        "mode": "pct",
        "cmap": "Reds",
        "norm": norm_major_pct,
        "cbar_label": "Republican Turnout Rate (% of Registered REP)",
        "title": f"Kentucky 2026 Primary: Republican Turnout Rate (%) by Congressional District (Statewide: {sw_rep_pct:.1f}%)",
        "highlight_col": 3,
    },
    {
        "filename": "ky_2026p_cd_04_rep_votes.png",
        "col": "Rep_Voted",
        "mode": "votes",
        "cmap": "Reds",
        "norm": norm_major_votes,
        "cbar_label": "Republican Ballots Cast (Absolute Count)",
        "title": f"Kentucky 2026 Primary: Republican Votes Cast by Congressional District (Statewide: {int(rep_v):,})",
        "highlight_col": 3,
    },
    {
        "filename": "ky_2026p_cd_05_oth_pct.png",
        "col": "Calc_Oth_Pct",
        "mode": "pct",
        "cmap": "Greys",
        "norm": norm_oth_pct,
        "cbar_label": "Other / Independent Turnout Rate (% of Registered Other/Ind)",
        "title": f"Kentucky 2026 Primary: Other / Independent Turnout Rate (%) by Congressional District (Statewide: {sw_oth_pct:.1f}%)",
        "highlight_col": 4,
    },
    {
        "filename": "ky_2026p_cd_06_oth_votes.png",
        "col": "Other_Voted",
        "mode": "votes",
        "cmap": "Greys",
        "norm": norm_oth_votes,
        "cbar_label": "Other / Independent Ballots Cast (Absolute Count)",
        "title": f"Kentucky 2026 Primary: Other / Independent Votes Cast by Congressional District (Statewide: {int(oth_v):,})",
        "highlight_col": 4,
    },
    {
        "filename": "ky_2026p_cd_07_total_pct.png",
        "col": "Calc_Tot_Pct",
        "mode": "pct",
        "cmap": "Purples",
        "norm": norm_tot_pct,
        "cbar_label": "Overall Voter Turnout Rate (% of All Registered Voters)",
        "title": f"Kentucky 2026 Primary: Overall Turnout Rate (%) by Congressional District (Statewide: {sw_tot_pct:.1f}%)",
        "highlight_col": 1,
    },
    {
        "filename": "ky_2026p_cd_08_total_votes.png",
        "col": "Total_Voted",
        "mode": "votes",
        "cmap": "Purples",
        "norm": norm_tot_votes,
        "cbar_label": "Total Ballots Cast (All Registered Voters)",
        "title": f"Kentucky 2026 Primary: Total Ballots Cast by Congressional District (Statewide: {int(tot_v):,})",
        "highlight_col": 1,
    },
    {
        "filename": "ky_2026p_cd_09_turnout_gap.png",
        "col": "Turnout_Gap_R_minus_D",
        "mode": "gap",
        "cmap": "RdBu_r",
        "norm": norm_gap,
        "cbar_label": "Turnout Rate Gap (REP % − DEM %):  ← Higher DEM Turnout  |  Higher REP Turnout →",
        "title": "Kentucky 2026 Primary: Party Turnout Rate Gap by Congressional District (REP % minus DEM %)",
        "highlight_col": 5,
    },
]

# 4. Loop over all 9 specifications and export standalone PNGs
for idx, spec in enumerate(MAP_SPECS, start=1):
    fig = plt.figure(figsize=(15.5, 10.2), layout="constrained")
    gs = fig.add_gridspec(nrows=2, ncols=1, height_ratios=[2.75, 1.15])

    ax_map = fig.add_subplot(gs.new_subplotspec((0, 0)))
    ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0)))

    val_col = spec["col"]
    norm_obj = spec["norm"]
    mode = spec["mode"]

    map_cd.plot(
        column=val_col,
        cmap=spec["cmap"],
        norm=norm_obj,
        linewidth=1.1,
        edgecolor="#222222",
        ax=ax_map,
    )

    for _, row in map_cd.iterrows():
        pt = row["label_pt"]
        d_num = int(row["District_Num"])
        val = row[val_col]

        if mode == "pct":
            lbl = f"KY-0{d_num}\n{val:.1f}%"
            txt_col = "white" if val > (norm_obj.vmax * 0.58) else "#111111"
        elif mode == "votes":
            lbl = f"KY-0{d_num}\n{int(val):,}"
            txt_col = "white" if val > (norm_obj.vmax * 0.58) else "#111111"
        else:
            sign = "+" if val > 0 else ""
            lbl = f"KY-0{d_num}\n{sign}{val:.1f} pts"
            txt_col = "white" if abs(val) > (norm_obj.vmax * 0.55) else "#111111"

         # Clean pointer callout for KY-03 (Louisville) so text never crowds Jefferson County
        if d_num == 3:
            ax_map.annotate(
                text=lbl,
                xy=(pt.x, pt.y),
                xytext=(pt.x - 45000, pt.y + 38000),
                ha="center",
                va="center",
                fontsize=9.8,
                fontweight="bold",
                color="#111111",
                bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor="#222222", alpha=0.95),
                arrowprops=dict(arrowstyle="->", color="#222222", lw=1.1),
            )
        else:
            ax_map.annotate(
                text=lbl,
                xy=(pt.x, pt.y),
                ha="center",
                va="center",
                fontsize=10.5,
                fontweight="bold",
                color=txt_col,
            )

    sm = plt.cm.ScalarMappable(cmap=spec["cmap"], norm=norm_obj)
    sm._A = []
    cbar = fig.colorbar(sm, ax=ax_map, orientation="horizontal", fraction=0.042, pad=0.02, shrink=0.55)
    cbar.set_label(spec["cbar_label"], fontsize=10.0, fontweight="bold")
    if mode == "votes":
        cbar.ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))

    ax_map.set_title(spec["title"], fontsize=15.0, fontweight="bold", pad=10)
    ax_map.axis("off")

    # Bottom Summary Table
    ax_tbl.axis("off")
    ax_tbl.set_title("2026 Primary Turnout Summary by U.S. House District & Registered Party", fontsize=11.5, fontweight="bold", pad=6)
    tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9.2)
    tbl.scale(1.0, 1.45)

    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#444444")
        cell.set_linewidth(0.6)
        if r == 0:
            cell.set_facecolor("#eaeaea")
            cell.get_text().set_fontweight("bold")
        elif r == len(tbl_rows):
            cell.set_facecolor("#f5f5f5")
            cell.get_text().set_fontweight("bold")
        elif c == spec["highlight_col"]:
            cell.set_facecolor("#fff8dc")
            cell.get_text().set_fontweight("bold")

    out_path = img_dir / spec["filename"]
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    print(f"[{idx}/9] Saved: {out_path.name}")
    plt.close(fig)

print("\nAll 9 Congressional District maps generated successfully!")
