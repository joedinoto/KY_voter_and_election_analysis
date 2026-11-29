#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:22:43 2026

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
cd_geo_cache = geo_cache_dir / "ky_cd_500k_3089.parquet"

out_summary_csv = csv_dir / "ky_2026p_congressional_party_turnout.csv"
out_dem_png = img_dir / "ky_2026p_cd_dem_turnout.png"
out_rep_png = img_dir / "ky_2026p_cd_rep_turnout.png"
out_gap_png = img_dir / "ky_2026p_cd_turnout_gap.png"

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
cd_df.to_csv(out_summary_csv, index=False)

# 3. Merge with cached Congressional District boundaries
gdf_cd = gpd.read_parquet(cd_geo_cache)
map_cd = gdf_cd.merge(cd_df, on="District_Num", how="left")
map_cd["label_pt"] = map_cd.geometry.representative_point()

# Build shared 6-district + Statewide summary table rows
tbl_rows = []
for _, r in cd_df.iterrows():
    tbl_rows.append([
        r["District_Desc"],
        f"{int(r['Total_Voted']):,} / {int(r['Total_Reg']):,} ({r['Calc_Tot_Pct']:.1f}%)",
        f"{int(r['Dem_Voted']):,} / {int(r['Dem_Reg']):,} ({r['Calc_Dem_Pct']:.1f}%)",
        f"{int(r['Rep_Voted']):,} / {int(r['Rep_Reg']):,} ({r['Calc_Rep_Pct']:.1f}%)",
        f"{r['Calc_Oth_Pct']:.1f}%",
        f"{r['Turnout_Gap_R_minus_D']:+.1f} pts",
    ])

tot_v, tot_r = cd_df["Total_Voted"].sum(), cd_df["Total_Reg"].sum()
dem_v, dem_r = cd_df["Dem_Voted"].sum(), cd_df["Dem_Reg"].sum()
rep_v, rep_r = cd_df["Rep_Voted"].sum(), cd_df["Rep_Reg"].sum()
oth_v, oth_r = cd_df["Other_Voted"].sum(), cd_df["Other_Reg"].sum()

sw_dem_pct = (dem_v / dem_r) * 100
sw_rep_pct = (rep_v / rep_r) * 100

tbl_rows.append([
    "Statewide Total (All 6 Districts)",
    f"{int(tot_v):,} / {int(tot_r):,} ({tot_v / tot_r * 100:.1f}%)",
    f"{int(dem_v):,} / {int(dem_r):,} ({sw_dem_pct:.1f}%)",
    f"{int(rep_v):,} / {int(rep_r):,} ({sw_rep_pct:.1f}%)",
    f"{oth_v / oth_r * 100:.1f}%",
    f"{sw_rep_pct - sw_dem_pct:+.1f} pts",
])

col_labels = [
    "Congressional District", "Overall Turnout", "Democratic Turnout",
    "Republican Turnout", "Other/Ind %", "Gap (R − D)"
]

# Shared normalization for DEM and REP maps so color intensity is directly comparable
vmax_party = max(cd_df["Calc_Dem_Pct"].max(), cd_df["Calc_Rep_Pct"].max())
norm_party = mcolors.Normalize(vmin=0, vmax=vmax_party)

max_gap = max(abs(cd_df["Turnout_Gap_R_minus_D"].min()), abs(cd_df["Turnout_Gap_R_minus_D"].max()))
norm_gap = mcolors.TwoSlopeNorm(vmin=-max_gap, vcenter=0.0, vmax=max_gap)

def render_single_cd_figure(
    val_col,
    vote_col,
    cmap_name,
    norm_obj,
    cbar_label,
    fig_title,
    out_path,
    is_gap=False,
    highlight_col_idx=None,
):
    fig = plt.figure(figsize=(15.5, 10.2), layout="constrained")
    gs = fig.add_gridspec(nrows=2, ncols=1, height_ratios=[2.75, 1.15])

    ax_map = fig.add_subplot(gs.new_subplotspec((0, 0)))
    ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0)))

    map_cd.plot(
        column=val_col,
        cmap=cmap_name,
        norm=norm_obj,
        linewidth=1.1,
        edgecolor="#222222",
        ax=ax_map,
    )

    for _, row in map_cd.iterrows():
        pt = row["label_pt"]
        d_num = int(row["District_Num"])
        val = row[val_col]

        if is_gap:
            sign = "+" if val > 0 else ""
            lbl = f"KY-0{d_num}\n{sign}{val:.1f} pts"
            txt_col = "white" if abs(val) > (max_gap * 0.55) else "#111111"
        else:
            votes = int(row[vote_col])
            lbl = f"KY-0{d_num}\n{val:.1f}%\n({votes:,})"
            txt_col = "white" if val > (vmax_party * 0.60) else "#111111"

        # Place KY-03 label slightly northwest with a pointer arrow so all text fits cleanly
        if d_num == 3:
            ax_map.annotate(
                text=lbl,
                xy=(pt.x, pt.y),
                xytext=(pt.x - 45000, pt.y + 38000),
                ha="center",
                va="center",
                fontsize=9.5,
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
                fontsize=9.8,
                fontweight="bold",
                color=txt_col,
            )

    sm = plt.cm.ScalarMappable(cmap=cmap_name, norm=norm_obj)
    sm._A = []
    cbar = fig.colorbar(sm, ax=ax_map, orientation="horizontal", fraction=0.042, pad=0.02, shrink=0.55)
    cbar.set_label(cbar_label, fontsize=10.0, fontweight="bold")

    ax_map.set_title(fig_title, fontsize=15.5, fontweight="bold", pad=10)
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
        elif highlight_col_idx is not None and c == highlight_col_idx:
            cell.set_facecolor("#fff8dc")
            cell.get_text().set_fontweight("bold")

    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    print(f"Saved: {out_path}")
    plt.show()

# 4. Render all three standalone maps
render_single_cd_figure(
    val_col="Calc_Dem_Pct",
    vote_col="Dem_Voted",
    cmap_name="Blues",
    norm_obj=norm_party,
    cbar_label="Democratic Primary Turnout (% of Registered DEM)",
    fig_title=f"Kentucky 2026 Primary: Democratic Voter Turnout by Congressional District (Statewide: {sw_dem_pct:.1f}%)",
    out_path=out_dem_png,
    is_gap=False,
    highlight_col_idx=2,
)

render_single_cd_figure(
    val_col="Calc_Rep_Pct",
    vote_col="Rep_Voted",
    cmap_name="Reds",
    norm_obj=norm_party,
    cbar_label="Republican Primary Turnout (% of Registered REP)",
    fig_title=f"Kentucky 2026 Primary: Republican Voter Turnout by Congressional District (Statewide: {sw_rep_pct:.1f}%)",
    out_path=out_rep_png,
    is_gap=False,
    highlight_col_idx=3,
)

render_single_cd_figure(
    val_col="Turnout_Gap_R_minus_D",
    vote_col=None,
    cmap_name="RdBu_r",
    norm_obj=norm_gap,
    cbar_label="Turnout Rate Gap (REP % − DEM %):  ← Higher DEM Turnout  |  Higher REP Turnout →",
    fig_title="Kentucky 2026 Primary: Party Turnout Rate Gap by Congressional District (REP % minus DEM %)",
    out_path=out_gap_png,
    is_gap=True,
    highlight_col_idx=5,
)
