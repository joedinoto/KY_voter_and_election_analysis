#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 13:44:07 2026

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

house_csv_path = csv_dir / "ky_house_districts_2017_2026.csv"
ky_sldl_cache = geo_cache_dir / "ky_house_500k_3089.parquet"

target_month = "2026-10"
output_summary_csv = csv_dir / f"ky_house_registration_by_district_{target_month}.csv"
output_img_path = img_dir / f"ky_house_plurality_majority_map_with_tables_{target_month}.png"

# 2. Extract State House (SLDL) boundaries from your existing 500k ZIP once and cache
if not ky_sldl_cache.exists():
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

    sldl_shps = [p for p in shared_unzip_dir.rglob("*.shp") if "sldl" in p.name.lower()]
    if not sldl_shps:
        all_shps = [p.name for p in shared_unzip_dir.rglob("*.shp")]
        raise FileNotFoundError(f"Could not find State House (*sldl*.shp) shapefile. Available: {all_shps}")

    sldl_shp_path = sldl_shps.pop(0)
    print(f"Extracting Kentucky State House Districts from {sldl_shp_path.name}...")
    gdf_us_sldl = gpd.read_file(sldl_shp_path)
    gdf_ky_sldl = gdf_us_sldl[gdf_us_sldl["STATEFP"] == "21"].copy()

    sldl_col = next(c for c in gdf_ky_sldl.columns if "SLDLST" in c.upper())
    gdf_ky_sldl["District_Num"] = gdf_ky_sldl[sldl_col].astype(int)
    gdf_ky_sldl = gdf_ky_sldl[["District_Num", "geometry"]].to_crs(epsg=3089)
    gdf_ky_sldl.to_parquet(ky_sldl_cache)
    print(f"Cached 100 Kentucky State House Districts to: {ky_sldl_cache}")

gdf_house = gpd.read_parquet(ky_sldl_cache)

# 3. Load October 2026 State House registration data
raw_df = pd.read_csv(house_csv_path)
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

# Export full 100-district CSV and print top 10 closest battleground seats
export_cols = ["District_Num", "District_Label", "Registered", "DEM", "REP", "OTH", "pct_DEM", "pct_REP", "pct_OTH", "Margin_R_minus_D", "leading_party", "leading_pct", "tier"]
df[export_cols].to_csv(output_summary_csv, index=False)

closest = df.reindex(df["Margin_R_minus_D"].abs().sort_values().index).head(10)
print("\n=== Top 10 Closest Kentucky State House Districts (October 2026) ===")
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
map_df = gdf_house.merge(df, on="District_Num", how="left")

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

# Identify dense urban districts to label inside zoomed insets instead of crowding the main map
louisville_hds = {28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 44, 46, 47, 48}
lexington_hds = {45, 75, 76, 77, 79, 88}
nky_dense_hds = {63, 64, 65, 67}
skip_main_labels = louisville_hds | lexington_hds | nky_dense_hds

# 6. Create Taller 3-Row GridSpec Figure (Row 1 = KY Map, Row 2 = Metro Zooms, Row 3 = 2 Tables)
fig = plt.figure(figsize=(16.5, 14.5), layout="constrained")
gs = fig.add_gridspec(nrows=3, ncols=2, height_ratios=[2.8, 1.45, 0.95])

ax_map = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_lou = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_lex = fig.add_subplot(gs.new_subplotspec((1, 1)))
ax_tbl1 = fig.add_subplot(gs.new_subplotspec((2, 0)))
ax_tbl2 = fig.add_subplot(gs.new_subplotspec((2, 1)))

# --- Row 1: Main Statewide Map (Unobstructed) ---
map_df.plot(
    color=map_df["fill_color"],
    linewidth=0.55,
    edgecolor="#222222",
    ax=ax_map,
)

for _, row in map_df.iterrows():
    d_num = int(row["District_Num"])
    if d_num in skip_main_labels:
        continue
    pt = row["label_pt"]
    ax_map.annotate(
        text=f"{d_num}",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.2,
        fontweight="bold",
        color=row["text_color"],
    )

legend_handles = [
    mpatches.Patch(facecolor=hex_col, edgecolor="#333333", label=lbl)
    for hex_col, lbl in LEGEND_LABELS
]
ax_map.legend(
    handles=legend_handles,
    title="Largest Registration Group (October 2026)",
    loc="upper left",
    ncol=3,
    frameon=True,
    facecolor="white",
    edgecolor="#cccccc",
    fontsize=9.5,
    title_fontsize=10.5,
)
ax_map.axis("off")

# --- Row 2 Left: Louisville Metro (Tighter Core Zoom: HD-37..33 E-W, HD-37..48 N-S) ---
map_df.plot(color=map_df["fill_color"], linewidth=0.85, edgecolor="#222222", ax=ax_lou)

lou_x_sub = map_df[map_df["District_Num"].isin((37, 33))]
lou_y_sub = map_df[map_df["District_Num"].isin((37, 48))]

minx, _, maxx, _ = lou_x_sub.total_bounds
_, miny, _, maxy = lou_y_sub.total_bounds

pad_x = 4000
pad_y = 4000
ax_lou.set_xlim(minx - pad_x, maxx + pad_x)
ax_lou.set_ylim(miny - pad_y, maxy + pad_y)

# Label every district whose representative point falls inside the zoomed Louisville frame
for _, row in map_df.iterrows():
    pt = row["label_pt"]
    if (minx - pad_x <= pt.x <= maxx + pad_x) and (miny - pad_y <= pt.y <= maxy + pad_y):
        d_num = int(row["District_Num"])
        ax_lou.annotate(
            text=f"HD-{d_num}\n({row['leading_pct']:.0f}%)",
            xy=(pt.x, pt.y),
            ha="center",
            va="center",
            fontsize=7.5,
            fontweight="bold",
            color=row["text_color"],
        )

ax_lou.set_title("Louisville Metro Core Zoom (Jefferson County)", fontsize=11.5, fontweight="bold", pad=6)
ax_lou.set_xticks([])
ax_lou.set_yticks([])


# --- Row 2 Right: Lexington Metro (Fayette County) ---
map_df.plot(color=map_df["fill_color"], linewidth=0.85, edgecolor="#222222", ax=ax_lex)
lex_sub = map_df[map_df["District_Num"].isin(lexington_hds)]
minx2, miny2, maxx2, maxy2 = lex_sub.total_bounds
pad_lex = 5500
ax_lex.set_xlim(minx2 - pad_lex, maxx2 + pad_lex)
ax_lex.set_ylim(miny2 - pad_lex, maxy2 + pad_lex)

for _, row in lex_sub.iterrows():
    pt = row["label_pt"]
    d_num = int(row["District_Num"])
    ax_lex.annotate(
        text=f"HD-{d_num}\n({row['leading_pct']:.0f}%)",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=8.2,
        fontweight="bold",
        color=row["text_color"],
    )
ax_lex.set_title("Lexington Metro Zoom (Fayette County)", fontsize=11.5, fontweight="bold", pad=6)
ax_lex.set_xticks([])
ax_lex.set_yticks([])

fig.suptitle(
    "Kentucky State House Districts (100 Seats): Plurality vs. Majority Party (October 2026)",
    fontsize=16.5,
    fontweight="bold",
)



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
    "Total Registered Voters by House District Stronghold Type",
)
draw_styled_table(
    ax_tbl2,
    district_table,
    "Number of House Districts by Leading Group & Tier",
)

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved State House map + tables image to: {output_img_path}")
plt.show()
