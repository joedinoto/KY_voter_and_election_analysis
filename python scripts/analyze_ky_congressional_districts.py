#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:50:30 2026

@author: linuxlaptop
"""

from pathlib import Path
import zipfile
import geopandas as gpd
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

shared_zip_path = Path("/home/linuxlaptop/Documents/Python Experiments/Shapefile/cb_2025_us_all_500k.zip")
shared_unzip_dir = Path("/home/linuxlaptop/Documents/Python Experiments/Shapefile/cb_2025_us_all_500k")

cd_csv_path = csv_dir / "ky_congressional_districts_2017_2026.csv"
ky_cd_cache = geo_cache_dir / "ky_cd_500k_3089.parquet"

output_trend_img = img_dir / "ky_congressional_trends_2017_2026.png"
output_map_img = img_dir / "ky_congressional_map_2026_10.png"

# 2. Load Congressional District master CSV and fix any '-00' abbreviated month filenames
raw_df = pd.read_csv(cd_csv_path)

abbr_months = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}

def fix_year_month(row):
    ym = str(row["Year_Month"])
    if not ym.endswith("-00"):
        return ym
    stem = str(row["Source_File"]).lower()
    year = ym[:4]
    for abbr, num in abbr_months.items():
        if abbr in stem:
            return f"{year}-{num}"
    return ym

raw_df["Year_Month"] = raw_df.apply(fix_year_month, axis=1)
raw_df = raw_df[~raw_df["Year_Month"].str.endswith("-00")].copy()

monthly_df = (
    raw_df.sort_values(["Year_Month", "Is_Election_Snapshot"], ascending=[True, True])
          .drop_duplicates(subset=["Year_Month", "District_Num"], keep="first")
          .sort_values(["Year_Month", "District_Num"])
          .copy()
)

other_cols = [c for c in ("Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty") if c in monthly_df.columns]
monthly_df["OTH"] = monthly_df[other_cols].sum(axis=1)
monthly_df["pct_DEM"] = (monthly_df["Dem"] / monthly_df["Registered"]) * 100
monthly_df["pct_REP"] = (monthly_df["Rep"] / monthly_df["Registered"]) * 100
monthly_df["pct_OTH"] = (monthly_df["OTH"] / monthly_df["Registered"]) * 100
monthly_df["Date"] = pd.to_datetime(monthly_df["Year_Month"] + "-01", format="%Y-%m-%d")


# --- PART A: 2x3 Multi-Line Trend Chart with 2022 Redistricting Line ---
plt.style.use("seaborn-v0_8-whitegrid")
fig1, axes = plt.subplots(2, 3, figsize=(16, 9.5), dpi=150, sharex=True, sharey=True)
axes_flat = axes.flatten()

redistrict_date = pd.to_datetime("2022-01-01")

district_notes = {
    1: "KY-01 (Western & South-Central KY)",
    2: "KY-02 (West-Central / Bowling Green)",
    3: "KY-03 (Louisville / Jefferson County)",
    4: "KY-04 (Northern KY / Ohio River)",
    5: "KY-05 (Eastern & Southern KY)",
    6: "KY-06 (Lexington / Bluegrass)",
}

for idx, dist_num in enumerate(range(1, 7)):
    ax = axes_flat[idx]
    sub = monthly_df[monthly_df["District_Num"] == dist_num]

    ax.plot(sub["Date"], sub["pct_DEM"], color="#08519c", linewidth=2.2, label="Democratic (%)")
    ax.plot(sub["Date"], sub["pct_REP"], color="#a50f15", linewidth=2.2, label="Republican (%)")
    ax.plot(sub["Date"], sub["pct_OTH"], color="#636363", linewidth=1.8, linestyle="-.", label="Ind / Other / Minor (%)")

    # 50% majority line & Jan 2022 redistricting vertical line
    ax.axhline(50, color="gray", linestyle=":", linewidth=0.9, alpha=0.6)
    ax.axvline(redistrict_date, color="#111111", linestyle="--", linewidth=1.4, alpha=0.85)

    # Label the 2022 redistricting line on top-row panels
    if idx < 3:
        ax.text(
            redistrict_date + pd.Timedelta(days=45),
            88,
            "2022 Redistricting\n(Jan 2022)",
            fontsize=8.0,
            fontweight="bold",
            color="#111111",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#bbbbbb", alpha=0.88),
        )

    ax.set_title(district_notes.get(dist_num, f"KY-0{dist_num}"), fontsize=11.5, fontweight="bold", pad=8)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_locator(mtick.MultipleLocator(20))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    if idx % 3 == 0:
        ax.set_ylabel("Share of Registered Voters", fontsize=10.5)
    if idx >= 3:
        ax.set_xlabel("Year", fontsize=10.5)

handles, labels = next(iter(axes.flat)).get_legend_handles_labels()
fig1.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.94), ncol=3, frameon=True, fontsize=10.5)
fig1.suptitle(
    "Kentucky Congressional Districts: Voter Registration Share Trends (2017–2026)",
    fontsize=15.5,
    fontweight="bold",
    y=0.98,
)
plt.figtext(0.01, 0.01, "Source: Kentucky State Board of Elections (2017–2026). Dashed vertical line marks enactment of new district boundaries in January 2022.", fontsize=8.5, color="dimgray")
plt.tight_layout(rect=(0, 0.03, 1, 0.90))
plt.savefig(output_trend_img)
print(f"Saved 6-district trend chart to: {output_trend_img}")
plt.show()

# --- PART B: October 2026 Congressional District Map + Summary Table ---
if not ky_cd_cache.exists():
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

    # Locate Congressional District shapefile (*cd*.shp)
    cd_shps = [p for p in shared_unzip_dir.rglob("*.shp") if "cd" in p.name.lower()]
    if not cd_shps:
        all_shps = [p.name for p in shared_unzip_dir.rglob("*.shp")]
        raise FileNotFoundError(f"No Congressional District (*cd*.shp) found. Available shapefiles: {all_shps}")

    cd_shp_path = cd_shps.pop(0)
    print(f"Extracting Kentucky Congressional Districts from {cd_shp_path.name}...")
    gdf_us_cd = gpd.read_file(cd_shp_path)
    gdf_ky_cd = gdf_us_cd[gdf_us_cd["STATEFP"] == "21"].copy()

    # Identify the district number column (e.g., CD119FP or CD118FP)
    cd_col = next(c for c in gdf_ky_cd.columns if c.upper().startswith("CD") and c.upper().endswith("FP"))
    gdf_ky_cd["District_Num"] = gdf_ky_cd[cd_col].astype(int)
    gdf_ky_cd = gdf_ky_cd[["District_Num", "geometry"]].to_crs(epsg=3089)
    gdf_ky_cd.to_parquet(ky_cd_cache)
    print(f"Cached 6 Kentucky Congressional Districts to: {ky_cd_cache}")

gdf_ky_cd = gpd.read_parquet(ky_cd_cache)

oct_df = monthly_df[monthly_df["Year_Month"] == "2026-10"].sort_values("District_Num").copy()
pct_cols = ["pct_DEM", "pct_REP", "pct_OTH"]
oct_df["leading_party"] = oct_df[pct_cols].idxmax(axis=1).str.replace("pct_", "", regex=False)
oct_df["leading_pct"] = oct_df[pct_cols].max(axis=1)
oct_df["is_majority"] = oct_df["leading_pct"] >= 50.0
oct_df["tier"] = oct_df["is_majority"].map({True: "Majority (≥50%)", False: "Plurality (<50%)"})

map_cd = gdf_ky_cd.merge(oct_df, on="District_Num", how="left")
map_cd["label_pt"] = map_cd.geometry.representative_point()

FILL_COLOR_MAP = {
    ("DEM", True): "#08519c",
    ("DEM", False): "#9ecae1",
    ("REP", True): "#a50f15",
    ("REP", False): "#fc9272",
}
TEXT_COLOR_MAP = {
    ("DEM", True): "white",
    ("DEM", False): "#111111",
    ("REP", True): "white",
    ("REP", False): "#111111",
}

keys = list(zip(map_cd["leading_party"], map_cd["is_majority"]))
map_cd["fill_color"] = [FILL_COLOR_MAP.get(k, "#cccccc") for k in keys]
map_cd["text_color"] = [TEXT_COLOR_MAP.get(k, "#111111") for k in keys]

fig2 = plt.figure(figsize=(16, 10.5), layout="constrained")
gs = fig2.add_gridspec(nrows=2, ncols=1, height_ratios=[2.8, 1.15])

ax_map = fig2.add_subplot(gs.new_subplotspec((0, 0)))
ax_tbl = fig2.add_subplot(gs.new_subplotspec((1, 0)))

map_cd.plot(color=map_cd["fill_color"], linewidth=1.1, edgecolor="#222222", ax=ax_map)

for _, row in map_cd.iterrows():
    pt = row["label_pt"]
    d_num = int(row["District_Num"])
    ax_map.annotate(
        text=f"KY-0{d_num}\n({row['leading_party']} {row['leading_pct']:.1f}%)",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color=row["text_color"],
    )

legend_handles = [
    mpatches.Patch(facecolor="#08519c", edgecolor="#222222", label="DEM Majority (≥50%)"),
    mpatches.Patch(facecolor="#9ecae1", edgecolor="#222222", label="DEM Plurality (<50%)"),
    mpatches.Patch(facecolor="#a50f15", edgecolor="#222222", label="REP Majority (≥50%)"),
    mpatches.Patch(facecolor="#fc9272", edgecolor="#222222", label="REP Plurality (<50%)"),
]
ax_map.legend(
    handles=legend_handles,
    title="Largest Registration Group (October 2026)",
    loc="upper left",
    ncol=2,
    frameon=True,
    facecolor="white",
    edgecolor="#cccccc",
    fontsize=9.5,
    title_fontsize=10.5,
)
ax_map.set_title("Kentucky Congressional Districts: Majority vs. Plurality Party (October 2026)", fontsize=15.5, fontweight="bold", pad=10)
ax_map.axis("off")

# Bottom Table: All 6 Districts Breakdown
tbl_df = pd.DataFrame({
    "District": oct_df["District_Num"].apply(lambda d: f"KY-0{int(d)}"),
    "Registered": oct_df["Registered"].apply(lambda x: f"{int(x):,}"),
    "DEM %": oct_df["pct_DEM"].apply(lambda x: f"{x:.1f}%"),
    "REP %": oct_df["pct_REP"].apply(lambda x: f"{x:.1f}%"),
    "OTH %": oct_df["pct_OTH"].apply(lambda x: f"{x:.1f}%"),
    "Margin (R − D)": (oct_df["pct_REP"] - oct_df["pct_DEM"]).apply(lambda x: f"{x:+.1f} pts"),
    "Status": oct_df["leading_party"] + " " + oct_df["tier"],
})

ax_tbl.axis("off")
ax_tbl.set_title("October 2026 Voter Registration Summary by U.S. House District", fontsize=11.5, fontweight="bold", pad=6)
t = ax_tbl.table(cellText=tbl_df.values, colLabels=tbl_df.columns.tolist(), loc="center", cellLoc="center")
t.auto_set_font_size(False)
t.set_fontsize(9.5)
t.scale(1.0, 1.45)

for (r, c), cell in t.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif c == 6 and r >= 1:
        row_rec = oct_df.iloc[r - 1]
        key = (row_rec["leading_party"], row_rec["is_majority"])
        cell.set_facecolor(FILL_COLOR_MAP.get(key, "#cccccc"))
        cell.get_text().set_color(TEXT_COLOR_MAP.get(key, "#111111"))
        cell.get_text().set_fontweight("bold")

plt.savefig(output_map_img, dpi=300, bbox_inches="tight")
print(f"Saved Congressional District map to: {output_map_img}")
plt.show()
