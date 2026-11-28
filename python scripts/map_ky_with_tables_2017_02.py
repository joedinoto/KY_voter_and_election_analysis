#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:56:54 2026

@author: linuxlaptop
"""

from pathlib import Path
import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

clean_csv_path = csv_dir / "ky_voter_registration_clean_120_counties.csv"
ky_geo_cache = geo_cache_dir / "ky_counties_500k_3089.parquet"

target_month = "2017-02"
display_date = pd.to_datetime(target_month + "-01").strftime("%B %Y")  # "February 2017"

output_summary_csv = csv_dir / f"ky_party_registration_by_county_{target_month}.csv"
output_img_path = img_dir / f"ky_plurality_majority_map_with_tables_{target_month}.png"

# 2. Load cached Kentucky geometry and normalize county name for exact 120-county join
gdf_ky = gpd.read_parquet(ky_geo_cache)
gdf_ky["join_name"] = gdf_ky["NAME"].str.upper().str.strip()

# 3. Load February 2017 data and compute DEM, REP, and OTH (Ind + Other + Minor Parties)
raw_df = pd.read_csv(clean_csv_path, dtype={"County_Code": str})
df = raw_df[raw_df["Year_Month"] == target_month].copy()

df = (
    df.sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
      .drop_duplicates(subset=["County_Code"], keep="first")
      .copy()
)

df["join_name"] = df["County_Name"].str.upper().str.strip()
df["DEM"] = df["Dem"]
df["REP"] = df["Rep"]
other_cols = ["Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
df["OTH"] = df[other_cols].sum(axis=1)

df["pct_DEM"] = (df["DEM"] / df["Registered"]) * 100
df["pct_REP"] = (df["REP"] / df["Registered"]) * 100
df["pct_OTH"] = (df["OTH"] / df["Registered"]) * 100

# Determine leading group, percentage, and Plurality vs. Majority tier
groups = ["DEM", "REP", "OTH"]
pct_cols = ["pct_DEM", "pct_REP", "pct_OTH"]

df["leading_party"] = df[pct_cols].idxmax(axis=1).str.replace("pct_", "", regex=False)
df["leading_pct"] = df[pct_cols].max(axis=1)
df["is_majority"] = df["leading_pct"] >= 50.0
df["tier"] = df["is_majority"].map(
    {True: "Majority (≥50%)", False: "Plurality (<50%)"}
)
df["leading_party_voters"] = df.apply(
    lambda row: row[row["leading_party"]], axis=1
)

# Merge geometry and data on normalized county name
map_df = gdf_ky.merge(df, on="join_name", how="left")

# Export full 120-county CSV
export_cols = ["fips", "County_Code", "County_Name", "Registered", "DEM", "REP", "OTH", "pct_DEM", "pct_REP", "pct_OTH", "leading_party", "leading_pct", "tier"]
map_df[export_cols].sort_values("County_Code").to_csv(output_summary_csv, index=False)

# 4. Build both 2x3 Summary Tables (Rows: Majority / Plurality; Cols: DEM, REP, OTH, Total)
row_order = ["Majority (≥50%)", "Plurality (<50%)"]

voter_table = (
    df.pivot_table(
        index="tier",
        columns="leading_party",
        values="leading_party_voters",
        aggfunc="sum",
        fill_value=0,
    )
    .reindex(index=row_order, columns=groups, fill_value=0)
)
voter_table["Total"] = voter_table.sum(axis=1)
voter_table.loc["Total"] = voter_table.sum(axis=0)

county_table = (
    df.pivot_table(
        index="tier",
        columns="leading_party",
        values="join_name",
        aggfunc="count",
        fill_value=0,
    )
    .reindex(index=row_order, columns=groups, fill_value=0)
)
county_table["Total"] = county_table.sum(axis=1)
county_table.loc["Total"] = county_table.sum(axis=0)

# 5. Assign Polygon & Table Cell Colors
FILL_COLOR_MAP = {
    ("DEM", True): "#08519c",    # Dark Blue
    ("DEM", False): "#9ecae1",   # Light Blue
    ("REP", True): "#a50f15",    # Dark Red
    ("REP", False): "#fc9272",   # Light Red
    ("OTH", True): "#525252",    # Dark Gray
    ("OTH", False): "#cccccc",   # Light Gray
}

TEXT_COLOR_MAP = {
    ("DEM", True): "white",
    ("DEM", False): "#111111",
    ("REP", True): "white",
    ("REP", False): "#111111",
    ("OTH", True): "white",
    ("OTH", False): "#111111",
}

LEGEND_LABELS = [
    ("#08519c", "DEM Majority (≥50%)"),
    ("#9ecae1", "DEM Plurality (<50%)"),
    ("#a50f15", "REP Majority (≥50%)"),
    ("#fc9272", "REP Plurality (<50%)"),
    ("#525252", "OTH Majority (≥50%)"),
    ("#cccccc", "OTH Plurality (<50%)"),
]

keys = list(zip(map_df["leading_party"], map_df["is_majority"]))
map_df["fill_color"] = [FILL_COLOR_MAP.get(k, "#cccccc") for k in keys]
map_df["text_color"] = [TEXT_COLOR_MAP.get(k, "#111111") for k in keys]
map_df["label_pt"] = map_df.geometry.representative_point()

# 6. Create 2-Row GridSpec Figure (Top = Map, Bottom = 2 Matching 2x3 Tables)
fig = plt.figure(figsize=(16, 10.5), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[3.2, 1.0])

ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((1, 1)))

# --- Top Panel: Choropleth Map ---
map_df.plot(
    color=map_df["fill_color"],
    linewidth=0.6,
    edgecolor="#333333",
    ax=ax_map,
)

for pt, pct, txt_color in zip(
    map_df["label_pt"], map_df["leading_pct"], map_df["text_color"]
):
    ax_map.annotate(
        text=f"{pct:.0f}%",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.5,
        fontweight="bold",
        color=txt_color,
    )

legend_handles = [
    mpatches.Patch(facecolor=hex_col, edgecolor="#333333", label=lbl)
    for hex_col, lbl in LEGEND_LABELS
]

ax_map.legend(
    handles=legend_handles,
    title=f"Largest Registration Group ({display_date})",
    loc="upper left",
    ncol=3,
    frameon=True,
    facecolor="white",
    edgecolor="#cccccc",
    fontsize=9.5,
    title_fontsize=10.5,
)

ax_map.set_title(
    f"Kentucky Voter Registration: Plurality vs. Majority Party by County ({display_date})",
    fontsize=16,
    fontweight="bold",
    pad=10,
)
ax_map.axis("off")

# --- Helper to Style Both 2x3 Bottom Tables with Matching Map Colors ---
def draw_styled_table(ax, df_table, title):
    ax.axis("off")
    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=6)

    formatted_vals = df_table.map(lambda x: f"{int(x):,}").values
    tbl = ax.table(
        cellText=formatted_vals,
        rowLabels=df_table.index.tolist(),
        colLabels=df_table.columns.tolist(),
        loc="center",
        cellLoc="right",
        rowLoc="left",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9.5)
    tbl.scale(1.0, 1.55)

    n_rows, n_cols = df_table.shape
    row_tiers = {1: True, 2: False}          # r=1 -> Majority (>=50%), r=2 -> Plurality (<50%)
    col_parties = {0: "DEM", 1: "REP", 2: "OTH"}

    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#444444")
        cell.set_linewidth(0.7)

        if r == 0 or c == -1:
            cell.set_facecolor("#eaeaea")
            cell.get_text().set_fontweight("bold")
        elif r == n_rows or c == n_cols - 1:
            cell.set_facecolor("#f5f5f5")
            cell.get_text().set_fontweight("bold")
        elif r in row_tiers and c in col_parties:
            key = (col_parties.get(c), row_tiers.get(r))
            cell.set_facecolor(FILL_COLOR_MAP.get(key))
            cell.get_text().set_color(TEXT_COLOR_MAP.get(key))
            cell.get_text().set_fontweight("bold")

draw_styled_table(
    ax_tbl1,
    voter_table,
    "Leading-Group Voters in Their Own Strongholds",
)
draw_styled_table(
    ax_tbl2,
    county_table,
    "Number of Counties by Leading Group & Tier",
)

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"Saved combined map + tables image to: {output_img_path}")
plt.show()
