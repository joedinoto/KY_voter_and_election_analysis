#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:35:34 2026

@author: linuxlaptop
"""

from pathlib import Path
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"
geo_cache_dir = base_dir / "shapefiles"

clean_csv_path = csv_dir / "ky_voter_registration_clean_120_counties.csv"
ky_geo_cache = geo_cache_dir / "ky_counties_500k_3089.parquet"

output_gender_csv = csv_dir / "ky_county_gender_breakdown_2017_2026.csv"
output_trend_img = img_dir / "ky_gender_registration_trends_2017_2026.png"
output_map_img = img_dir / "ky_county_gender_gap_map_2026_10.png"

# 2. Load master 120-county CSV and deduplicate to regular monthly reports
raw_df = pd.read_csv(clean_csv_path, dtype={"County_Code": str})
monthly_df = (
    raw_df.sort_values(["Year_Month", "Is_Election_Snapshot", "Report_Date"], ascending=[True, True, False])
          .drop_duplicates(subset=["Year_Month", "County_Code"], keep="first")
          .sort_values(["Year_Month", "County_Code"])
          .copy()
)

monthly_df["Unspecified"] = (monthly_df["Registered"] - (monthly_df["Male"] + monthly_df["Female"])).clip(lower=0)
monthly_df["Female_Pct"] = (monthly_df["Female"] / monthly_df["Registered"]) * 100
monthly_df["Male_Pct"] = (monthly_df["Male"] / monthly_df["Registered"]) * 100
monthly_df["Gender_Gap_Pct"] = monthly_df["Female_Pct"] - monthly_df["Male_Pct"]

# --- PART A: Statewide Time-Series Analysis (2017–2026) ---
statewide = (
    monthly_df.groupby("Year_Month")[["Male", "Female", "Unspecified", "Registered"]]
    .sum()
    .reset_index()
)
statewide["Date"] = pd.to_datetime(statewide["Year_Month"] + "-01")
statewide["Female_Pct"] = (statewide["Female"] / statewide["Registered"]) * 100
statewide["Male_Pct"] = (statewide["Male"] / statewide["Registered"]) * 100
statewide["Unspec_Pct"] = (statewide["Unspecified"] / statewide["Registered"]) * 100
statewide["Gap_Pct"] = statewide["Female_Pct"] - statewide["Male_Pct"]
statewide["Gap_Voters"] = statewide["Female"] - statewide["Male"]

print("=== Kentucky Statewide Gender Registration Snapshots (2017–2026) ===")
snaps = statewide[statewide["Year_Month"].str.endswith("-01") | (statewide["Year_Month"] == "2017-02") | (statewide["Year_Month"] == "2026-10")]
print(snaps[["Year_Month", "Female", "Male", "Unspecified", "Female_Pct", "Male_Pct", "Gap_Pct"]].to_string(index=False))

# Plot 2-Panel Statewide Gender Trend Chart
plt.style.use("seaborn-v0_8-whitegrid")
fig1, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8.5), dpi=150, sharex=True, gridspec_kw={"height_ratios": [2.0, 1.1]})

ax1.plot(statewide["Date"], statewide["Female_Pct"], color="#7b3294", linewidth=2.5, label="Female (%)")
ax1.plot(statewide["Date"], statewide["Male_Pct"], color="#008837", linewidth=2.5, label="Male (%)")
ax1.axhline(50, color="gray", linestyle="--", linewidth=1.0, alpha=0.6)

ax1.set_title("Kentucky Statewide Voter Registration by Gender (2017–2026)", fontsize=14.5, fontweight="bold", pad=12)
ax1.set_ylabel("Share of Registered Voters (%)", fontsize=11)
ax1.set_ylim(44, 55)
ax1.legend(loc="upper right", frameon=True, fontsize=10.5)

# Bottom panel: Female minus Male gap (percentage points)
ax2.fill_between(statewide["Date"], 0, statewide["Gap_Pct"], color="#7b3294", alpha=0.25)
ax2.plot(statewide["Date"], statewide["Gap_Pct"], color="#7b3294", linewidth=2.2, label="Female − Male Gap (pct pts)")
ax2.set_title("Gender Registration Gap (Female % minus Male %)", fontsize=12, fontweight="bold", pad=8)
ax2.set_ylabel("Gap (Pct Pts)", fontsize=11)
ax2.set_xlabel("Year", fontsize=11)
ax2.set_ylim(0, 6.5)
ax2.xaxis.set_major_locator(mdates.YearLocator())
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

plt.figtext(0.01, 0.01, "Source: Kentucky State Board of Elections Monthly Registration Statistics (2017–2026)", fontsize=8.5, color="dimgray")
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig(output_trend_img)
print(f"\nSaved statewide gender trend chart to: {output_trend_img}")
plt.show()

# --- PART B: County-Level Gender Gap Map (October 2026 vs. February 2017) ---
df_2017 = monthly_df[monthly_df["Year_Month"] == "2017-02"][["County_Code", "County_Name", "Female_Pct", "Male_Pct", "Gender_Gap_Pct"]].copy()
df_2026 = monthly_df[monthly_df["Year_Month"] == "2026-10"][["County_Code", "County_Name", "Registered", "Female", "Male", "Unspecified", "Female_Pct", "Male_Pct", "Gender_Gap_Pct"]].copy()

county_gender = df_2026.merge(df_2017, on=["County_Code", "County_Name"], suffixes=("_2026", "_2017"))
county_gender["Gap_Shift_2017_2026"] = county_gender["Gender_Gap_Pct_2026"] - county_gender["Gender_Gap_Pct_2017"]
county_gender["join_name"] = county_gender["County_Name"].str.upper().str.strip()
county_gender.sort_values("Gender_Gap_Pct_2026", ascending=False).to_csv(output_gender_csv, index=False)
print(f"Saved 120-county gender breakdown CSV to: {output_gender_csv}")

# Load cached Kentucky shapefile
gdf_ky = gpd.read_parquet(ky_geo_cache)
gdf_ky["join_name"] = gdf_ky["NAME"].str.upper().str.strip()
map_df = gdf_ky.merge(county_gender, on="join_name", how="left")
map_df["label_pt"] = map_df.geometry.representative_point()

fig2 = plt.figure(figsize=(16, 11.2), layout="constrained")
gs = fig2.add_gridspec(nrows=2, ncols=2, height_ratios=[3.1, 1.1])

ax_map = fig2.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_tbl1 = fig2.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl2 = fig2.add_subplot(gs.new_subplotspec((1, 1)))

max_abs_gap = max(abs(map_df["Gender_Gap_Pct_2026"].min()), abs(map_df["Gender_Gap_Pct_2026"].max()))
norm = mcolors.TwoSlopeNorm(vmin=-max_abs_gap, vcenter=0.0, vmax=max_abs_gap)
cmap = plt.get_cmap("PRGn")  # Green = Male majority, White = 0 gap, Purple = Female majority

map_df.plot(
    column="Gender_Gap_Pct_2026",
    cmap=cmap,
    norm=norm,
    linewidth=0.5,
    edgecolor="#333333",
    ax=ax_map,
)

for pt, val in zip(map_df["label_pt"], map_df["Gender_Gap_Pct_2026"]):
    txt_col = "white" if abs(val) > (max_abs_gap * 0.55) else "#111111"
    sign = "+" if val > 0 else ""
    ax_map.annotate(
        text=f"{sign}{val:.1f}",
        xy=(pt.x, pt.y),
        ha="center",
        va="center",
        fontsize=6.0,
        fontweight="bold",
        color=txt_col,
    )

sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm._A = []
cbar_ax = fig2.add_axes([0.06, 0.76, 0.24, 0.022])
cbar = fig2.colorbar(sm, cax=cbar_ax, orientation="horizontal")
cbar.set_label("Gender Gap (Female % − Male %):  ← More Male  |  More Female →", fontsize=8.8, fontweight="bold")
cbar.ax.tick_params(labelsize=8.5)

ax_map.set_title(
    "Kentucky County Voter Registration Gender Gap (October 2026)\n"
    "(Female % minus Male % of Registered Voters across All 120 Counties)",
    fontsize=15.5,
    fontweight="bold",
    pad=10,
)
ax_map.axis("off")

# Bottom Left Table: Highest Female-Registration Counties
top_fem = county_gender.sort_values("Gender_Gap_Pct_2026", ascending=False).head(6)
t1_df = pd.DataFrame({
    "County": top_fem["County_Name"],
    "Female %": top_fem["Female_Pct_2026"].apply(lambda x: f"{x:.1f}%"),
    "Male %": top_fem["Male_Pct_2026"].apply(lambda x: f"{x:.1f}%"),
    "Gap (F − M)": top_fem["Gender_Gap_Pct_2026"].apply(lambda x: f"{x:+.1f} pts"),
})

ax_tbl1.axis("off")
ax_tbl1.set_title("Largest Female Registration Advantages (October 2026)", fontsize=11.5, fontweight="bold", pad=6)
t1 = ax_tbl1.table(cellText=t1_df.values, colLabels=t1_df.columns.tolist(), loc="center", cellLoc="center")
t1.auto_set_font_size(False)
t1.set_fontsize(9.0)
t1.scale(1.0, 1.35)
for (r, c), cell in t1.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

# Bottom Right Table: Counties Where Male Registration Exceeds (or Nearest) Female
top_male = county_gender.sort_values("Gender_Gap_Pct_2026", ascending=True).head(6)
t2_df = pd.DataFrame({
    "County": top_male["County_Name"],
    "Female %": top_male["Female_Pct_2026"].apply(lambda x: f"{x:.1f}%"),
    "Male %": top_male["Male_Pct_2026"].apply(lambda x: f"{x:.1f}%"),
    "Gap (F − M)": top_male["Gender_Gap_Pct_2026"].apply(lambda x: f"{x:+.1f} pts"),
})

ax_tbl2.axis("off")
ax_tbl2.set_title("Lowest Female / Highest Male Registration Counties (October 2026)", fontsize=11.5, fontweight="bold", pad=6)
t2 = ax_tbl2.table(cellText=t2_df.values, colLabels=t2_df.columns.tolist(), loc="center", cellLoc="center")
t2.auto_set_font_size(False)
t2.set_fontsize(9.0)
t2.scale(1.0, 1.35)
for (r, c), cell in t2.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

plt.savefig(output_map_img, dpi=300, bbox_inches="tight")
print(f"Saved county gender gap map to: {output_map_img}")
plt.show()
