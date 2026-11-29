#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:32:39 2026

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

full_csv = csv_dir / "ky_2026p_turnout_by_party_age_sex_full.csv"
senate_geo_cache = geo_cache_dir / "ky_senate_500k_3089.parquet"
out_summary_csv = csv_dir / "ky_2026p_senate_party_turnout.csv"

# 2. Load State Senate District rows from parsed 2026 Primary CSV
df_full = pd.read_csv(full_csv)
sd_df = df_full[
    (df_full["Geography_Type"] == "Senate")
    & (df_full["Age_Group"] == "Total")
    & (df_full["Sex"] == "All")
].copy()

sd_df["District_Num"] = sd_df["Geography_Name"].str.extract(r"(\d+)").astype(int)
sd_df = (
    sd_df.drop_duplicates(subset=["District_Num"], keep="first")
    .sort_values("District_Num")
    .reset_index(drop=True)
)

# Calculate exact party turnout rates and gap
sd_df["Calc_Tot_Pct"] = (sd_df["Total_Voted"] / sd_df["Total_Reg"]) * 100
sd_df["Calc_Dem_Pct"] = (sd_df["Dem_Voted"] / sd_df["Dem_Reg"]) * 100
sd_df["Calc_Rep_Pct"] = (sd_df["Rep_Voted"] / sd_df["Rep_Reg"]) * 100
sd_df["Calc_Oth_Pct"] = (sd_df["Other_Voted"] / sd_df["Other_Reg"]) * 100
sd_df["Turnout_Gap_R_minus_D"] = sd_df["Calc_Rep_Pct"] - sd_df["Calc_Dem_Pct"]

sd_df.to_csv(out_summary_csv, index=False)
print(f"Saved 38-district State Senate turnout summary -> {out_summary_csv}")

# 3. Merge with cached State Senate boundaries
gdf_sd = gpd.read_parquet(senate_geo_cache)
map_sd = gdf_sd.merge(sd_df, on="District_Num", how="left")
map_sd["label_pt"] = map_sd.geometry.representative_point()

# Build Bottom Summary Tables (Left: Top 8 DEM vs REP Turnout Seats | Right: Statewide & Extremes)
top_dem = sd_df.sort_values("Calc_Dem_Pct", ascending=False).head(8).reset_index(drop=True)
top_rep = sd_df.sort_values("Calc_Rep_Pct", ascending=False).head(8).reset_index(drop=True)

tbl1_rows = []
for i in range(8):
    tbl1_rows.append([
        f"SD-{int(top_dem.loc[i, 'District_Num']):02d} ({top_dem.loc[i, 'Calc_Dem_Pct']:.1f}% | {int(top_dem.loc[i, 'Dem_Voted']):,})",
        f"SD-{int(top_rep.loc[i, 'District_Num']):02d} ({top_rep.loc[i, 'Calc_Rep_Pct']:.1f}% | {int(top_rep.loc[i, 'Rep_Voted']):,})",
    ])

# Bottom Right Table: Top 4 DEM-Advantage Gap vs Top 4 REP-Advantage Gap Seats
top_dem_gap = sd_df.sort_values("Turnout_Gap_R_minus_D", ascending=True).head(4).reset_index(drop=True)
top_rep_gap = sd_df.sort_values("Turnout_Gap_R_minus_D", ascending=False).head(4).reset_index(drop=True)

tbl2_rows = []
for i in range(4):
    tbl2_rows.append([
        f"SD-{int(top_dem_gap.loc[i, 'District_Num']):02d} ({top_dem_gap.loc[i, 'Turnout_Gap_R_minus_D']:+.1f} pts)",
        f"SD-{int(top_rep_gap.loc[i, 'District_Num']):02d} ({top_rep_gap.loc[i, 'Turnout_Gap_R_minus_D']:+.1f} pts)",
    ])

# Shared normalizations
max_major_pct = max(sd_df["Calc_Dem_Pct"].max(), sd_df["Calc_Rep_Pct"].max())
norm_major_pct = mcolors.Normalize(vmin=0, vmax=max_major_pct)

max_gap = max(abs(sd_df["Turnout_Gap_R_minus_D"].min()), abs(sd_df["Turnout_Gap_R_minus_D"].max()))
norm_gap = mcolors.TwoSlopeNorm(vmin=-max_gap, vcenter=0.0, vmax=max_gap)

sw_dem_pct = (sd_df["Dem_Voted"].sum() / sd_df["Dem_Reg"].sum()) * 100
sw_rep_pct = (sd_df["Rep_Voted"].sum() / sd_df["Rep_Reg"].sum()) * 100

dense_metro_sds = {19, 33, 35, 36, 37, 38}

SPECS = [
    {
        "filename": "ky_2026p_senate_01_dem_pct.png",
        "col": "Calc_Dem_Pct",
        "cmap": "Blues",
        "norm": norm_major_pct,
        "cbar_label": "Democratic Primary Turnout Rate (% of Registered DEM)",
        "title": f"Kentucky State Senate (38 Seats): Democratic 2026 Primary Turnout Rate (Statewide: {sw_dem_pct:.1f}%)",
        "is_gap": False,
    },
    {
        "filename": "ky_2026p_senate_02_rep_pct.png",
        "col": "Calc_Rep_Pct",
        "cmap": "Reds",
        "norm": norm_major_pct,
        "cbar_label": "Republican Primary Turnout Rate (% of Registered REP)",
        "title": f"Kentucky State Senate (38 Seats): Republican 2026 Primary Turnout Rate (Statewide: {sw_rep_pct:.1f}%)",
        "is_gap": False,
    },
    {
        "filename": "ky_2026p_senate_03_turnout_gap.png",
        "col": "Turnout_Gap_R_minus_D",
        "cmap": "RdBu_r",
        "norm": norm_gap,
        "cbar_label": "Turnout Rate Gap (REP % − DEM %):  ← Higher DEM Turnout  |  Higher REP Turnout →",
        "title": "Kentucky State Senate (38 Seats): Party Turnout Rate Gap (REP % minus DEM %)",
        "is_gap": True,
    },
]

# 4. Render all 3 standalone State Senate maps cleanly with zero label overlap
for idx, spec in enumerate(SPECS, start=1):
    fig = plt.figure(figsize=(16.0, 11.2), layout="constrained")
    gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[3.1, 1.05])

    ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
    ax_tbl1 = fig.add_subplot(gs.new_subplotspec((1, 0)))
    ax_tbl2 = fig.add_subplot(gs.new_subplotspec((1, 1)))

    val_col = spec["col"]
    norm_obj = spec["norm"]
    is_gap = spec["is_gap"]

    map_sd.plot(
        column=val_col,
        cmap=spec["cmap"],
        norm=norm_obj,
        linewidth=0.75,
        edgecolor="#222222",
        ax=ax_map,
    )

    # Compact 1-line labels (district number only) so zero text ever overlaps boundaries
    for _, row in map_sd.iterrows():
        d_num = int(row["District_Num"])
        if d_num in dense_metro_sds:
            continue
        pt = row["label_pt"]
        val = row[val_col]
        if is_gap:
            txt_col = "white" if abs(val) > (norm_obj.vmax * 0.55) else "#111111"
        else:
            txt_col = "white" if val > (norm_obj.vmax * 0.58) else "#111111"

        ax_map.annotate(
            text=f"{d_num}",
            xy=(pt.x, pt.y),
            ha="center",
            va="center",
            fontsize=8.0,
            fontweight="bold",
            color=txt_col,
        )

    # Top-left Louisville Metro inset (non-overlapping position)
    ax_inset = ax_map.inset_axes([-0.02, 0.50, 0.32, 0.43])
    map_sd.plot(column=val_col, cmap=spec["cmap"], norm=norm_obj, linewidth=0.9, edgecolor="#222222", ax=ax_inset)

    jeff_sub = map_sd[map_sd["District_Num"].isin(dense_metro_sds)]
    minx, miny, maxx, maxy = jeff_sub.total_bounds
    pad = 10000
    ax_inset.set_xlim(minx - pad, maxx + pad)
    ax_inset.set_ylim(miny - pad, maxy + pad)

    for _, row in jeff_sub.iterrows():
        pt = row["label_pt"]
        d_num = int(row["District_Num"])
        val = row[val_col]
        if is_gap:
            txt_col = "white" if abs(val) > (norm_obj.vmax * 0.55) else "#111111"
            lbl = f"{d_num}\n({val:+.0f})"
        else:
            txt_col = "white" if val > (norm_obj.vmax * 0.58) else "#111111"
            lbl = f"{d_num}\n({val:.0f}%)"

        ax_inset.annotate(
            text=lbl,
            xy=(pt.x, pt.y),
            ha="center",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color=txt_col,
        )
    ax_inset.set_title("Louisville Metro Inset", fontsize=10.5, fontweight="bold", pad=4)
    ax_inset.set_xticks([])
    ax_inset.set_yticks([])

    sm = plt.cm.ScalarMappable(cmap=spec["cmap"], norm=norm_obj)
    sm._A = []
    cbar = fig.colorbar(sm, ax=ax_map, orientation="horizontal", fraction=0.038, pad=0.01, shrink=0.52)
    cbar.set_label(spec["cbar_label"], fontsize=9.8, fontweight="bold")

    fig.suptitle(spec["title"], fontsize=15.5, fontweight="bold")
    ax_map.axis("off")

    # Bottom Left Table: Top 8 Highest Turnout Senate Districts
    ax_tbl1.axis("off")
    ax_tbl1.set_title("Highest 2026 Primary Turnout Senate Districts (Rate | Ballots)", fontsize=11.0, fontweight="bold", pad=5)
    t1 = ax_tbl1.table(
        cellText=tbl1_rows,
        colLabels=["Top Democratic Turnout Seats", "Top Republican Turnout Seats"],
        loc="center",
        cellLoc="center",
    )
    t1.auto_set_font_size(False)
    t1.set_fontsize(8.8)
    t1.scale(1.0, 1.25)
    for (r, c), cell in t1.get_celld().items():
        cell.set_edgecolor("#444444")
        cell.set_linewidth(0.6)
        if r == 0:
            cell.set_facecolor("#eaeaea")
            cell.get_text().set_fontweight("bold")

    # Bottom Right Table: Largest Party Turnout Gaps
    ax_tbl2.axis("off")
    ax_tbl2.set_title("Largest Party Turnout Rate Gaps (REP % − DEM %)", fontsize=11.0, fontweight="bold", pad=5)
    t2 = ax_tbl2.table(
        cellText=tbl2_rows,
        colLabels=["Largest DEM Turnout Advantage", "Largest REP Turnout Advantage"],
        loc="center",
        cellLoc="center",
    )
    t2.auto_set_font_size(False)
    t2.set_fontsize(9.0)
    t2.scale(1.0, 1.55)
    for (r, c), cell in t2.get_celld().items():
        cell.set_edgecolor("#444444")
        cell.set_linewidth(0.6)
        if r == 0:
            cell.set_facecolor("#eaeaea")
            cell.get_text().set_fontweight("bold")

    out_path = img_dir / spec["filename"]
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    print(f"[{idx}/3] Saved: {out_path.name}")
    plt.close(fig)

print("\nAll 3 State Senate District party turnout maps generated successfully!")
