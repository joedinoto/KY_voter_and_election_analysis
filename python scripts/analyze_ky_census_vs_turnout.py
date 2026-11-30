#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 15:26:43 2026

@author: linuxlaptop
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
data_dir = base_dir / "data"
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

census_csv = data_dir / "ACSDT5Y2023.B19013-2026-11-30T221808.csv"
pri_turnout_csv = csv_dir / "ky_2026p_county_party_turnout_merged.csv"
reg_120_csv = csv_dir / "ky_party_registration_by_county_2026-10.csv"

merged_out_csv = csv_dir / "ky_census_and_2026_turnout_120_counties.csv"
out_img_path = img_dir / "ky_census_income_vs_turnout_2026.png"

# Auto-detect the 2026 General Election turnout CSV in output_csv/
gen_candidates = [
    p for p in sorted(csv_dir.glob("*turnout*.csv"))
    if "2026p" not in p.name.lower()
    and "census" not in p.name.lower()
    and "senate" not in p.name.lower()
    and "congressional" not in p.name.lower()
    and "age_sex" not in p.name.lower()
]
gen_turnout_csv = next(iter(gen_candidates), None)
if gen_turnout_csv:
    print(f"Found General Election turnout CSV: {gen_turnout_csv.name}")
else:
    print("Note: General Election turnout CSV not found in output_csv/; plotting 2026 Primary turnout only.")

# 2. Parse transposed data.census.gov CSV (every county is a '!!Estimate' column)
raw_c = pd.read_csv(census_csv)
est_cols = [c for c in raw_c.columns if "!!Estimate" in c and "Kentucky" in c]

records = []
for col in est_cols:
    county_part, _, _ = col.partition("!!")
    county_clean = (
        county_part
        .replace(", Kentucky", "")
        .replace(" County", "")
        .upper()
        .strip()
    )
    first_cell = next(iter(raw_c[col]))
    raw_val = str(first_cell).replace(",", "").replace("$", "").strip()
    inc_val = pd.to_numeric(raw_val, errors="coerce")
    records.append({
        "join_name": county_clean,
        "Median_Household_Income": inc_val,
    })

census_df = pd.DataFrame(records).dropna(subset=["Median_Household_Income"]).drop_duplicates(subset=["join_name"])
print(f"Parsed Median Household Income for {len(census_df)} Kentucky counties!")

# 3. Merge with 2026 Primary Turnout, Oct 2026 Party Registration, and General Turnout (if present)
reg_df = pd.read_csv(reg_120_csv, dtype={"County_Code": str})
reg_df["join_name"] = reg_df["County_Name"].str.upper().str.strip()

pri_df = pd.read_csv(pri_turnout_csv)
pri_df["join_name"] = pri_df["County_Name"].str.upper().str.strip()
pri_df = pri_df.rename(columns={"Total_Pct": "Primary_2026_Turnout_Pct", "Total_Voted": "Primary_2026_Ballots"})

merged = (
    reg_df[["County_Code", "County_Name", "join_name", "Registered", "leading_party", "pct_DEM", "pct_REP", "pct_OTH"]]
    .merge(census_df, on="join_name", how="left")
    .merge(pri_df[["join_name", "Primary_2026_Ballots", "Primary_2026_Turnout_Pct", "Dem_Pct", "Rep_Pct"]], on="join_name", how="left")
)

has_general = False
if gen_turnout_csv and gen_turnout_csv.exists():
    gen_df = pd.read_csv(gen_turnout_csv)
    name_col = next((c for c in gen_df.columns if "county" in c.lower() and "name" in c.lower()), None)
    pct_col = next((c for c in gen_df.columns if "turnout" in c.lower() and "pct" in c.lower()), None)
    if name_col and pct_col:
        gen_df["join_name"] = gen_df[name_col].astype(str).str.upper().str.strip()
        gen_df = gen_df.rename(columns={pct_col: "General_2026_Turnout_Pct"})
        merged = merged.merge(gen_df[["join_name", "General_2026_Turnout_Pct"]], on="join_name", how="left")
        has_general = merged["General_2026_Turnout_Pct"].notna().sum() >= 100

merged.drop(columns=["join_name"]).to_csv(merged_out_csv, index=False)
print(f"Saved merged Census + 2026 Turnout dataset ({len(merged)} counties) -> {merged_out_csv}")

cols_to_show = ["County_Name", "Median_Household_Income", "Primary_2026_Turnout_Pct"]
if has_general:
    cols_to_show.insert(2, "General_2026_Turnout_Pct")

print("\n=== Top 5 Highest Median Household Income Counties in KY ===")
print(merged.sort_values("Median_Household_Income", ascending=False)[cols_to_show].head(5).to_string(index=False))

print("\n=== Bottom 5 Lowest Median Household Income Counties in KY ===")
print(merged.sort_values("Median_Household_Income", ascending=True)[cols_to_show].head(5).to_string(index=False))

# 4. Build Scatter Plot (2 Panels if General Turnout is available, otherwise 1 Wide Panel)
plt.style.use("seaborn-v0_8-whitegrid")

if has_general:
    fig, (ax_gen, ax_pri) = plt.subplots(1, 2, figsize=(16.5, 7.8), layout="constrained")
    panels = [
        (ax_gen, "General_2026_Turnout_Pct", "November 3, 2026 General Election Turnout (%)", "1. Median Household Income vs. Nov 2026 General Turnout"),
        (ax_pri, "Primary_2026_Turnout_Pct", "May 2026 Primary Election Turnout (%)", "2. Median Household Income vs. 2026 Primary Turnout"),
    ]
else:
    fig, ax_pri = plt.subplots(1, 1, figsize=(11.5, 7.5), layout="constrained")
    panels = [
        (ax_pri, "Primary_2026_Turnout_Pct", "May 2026 Primary Election Turnout (%)", "Median Household Income vs. May 2026 Primary Turnout"),
    ]

highlight_counties = {"OLDHAM", "BOONE", "WOODFORD", "FAYETTE", "JEFFERSON", "OWSLEY", "MCCREARY", "MARTIN", "ELLIOTT", "PIKE"}

for ax, y_col, y_label, title in panels:
    sub = merged.dropna(subset=["Median_Household_Income", y_col]).copy()
    x_vals = sub["Median_Household_Income"].values
    y_vals = sub[y_col].values

    slope, intercept = np.polyfit(x_vals, y_vals, 1)
    r_val = float(pd.Series(x_vals).corr(pd.Series(y_vals)))
    r_sq = r_val ** 2

    colors = ["#08519c" if p == "DEM" else "#a50f15" for p in sub["leading_party"]]
    sizes = np.clip(sub["Registered"] / 900, 35, 420)

    ax.scatter(x_vals, y_vals, c=colors, s=sizes, alpha=0.78, edgecolors="#222222", linewidth=0.7, zorder=3)

    x_line = np.linspace(x_vals.min() * 0.95, x_vals.max() * 1.03, 100)
    ax.plot(x_line, slope * x_line + intercept, color="#222222", linestyle="--", linewidth=1.8, zorder=4, label=f"OLS Trend (r = {r_val:+.2f}, R² = {r_sq:.2f})")

    for _, row in sub.iterrows():
        if row["County_Name"].upper().strip() in highlight_counties:
            ax.annotate(
                row["County_Name"].title(),
                xy=(row["Median_Household_Income"], row[y_col]),
                xytext=(5, 4),
                textcoords="offset points",
                fontsize=8.2,
                fontweight="bold",
                color="#111111",
            )

    ax.scatter([], [], c="#08519c", s=70, edgecolors="#222222", label="DEM Leading Reg. (Oct 2026)")
    ax.scatter([], [], c="#a50f15", s=70, edgecolors="#222222", label="REP Leading Reg. (Oct 2026)")

    ax.set_title(title, fontsize=12.5, fontweight="bold", pad=8)
    ax.set_xlabel("Median Household Income (2023 ACS 5-Year, $)", fontsize=10.8)
    ax.set_ylabel(y_label, fontsize=10.8)
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.legend(loc="lower right", fontsize=8.8, frameon=True)

fig.suptitle(
    "Kentucky Counties (N = 120): U.S. Census Median Household Income vs. 2026 Voter Turnout",
    fontsize=15.0,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Census Income vs. Turnout scatter plot to: {out_img_path}")
plt.show()
