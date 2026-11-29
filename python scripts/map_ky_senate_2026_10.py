#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 13:34:46 2026

@author: linuxlaptop
"""

from pathlib import Path
import zipfile
import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

shared_zip_path = Path("/home/linuxlaptop/Documents/Python Experiments/Shapefile/cb_2025_us_all_500k.zip")
shared_unzip_dir = Path("/home/linuxlaptop/Documents/Python Experiments/Shapefile/cb_2025_us_all_500k")

senate_csv_path = csv_dir / "ky_senate_districts_2017_2026.csv"
ky_sldu_cache = geo_cache_dir / "ky_senate_500k_3089.parquet"

target_month = "2026-10"
output_summary_csv = csv_dir / f"ky_senate_registration_by_district_{target_month}.csv"
output_img_path = img_dir / f"ky_senate_plurality_majority_map_with_tables_{target_month}.png"

# 2. Extract State Senate (SLDU) boundaries from your existing 500k ZIP once and cache
if not ky_sldu_cache.exists():
    if not shared_unzip_dir.exists():
        shared_unzip_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(shared_zip_path, "r") as zf:
            zf.extractall(shared_unzip_dir)

    for nested_zip in shared_unzip_dir.rglob("*.zip"):
        nested_dir = nested_zip.with_suffix("")
        if not nested_dir.exists():
            nested_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(nested_zip, "r") as nzf:
                nzf.extractall(nested_dir)

    sldu_shps = [p for p in shared_unzip_dir.rglob("*.shp") if "sldu" in p.name.lower()]
    if not sldu_shps:
        all_shps = [p.name for p in shared_unzip_dir.rglob("*.shp")]
        raise FileNotFoundError(f"Could not find State Senate (*sldu*.shp) shapefile. Available: {all_shps}")

    sldu_shp_path = sldu_shps.pop(0)
    print(f"Extracting Kentucky State Senate Districts from {sldu_shp_path.name}...")
    gdf_us_sldu = gpd.read_file(sldu_shp_path)
    gdf_ky_sldu = gdf_us_sldu[gdf_us_sldu["STATEFP"] == "21"].copy()

    sldu_col = next(c for c in gdf_ky_sldu.columns if "SLDUST" in c.upper())
    gdf_ky_sldu["District_Num"] = gdf_ky_sldu[sldu_col].astype(int)
    gdf_ky_sldu = gdf_ky_sldu[["District_Num", "geometry"]].to_crs(epsg=3089)
    gdf_ky_sldu.to_parquet(ky_sldu_cache)
    print(f"Cached 38 Kentucky State Senate Districts to: {ky_sldu_cache}")

gdf_senate = gpd.read_parquet(ky_sldu_cache)

# 3. Load October 2026 State Senate registration data
raw_df = pd.read_csv(senate_csv_path)
df = (
    raw_df[raw_df["Year_Month"] == target_month]
    .sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
    .drop_duplicates(subset=["District_Num"], keep="first")
    .sort_values("District_Num")
    .copy()
)

other_cols = [c for c in ("Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty") if c in df.columns]
df["DEM"] = df["Dem"]
df["REP"] = df["Rep"]
df["OTH"] = df[other_cols].sum(axis=1)

df["pct_DEM"] = (df["DEM"] / df["Registered"]) * 100
df["pct_REP"] = (df["REP"] / df["Registered"]) * 100
df["pct_OTH"] = (df["OTH"] / df["Registered"]) * 100
df["Margin_R_minus_D"] = df["pct_REP"] - df["pct_DEM"]

groups = ["DEM", "REP", "OTH"]
pct_cols = ["pct_DEM", "pct_REP", "pct_OTH"]

df["leading_party"] = df[pct_cols].idxmax(axis=1).str.replace("pct_", "", regex=False)
df["leading_pct"] = df[pct_cols].max(axis=1)
df["is_majority"] = df["leading_pct"] >= 50.0
df["tier"] = df["is_majority"].map({True: "Majority (≥50%)", False: "Plurality (<50%)"})

# Export full 38-district CSV and print closest districts
export_cols = ["District_Num", "District_Label", "Registered", "DEM", "REP", "OTH", "pct_DEM", "pct_REP", "pct_OTH", "Margin_R_minus_D", "leading_party", "leading_pct", "tier"]
df[export_cols].to_csv(output_summary_csv, index=False)

closest = df.reindex(df["Margin_R_minus_D"].abs().sort_values().index).head(6)
print("\n=== Top 6 Closest Kentucky State Senate Districts (October 2026) ===")
print(closest[["District_Num", "Registered", "pct_DEM", "pct_REP", "pct_OTH", "Margin_R_minus_D", "tier"]].to_string(index=False))

# 4. Build Both 2x3 Summary Tables (Rows: Majority / Plurality; Cols: DEM, REP, OTH, Total)
row_order = ["Majority (≥50%)", "Plurality (<50%)"]

voter_table = (
    df.pivot_table(
        index="tier",
        columns="leading_party",
        values="Registered",
        aggfunc="sum",
        fill_value=0,
    )
    .reindex(index=row_order, columns=groups, fill_value=0)
)
voter_table["Total"] = voter_table.sum(axis=1)
voter_table.loc["Total"] = voter_table.sum(axis=0)

district_table = (
    df.pivot_table(
        index="tier",
        columns="leading_party",
        values="District_Num",
        aggfunc="count",
        fill_value=0,
    )
    .reindex(index=row_order, columns=groups, fill_value=0)
)
district_table["Total"] = district_table.sum(axis=1)
district_table.loc["Total"] = district_table.sum(axis=0)

# 5. Merge Map Data & Assign Colors
map_df = gdf_senate.merge(df, on="District_Num", how="left")

FILL_COLOR_MAP = {
    ("DEM", True): "#08519c",
    ("DEM", False): "#9ecae1",
    ("REP", True): "#a50f15",
    ("REP", False): "#fc9272",
    ("OTH", True): "#525252",
    ("OTH", False): "#cccccc",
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

# 6. Create 2-Row GridSpec Figure (Top = Map + Louisville Inset, Bottom = 2 Tables)
fig = plt.figure(figsize=(16, 10.8), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[3.1, 1.0])

ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((1, 1)))

map_df.plot(
    color=map_df["fill_color"],
    linewidth=0.7,
    edgecolor="#222222",
    ax=ax_map,
)

# Label districts outside dense urban cores on the main map
dense_metro_sds = {19, 33, 35, 36, 37, 38}
for _, row in map_df.iterrows():
    d_num = int(row["District_Num"])
    if d_num in dense_metro_sds:
        continue
    pt = row["label_pt"]
    ax_map.annotate(
        text=f"{d_num}\n({row['leading_pct']:.0f}%)",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.5,
        fontweight="bold",
        color=row["text_color"],
    )

# Add zoomed inset for Louisville / Jefferson County Senate Districts (shifted slightly further left)
ax_inset = ax_map.inset_axes([-0.02, 0.50, 0.32, 0.43])
map_df.plot(color=map_df["fill_color"], linewidth=0.9, edgecolor="#222222", ax=ax_inset)

jeff_sub = map_df[map_df["District_Num"].isin(dense_metro_sds)]
minx, miny, maxx, maxy = jeff_sub.total_bounds
pad = 10000
ax_inset.set_xlim(minx - pad, maxx + pad)
ax_inset.set_ylim(miny - pad, maxy + pad)

for _, row in jeff_sub.iterrows():
    pt = row["label_pt"]
    d_num = int(row["District_Num"])
    ax_inset.annotate(
        text=f"SD-{d_num}\n{row['leading_pct']:.0f}%",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=8.5,
        fontweight="bold",
        color=row["text_color"],
    )
ax_inset.set_title("Louisville Metro Inset", fontsize=10.5, fontweight="bold", pad=4)
ax_inset.set_xticks([])
ax_inset.set_yticks([])

legend_handles = [
    mpatches.Patch(facecolor=hex_col, edgecolor="#333333", label=lbl)
    for hex_col, lbl in LEGEND_LABELS
]
ax_map.legend(
    handles=legend_handles,
    title="Largest Registration Group (October 2026)",
    loc="lower left",
    bbox_to_anchor=(0.32, 0.94),
    ncol=3,
    frameon=True,
    facecolor="white",
    edgecolor="#cccccc",
    fontsize=9.2,
    title_fontsize=10.2,
)

fig.suptitle(
    "Kentucky State Senate Districts (38 Seats): Plurality vs. Majority Party (October 2026)",
    fontsize=16,
    fontweight="bold",
)
ax_map.axis("off")




# --- Style Both 2x3 Bottom Tables with Matching Map Colors ---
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
    row_tiers = {1: True, 2: False}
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
    "Total Registered Voters by Senate District Stronghold Type",
)
draw_styled_table(
    ax_tbl2,
    district_table,
    "Number of Senate Districts by Leading Group & Tier",
)

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved State Senate map + tables image to: {output_img_path}")
plt.show()