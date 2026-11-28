#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 12:20:32 2026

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

clean_csv_path = csv_dir / "ky_voter_registration_clean_120_counties.csv"
ky_geo_cache = geo_cache_dir / "ky_counties_500k_3089.parquet"

start_month = "2017-02"
end_month = "2026-10"

output_swing_csv = csv_dir / f"ky_county_swing_{start_month}_to_{end_month}.csv"
output_img_path = img_dir / f"ky_county_partisan_swing_{start_month}_to_{end_month}.png"

# 2. Load cached Kentucky geometry
gdf_ky = gpd.read_parquet(ky_geo_cache)
gdf_ky["join_name"] = gdf_ky["NAME"].str.upper().str.strip()

# 3. Helper to extract clean monthly snapshot for a given YYYY-MM
raw_df = pd.read_csv(clean_csv_path, dtype={"County_Code": str})
other_cols = ["Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]

def get_month_snapshot(df, ym):
    sub = df[df["Year_Month"] == ym].copy()
    sub = (
        sub.sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
           .drop_duplicates(subset=["County_Code"], keep="first")
           .copy()
    )
    sub["join_name"] = sub["County_Name"].str.upper().str.strip()
    sub["DEM"] = sub["Dem"]
    sub["REP"] = sub["Rep"]
    sub["OTH"] = sub[other_cols].sum(axis=1)

    sub["pct_DEM"] = (sub["DEM"] / sub["Registered"]) * 100
    sub["pct_REP"] = (sub["REP"] / sub["Registered"]) * 100
    sub["pct_OTH"] = (sub["OTH"] / sub["Registered"]) * 100

    pct_cols = ["pct_DEM", "pct_REP", "pct_OTH"]
    sub["leader"] = sub[pct_cols].idxmax(axis=1).str.replace("pct_", "", regex=False)
    sub["leader_pct"] = sub[pct_cols].max(axis=1)
    sub["tier"] = sub["leader_pct"].apply(lambda x: "Maj" if x >= 50.0 else "Plur")
    sub["status"] = sub["leader"] + " " + sub["tier"]

    # Net Republican minus Democratic margin (positive = R ahead, negative = D ahead)
    sub["rep_margin"] = sub["pct_REP"] - sub["pct_DEM"]
    return sub[["join_name", "County_Code", "County_Name", "Registered", "pct_DEM", "pct_REP", "pct_OTH", "leader", "status", "rep_margin"]]

df_start = get_month_snapshot(raw_df, start_month)
df_end = get_month_snapshot(raw_df, end_month)

# 4. Merge 2017 and 2026 snapshots and compute swings
swing_df = df_start.merge(
    df_end,
    on=["join_name", "County_Code", "County_Name"],
    suffixes=("_2017", "_2026")
)

swing_df["dem_shift"] = swing_df["pct_DEM_2026"] - swing_df["pct_DEM_2017"]
swing_df["rep_shift"] = swing_df["pct_REP_2026"] - swing_df["pct_REP_2017"]
swing_df["oth_shift"] = swing_df["pct_OTH_2026"] - swing_df["pct_OTH_2017"]

# Net Partisan Swing (+ = shift toward REP margin, - = shift toward DEM margin)
swing_df["net_rep_swing"] = swing_df["rep_margin_2026"] - swing_df["rep_margin_2017"]
swing_df["flipped_leader"] = swing_df["leader_2017"] != swing_df["leader_2026"]

# Save full 120-county swing CSV
swing_df.sort_values("net_rep_swing", ascending=False).to_csv(output_swing_csv, index=False)
print(f"Saved 120-county swing dataset to: {output_swing_csv}")
print(f"Counties that flipped leading party (2017 -> 2026): {swing_df['flipped_leader'].sum()} of 120")

# Merge with geometry
map_df = gdf_ky.merge(swing_df, on="join_name", how="left")
map_df["label_pt"] = map_df.geometry.representative_point()

# 5. Create 2-Row Figure (Top = Diverging Swing Map, Bottom = Top Swings & Transition Matrix)
fig = plt.figure(figsize=(16, 11.2), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[3.1, 1.1])

ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((1, 1)))

# Diverging colormap centered at 0 (Blue = Dem shift, White = 0, Red = Rep shift)
max_abs_swing = max(abs(map_df["net_rep_swing"].min()), abs(map_df["net_rep_swing"].max()))
norm = mcolors.TwoSlopeNorm(vmin=-max_abs_swing, vcenter=0.0, vmax=max_abs_swing)
cmap = plt.get_cmap("RdBu_r")

map_df.plot(
    column="net_rep_swing",
    cmap=cmap,
    norm=norm,
    linewidth=0.5,
    edgecolor="#444444",
    ax=ax_map,
)

# Highlight counties whose leading party flipped from DEM to REP with a crisp dark border
flipped_gdf = map_df[map_df["flipped_leader"]]
if not flipped_gdf.empty:
    flipped_gdf.boundary.plot(ax=ax_map, color="#111111", linewidth=1.35)

# Annotate net swing inside each county
for pt, val in zip(map_df["label_pt"], map_df["net_rep_swing"]):
    txt_color = "white" if abs(val) > (max_abs_swing * 0.52) else "#111111"
    sign = "+" if val > 0 else ""
    ax_map.annotate(
        text=f"{sign}{val:.0f}",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.2,
        fontweight="bold",
        color=txt_color,
    )

# Colorbar in upper-left negative space
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm._A = []
cbar_ax = fig.add_axes([0.06, 0.76, 0.24, 0.022])
cbar = fig.colorbar(sm, cax=cbar_ax, orientation="horizontal")
cbar.set_label("Net Margin Shift (pct pts):  ← Toward DEM  |  Toward REP →", fontsize=9, fontweight="bold")
cbar.ax.tick_params(labelsize=8.5)

ax_map.set_title(
    "Kentucky County Partisan Registration Swing: February 2017 to October 2026\n"
    "(Change in Rep% − Dem% Margin; Bold Borders = Counties That Flipped Leading Party)",
    fontsize=15,
    fontweight="bold",
    pad=10,
)
ax_map.axis("off")

# --- Bottom Left Table: Top 6 Largest Margin Swings ---
top_swings = swing_df.reindex(swing_df["net_rep_swing"].abs().sort_values(ascending=False).index).head(6)
tbl1_data = pd.DataFrame({
    "County": top_swings["County_Name"],
    "2017 Leader": top_swings["status_2017"],
    "2026 Leader": top_swings["status_2026"],
    "Net Swing": top_swings["net_rep_swing"].apply(lambda x: f"{x:+.1f} pts"),
})

ax_tbl1.axis("off")
ax_tbl1.set_title("Largest County Registration Margin Swings (2017–2026)", fontsize=11.5, fontweight="bold", pad=6)
t1 = ax_tbl1.table(
    cellText=tbl1_data.values,
    colLabels=tbl1_data.columns.tolist(),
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

# --- Bottom Right Table: 2017 vs. 2026 Stronghold Transition Matrix ---
status_order = ["DEM Maj", "DEM Plur", "REP Plur", "REP Maj"]
trans_matrix = pd.crosstab(swing_df["status_2017"], swing_df["status_2026"]).reindex(
    index=status_order, columns=status_order, fill_value=0
)
trans_matrix["2017 Total"] = trans_matrix.sum(axis=1)
trans_matrix.loc["2026 Total"] = trans_matrix.sum(axis=0)

ax_tbl2.axis("off")
ax_tbl2.set_title("County Transition Matrix (Rows: Feb 2017 → Cols: Oct 2026)", fontsize=11.5, fontweight="bold", pad=6)
t2 = ax_tbl2.table(
    cellText=trans_matrix.map(lambda x: f"{int(x)}").values,
    rowLabels=trans_matrix.index.tolist(),
    colLabels=trans_matrix.columns.tolist(),
    loc="center",
    cellLoc="right",
    rowLoc="left",
)
t2.auto_set_font_size(False)
t2.set_fontsize(9.0)
t2.scale(1.0, 1.35)
n_r, n_c = trans_matrix.shape
for (r, c), cell in t2.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0 or c == -1:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == n_r or c == n_c - 1:
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"Saved swing map + tables image to: {output_img_path}")
plt.show()
