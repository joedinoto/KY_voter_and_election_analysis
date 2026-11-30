#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:39:52 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.ticker as mtick

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
data_dir = base_dir / "data"
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

clean_120_csv = csv_dir / "ky_voter_registration_clean_120_counties.csv"
full_turnout_csv = csv_dir / "ky_2026p_turnout_by_party_age_sex_full.csv"
general_turnout_csv = csv_dir / "ky_2026_turnout_merged_120_counties.csv"

out_precinct_csv = csv_dir / "woodford_precincts_2017_vs_2026.csv"
out_img_path = img_dir / "woodford_county_deep_dive_2017_2026.png"

# 2. Load 120-county master registration data (2017–2026)
reg_df = pd.read_csv(clean_120_csv, dtype={"County_Code": str})
reg_df["Date"] = pd.to_datetime(reg_df["Report_Date"], format="mixed")


other_cols = [c for c in ("Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty") if c in reg_df.columns]
reg_df["DEM"] = reg_df["Dem"]
reg_df["REP"] = reg_df["Rep"]
reg_df["OTH"] = reg_df[other_cols].sum(axis=1)

# Deduplicate monthly non-election snapshots cleanly
monthly_df = (
    reg_df.sort_values(["Is_Election_Snapshot", "Date"], ascending=[True, True])
    .drop_duplicates(subset=["County_Name", "Year_Month"], keep="first")
    .copy()
)
monthly_df["pct_DEM"] = (monthly_df["DEM"] / monthly_df["Registered"]) * 100
monthly_df["pct_REP"] = (monthly_df["REP"] / monthly_df["Registered"]) * 100
monthly_df["pct_OTH"] = (monthly_df["OTH"] / monthly_df["Registered"]) * 100
monthly_df["Margin_R_minus_D"] = monthly_df["pct_REP"] - monthly_df["pct_DEM"]

woodford_ts = monthly_df[monthly_df["County_Name"].str.upper() == "WOODFORD"].sort_values("Date").copy()

# Compute Statewide monthly benchmarks
sw_ts = (
    monthly_df.groupby("Date")[["DEM", "REP", "OTH", "Registered"]]
    .sum()
    .reset_index()
    .sort_values("Date")
)
sw_ts["pct_DEM"] = (sw_ts["DEM"] / sw_ts["Registered"]) * 100
sw_ts["pct_REP"] = (sw_ts["REP"] / sw_ts["Registered"]) * 100
sw_ts["pct_OTH"] = (sw_ts["OTH"] / sw_ts["Registered"]) * 100

# 3. Parse 'WOODFORD COUNTY' precinct sheets from Feb 2017 and Oct 2026 Excel files
excel_files = sorted(list(data_dir.glob("*.xls")) + list(data_dir.glob("*.xlsx")))
file_2017 = next(f for f in excel_files if f.name.startswith("2017-02"))
oct_2026_candidates = [f for f in excel_files if ("2026-10" in f.name or ("october" in f.name.lower() and "2026" in f.name.lower())) and "general" not in f.name.lower()]
file_2026 = oct_2026_candidates[-1]

def parse_woodford_precincts(xls_path, snapshot_label):
    raw = pd.read_excel(xls_path, sheet_name="WOODFORD COUNTY", header=None)
    header_idx = None
    for idx, row in raw.iterrows():
        row_strs = [str(v).strip().lower() for v in row.values]
        if "dem" in row_strs and "rep" in row_strs:
            header_idx = idx
            break

    df_p = raw.iloc[header_idx + 1:].copy()
    cols = [str(c).strip() for c in raw.iloc[header_idx].values]
    cols[0] = "Precinct"
    cols[1] = "District_Code"
    df_p.columns = cols

    df_p = df_p.dropna(subset=["Precinct"]).copy()
    df_p["Precinct"] = df_p["Precinct"].astype(str).str.strip()

    # Keep actual precinct rows (exclude magistrate subtotals & county totals)
    df_p = df_p[~df_p["Precinct"].str.lower().str.contains("total|magistrate|county", na=False)].copy()
    df_p = df_p[df_p["District_Code"].notna()].copy()

    num_cols = [c for c in df_p.columns if c not in ("Precinct", "District_Code") and c != "nan" and not c.lower().startswith("unnamed")]
    for c in num_cols:
        df_p[c] = pd.to_numeric(df_p[c].astype(str).str.replace(",", "", regex=False), errors="coerce").fillna(0)

    p_other = [c for c in ("Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty") if c in df_p.columns]
    df_p["Snapshot"] = snapshot_label
    df_p["OTH"] = df_p[p_other].sum(axis=1)
    df_p["pct_DEM"] = (df_p["Dem"] / df_p["Registered"]) * 100
    df_p["pct_REP"] = (df_p["Rep"] / df_p["Registered"]) * 100
    df_p["pct_OTH"] = (df_p["OTH"] / df_p["Registered"]) * 100
    df_p["Margin_R_minus_D"] = df_p["pct_REP"] - df_p["pct_DEM"]
    df_p["Precinct_Code"] = df_p["Precinct"].str.split().str[0]
    return df_p[["Snapshot", "Precinct_Code", "Precinct", "District_Code", "Registered", "Dem", "Rep", "OTH", "pct_DEM", "pct_REP", "pct_OTH", "Margin_R_minus_D"] + [c for c in p_other if c in df_p.columns]]

p_2017 = parse_woodford_precincts(file_2017, "2017-02")
p_2026 = parse_woodford_precincts(file_2026, "2026-10")

precinct_combined = pd.concat([p_2017, p_2026], ignore_index=True)
precinct_combined.to_csv(out_precinct_csv, index=False)

print("=== Woodford County Summary: February 2017 vs. October 2026 ===")
for snap, sub in precinct_combined.groupby("Snapshot"):
    tot_r = sub["Registered"].sum()
    d_sum, r_sum, o_sum = sub["Dem"].sum(), sub["Rep"].sum(), sub["OTH"].sum()
    print(f"{snap} ({len(sub)} precincts): Reg={int(tot_r):,} | DEM={d_sum/tot_r*100:.1f}% | REP={r_sum/tot_r*100:.1f}% | OTH={o_sum/tot_r*100:.1f}% | Margin={((r_sum-d_sum)/tot_r*100):+.1f} pts")

if general_turnout_csv.exists():
    gen_df = pd.read_csv(general_turnout_csv)
    w_gen = gen_df[gen_df["County_Name"].str.upper() == "WOODFORD"]
    if not w_gen.empty:
        row_g = w_gen.iloc[0]
        print(f"Nov 3, 2026 General Election Turnout: {int(row_g['Ballots_Cast']):,} / {int(row_g['Registered']):,} ({row_g['Turnout_Pct']:.2f}%)")

# 4. Load 2026 Primary Turnout by Age & Party for Woodford County vs. Statewide
turnout_df = pd.read_csv(full_turnout_csv)
wf_turn = turnout_df[(turnout_df["Geography_Type"] == "County") & (turnout_df["Geography_Name"].str.upper() == "WOODFORD")].copy()
sw_turn = turnout_df[turnout_df["Geography_Type"] == "Statewide"].copy()

wf_age = wf_turn[(wf_turn["Age_Group"] != "Total") & (wf_turn["Sex"] == "All")].reset_index(drop=True)
sw_age = sw_turn[(sw_turn["Age_Group"] != "Total") & (sw_turn["Sex"] == "All")].reset_index(drop=True)

def clean_age(lbl):
    m = re.search(r"\((.*?)\)", str(lbl))
    return m.group(1) if m else str(lbl)

age_labels = [clean_age(x) for x in wf_age["Age_Group"]]
wf_age["Calc_Dem_Pct"] = (wf_age["Dem_Voted"] / wf_age["Dem_Reg"]) * 100
wf_age["Calc_Rep_Pct"] = (wf_age["Rep_Voted"] / wf_age["Rep_Reg"]) * 100
wf_age["Calc_Oth_Pct"] = (wf_age["Other_Voted"] / wf_age["Other_Reg"]) * 100
sw_age["Calc_Tot_Pct"] = (sw_age["Total_Voted"] / sw_age["Total_Reg"]) * 100

# 5. Build 4-Panel Woodford County Deep-Dive Figure
plt.style.use("seaborn-v0_8-whitegrid")
fig, axes = plt.subplots(2, 2, figsize=(17.0, 12.2), layout="constrained")
ax1, ax2, ax3, ax4 = axes.flatten()

# --- Panel 1: Woodford County Registration Trends (2017–2026) vs Statewide ---
ax1.plot(woodford_ts["Date"], woodford_ts["pct_DEM"], color="#08519c", linewidth=2.4, label="Woodford DEM %")
ax1.plot(woodford_ts["Date"], woodford_ts["pct_REP"], color="#a50f15", linewidth=2.4, label="Woodford REP %")
ax1.plot(woodford_ts["Date"], woodford_ts["pct_OTH"], color="#525252", linewidth=2.2, label="Woodford Other/Ind %")

ax1.plot(sw_ts["Date"], sw_ts["pct_DEM"], color="#08519c", linestyle="--", linewidth=1.2, alpha=0.65, label="KY Statewide DEM %")
ax1.plot(sw_ts["Date"], sw_ts["pct_REP"], color="#a50f15", linestyle="--", linewidth=1.2, alpha=0.65, label="KY Statewide REP %")

ax1.set_title("1. Woodford County Registration Share (2017–2026) vs. KY Statewide", fontsize=12.0, fontweight="bold", pad=8)
ax1.set_ylabel("Share of Registered Voters (%)", fontsize=10.5)
ax1.set_ylim(0, 62)
ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax1.xaxis.set_major_locator(mdates.YearLocator())
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax1.legend(loc="upper right", ncol=2, fontsize=8.5, frameon=True)

# --- Panel 2: Bluegrass Suburban Peer Comparison (Margin REP % - DEM %) ---
peers = ["WOODFORD", "FAYETTE", "FRANKLIN", "SCOTT", "JESSAMINE", "MERCER", "ANDERSON"]
peer_styles = {
    "WOODFORD": ("#111111", 3.0, "-"),
    "FAYETTE": ("#08519c", 1.8, "-"),
    "FRANKLIN": ("#3182bd", 1.6, "--"),
    "SCOTT": ("#fb6a4a", 1.6, "-"),
    "JESSAMINE": ("#de2d26", 1.6, "--"),
    "MERCER": ("#a50f15", 1.5, ":"),
    "ANDERSON": ("#756bb1", 1.5, "-."),
}

for p_name in peers:
    sub_p = monthly_df[monthly_df["County_Name"].str.upper() == p_name].sort_values("Date")
    col, lw, ls = peer_styles[p_name]
    ax2.plot(sub_p["Date"], sub_p["Margin_R_minus_D"], color=col, linewidth=lw, linestyle=ls, label=p_name.title())

ax2.axhline(0, color="#444444", linewidth=1.0, linestyle="-")
ax2.set_title("2. Bluegrass Region Partisan Margin Swing (REP % minus DEM %)", fontsize=12.0, fontweight="bold", pad=8)
ax2.set_ylabel("Partisan Margin (Percentage Points)", fontsize=10.5)
ax2.xaxis.set_major_locator(mdates.YearLocator())
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax2.legend(loc="upper left", ncol=2, fontsize=8.8, frameon=True)

# --- Panel 3: Woodford County 2026 Primary Turnout by Age Group & Party ---
x = np.arange(len(age_labels))
w = 0.25

b1 = ax3.bar(x - w, wf_age["Calc_Dem_Pct"], width=w, color="#08519c", edgecolor="#222222", linewidth=0.6, label="Woodford DEM %")
b2 = ax3.bar(x, wf_age["Calc_Rep_Pct"], width=w, color="#a50f15", edgecolor="#222222", linewidth=0.6, label="Woodford REP %")
b3 = ax3.bar(x + w, wf_age["Calc_Oth_Pct"], width=w, color="#737373", edgecolor="#222222", linewidth=0.6, label="Woodford Other/Ind %")
ax3.plot(x, sw_age["Calc_Tot_Pct"], color="#111111", marker="o", linewidth=1.8, linestyle="--", label="KY Overall Cohort Avg")

for bars in (b1, b2, b3):
    for bar in bars:
        h = bar.get_height()
        ax3.annotate(
            f"{h:.0f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 2),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=7.2,
            fontweight="bold",
)
ax3.set_title("3. Woodford County 2026 Primary Turnout by Age Cohort & Party", fontsize=12.0, fontweight="bold", pad=8)
ax3.set_xticks(x)
ax3.set_xticklabels(age_labels, fontsize=9.8, fontweight="bold")
ax3.set_xlabel("Age Cohort", fontsize=10.5)
ax3.set_ylabel("Turnout Rate (%)", fontsize=10.5)
ax3.set_ylim(0, max(58, wf_age[["Calc_Dem_Pct", "Calc_Rep_Pct"]].max().max() + 8))
ax3.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax3.legend(loc="upper left", fontsize=8.6, frameon=True)

# --- Panel 4: Woodford County Precinct Partisan Margins (October 2026) ---
p26_sorted = p_2026.sort_values("Margin_R_minus_D", ascending=True).reset_index(drop=True)
bar_colors = ["#a50f15" if m > 0 else "#08519c" for m in p26_sorted["Margin_R_minus_D"]]

ax4.barh(p26_sorted["Precinct"], p26_sorted["Margin_R_minus_D"], color=bar_colors, edgecolor="#222222", linewidth=0.5, height=0.72)
ax4.axvline(0, color="#222222", linewidth=0.9)

for idx, row in p26_sorted.iterrows():
    m = row["Margin_R_minus_D"]
    offset = 0.6 if m >= 0 else -0.6
    ha = "left" if m >= 0 else "right"
    ax4.text(m + offset, idx, f"{m:+.1f}", va="center", ha=ha, fontsize=7.5, fontweight="bold", color="#222222")

xlim_max = max(abs(p26_sorted["Margin_R_minus_D"].min()), abs(p26_sorted["Margin_R_minus_D"].max())) + 7
ax4.set_xlim(-xlim_max, xlim_max)
ax4.set_title("4. Woodford County Precinct Partisan Margin (Oct 2026: REP % − DEM %)", fontsize=12.0, fontweight="bold", pad=8)
ax4.set_xlabel("Partisan Registration Margin (← DEM Lead  |  REP Lead →)", fontsize=10.5)
ax4.tick_params(axis="y", labelsize=8.0)

fig.suptitle(
    "Woodford County, Kentucky: Longitudinal Registration, Regional Context, Demographics & Precinct Profile (2017–2026)",
    fontsize=15.5,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved 4-panel Woodford County deep-dive chart to: {out_img_path}")
plt.show()

