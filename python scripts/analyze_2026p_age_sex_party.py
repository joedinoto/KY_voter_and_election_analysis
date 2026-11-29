#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:10:53 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

full_csv = csv_dir / "ky_2026p_turnout_by_party_age_sex_full.csv"
out_summary_csv = csv_dir / "ky_2026p_statewide_age_sex_party_summary.csv"
out_img_path = img_dir / "ky_2026p_turnout_by_age_sex_party.png"

# 2. Load statewide demographic rows directly (no hardcoded age-label assumptions)
df = pd.read_csv(full_csv)
sw = df[df["Geography_Type"] == "Statewide"].copy()

print("Unique Age_Group values in Statewide:")
print(sw[["Age_Group", "Sex", "Total_Reg", "Total_Voted"]].to_string(index=False))

# Keep all non-Total age group rows in exact order of appearance
age_all = sw[(sw["Age_Group"] != "Total") & (sw["Sex"] == "All")].reset_index(drop=True)
age_list = age_all["Age_Group"].tolist()

# Clean short x-axis labels (e.g., 'Age Group 1 (17-24)' -> '17-24')
def clean_age_label(lbl):
    m = re.search(r"\((.*?)\)", str(lbl))
    return m.group(1) if m else str(lbl)

short_labels = [clean_age_label(lbl) for lbl in age_list]

fem_df = (
    sw[(sw["Age_Group"].isin(age_list)) & (sw["Sex"] == "Females")]
    .set_index("Age_Group")
    .reindex(age_list)
    .reset_index()
)
male_df = (
    sw[(sw["Age_Group"].isin(age_list)) & (sw["Sex"] == "Males")]
    .set_index("Age_Group")
    .reindex(age_list)
    .reset_index()
)

# Compute exact percentages from raw counts
for sub in (age_all, fem_df, male_df):
    sub["Calc_Tot_Pct"] = (sub["Total_Voted"] / sub["Total_Reg"]) * 100
    sub["Calc_Dem_Pct"] = (sub["Dem_Voted"] / sub["Dem_Reg"]) * 100
    sub["Calc_Rep_Pct"] = (sub["Rep_Voted"] / sub["Rep_Reg"]) * 100
    sub["Calc_Oth_Pct"] = (sub["Other_Voted"] / sub["Other_Reg"]) * 100

# Save clean summary CSV
summary_export = pd.DataFrame({
    "Age_Bracket": short_labels,
    "Total_Reg": age_all["Total_Reg"],
    "Total_Voted": age_all["Total_Voted"],
    "Total_Turnout_Pct": age_all["Calc_Tot_Pct"].round(2),
    "Dem_Turnout_Pct": age_all["Calc_Dem_Pct"].round(2),
    "Rep_Turnout_Pct": age_all["Calc_Rep_Pct"].round(2),
    "Other_Turnout_Pct": age_all["Calc_Oth_Pct"].round(2),
    "Female_Turnout_Pct": fem_df["Calc_Tot_Pct"].round(2),
    "Male_Turnout_Pct": male_df["Calc_Tot_Pct"].round(2),
    "Fem_minus_Male_Gap": (fem_df["Calc_Tot_Pct"] - male_df["Calc_Tot_Pct"]).round(2),
})
summary_export.to_csv(out_summary_csv, index=False)
print("\n=== Statewide 2026 Primary Turnout by Age Group, Party, and Sex ===")
print(summary_export.to_string(index=False))

# 3. Create 2-Row Figure (Top = 2 Grouped Bar Charts, Bottom = Demographic Table)
plt.style.use("seaborn-v0_8-whitegrid")
fig = plt.figure(figsize=(16.5, 10.5), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[2.7, 1.15])

ax_party = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_sex = fig.add_subplot(gs.new_subplotspec((0, 1)), sharey=ax_party)
ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0), colspan=2))

x = np.arange(len(short_labels))
w_party = 0.26

# --- Top Left: Turnout by Age Group & Party ---
bars_dem = ax_party.bar(x - w_party, age_all["Calc_Dem_Pct"], width=w_party, color="#08519c", edgecolor="#222222", linewidth=0.6, label="Democratic")
bars_rep = ax_party.bar(x, age_all["Calc_Rep_Pct"], width=w_party, color="#a50f15", edgecolor="#222222", linewidth=0.6, label="Republican")
bars_oth = ax_party.bar(x + w_party, age_all["Calc_Oth_Pct"], width=w_party, color="#737373", edgecolor="#222222", linewidth=0.6, label="Other / Ind")

for bars in (bars_dem, bars_rep, bars_oth):
    for bar in bars:
        h = bar.get_height()
        ax_party.annotate(
            f"{h:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
            color="#222222",
        )

ax_party.set_title("Turnout Rate by Age Group & Registered Party", fontsize=12.5, fontweight="bold", pad=10)
ax_party.set_xticks(x)
ax_party.set_xticklabels(short_labels, fontsize=10.5, fontweight="bold")
ax_party.set_xlabel("Age Group", fontsize=11)
ax_party.set_ylabel("Voter Turnout (%)", fontsize=11)
ax_party.set_ylim(0, max(56, age_all[["Calc_Dem_Pct", "Calc_Rep_Pct"]].max().max() + 8))
ax_party.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax_party.legend(loc="upper left", frameon=True, fontsize=9.8)

# --- Top Right: Turnout by Age Group & Sex ---
w_sex = 0.34
bars_fem = ax_sex.bar(x - w_sex / 2, fem_df["Calc_Tot_Pct"], width=w_sex, color="#7b3294", edgecolor="#222222", linewidth=0.6, label="Female")
bars_male = ax_sex.bar(x + w_sex / 2, male_df["Calc_Tot_Pct"], width=w_sex, color="#008837", edgecolor="#222222", linewidth=0.6, label="Male")

for bars in (bars_fem, bars_male):
    for bar in bars:
        h = bar.get_height()
        ax_sex.annotate(
            f"{h:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color="#222222",
        )

ax_sex.set_title("Turnout Rate by Age Group & Sex (Female vs. Male)", fontsize=12.5, fontweight="bold", pad=10)
ax_sex.set_xticks(x)
ax_sex.set_xticklabels(short_labels, fontsize=10.5, fontweight="bold")
ax_sex.set_xlabel("Age Group", fontsize=11)
ax_sex.legend(loc="upper left", frameon=True, fontsize=9.8)

fig.suptitle(
    "Kentucky 2026 Primary Voter Turnout by Age Cohort, Party Affiliation, and Sex",
    fontsize=15.5,
    fontweight="bold",
)

# --- Bottom Panel: Complete Statewide Demographic Summary Table ---
ax_tbl.axis("off")
ax_tbl.set_title("Statewide Turnout Breakdown by Age Group (2026 Primary)", fontsize=11.5, fontweight="bold", pad=6)

tbl_rows = []
for i in range(len(short_labels)):
    tbl_rows.append([
        short_labels[i],
        f"{int(age_all.loc[i, 'Total_Reg']):,}",
        f"{int(age_all.loc[i, 'Total_Voted']):,}",
        f"{age_all.loc[i, 'Calc_Tot_Pct']:.1f}%",
        f"{age_all.loc[i, 'Calc_Dem_Pct']:.1f}%",
        f"{age_all.loc[i, 'Calc_Rep_Pct']:.1f}%",
        f"{age_all.loc[i, 'Calc_Oth_Pct']:.1f}%",
        f"{fem_df.loc[i, 'Calc_Tot_Pct']:.1f}%",
        f"{male_df.loc[i, 'Calc_Tot_Pct']:.1f}%",
        f"{fem_df.loc[i, 'Calc_Tot_Pct'] - male_df.loc[i, 'Calc_Tot_Pct']:+.1f} pts",
    ])

# Statewide All-Ages Total Row
tot_row = sw[(sw["Age_Group"] == "Total") & (sw["Sex"] == "All")].iloc[0]
tot_fem = sw[(sw["Age_Group"] == "Total") & (sw["Sex"] == "Females")].iloc[0]
tot_male = sw[(sw["Age_Group"] == "Total") & (sw["Sex"] == "Males")].iloc[0]


tot_f_pct = (tot_fem["Total_Voted"] / tot_fem["Total_Reg"]) * 100
tot_m_pct = (tot_male["Total_Voted"] / tot_male["Total_Reg"]) * 100

tbl_rows.append([
    "All Ages Total",
    f"{int(tot_row['Total_Reg']):,}",
    f"{int(tot_row['Total_Voted']):,}",
    f"{tot_row['Total_Voted'] / tot_row['Total_Reg'] * 100:.1f}%",
    f"{tot_row['Dem_Voted'] / tot_row['Dem_Reg'] * 100:.1f}%",
    f"{tot_row['Rep_Voted'] / tot_row['Rep_Reg'] * 100:.1f}%",
    f"{tot_row['Other_Voted'] / tot_row['Other_Reg'] * 100:.1f}%",
    f"{tot_f_pct:.1f}%",
    f"{tot_m_pct:.1f}%",
    f"{tot_f_pct - tot_m_pct:+.1f} pts",
])

col_labels = [
    "Age Group", "Registered", "Ballots Cast", "Overall %",
    "DEM %", "REP %", "Other/Ind %", "Female %", "Male %", "F − M Gap"
]

tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.0)
tbl.scale(1.0, 1.38)

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == len(tbl_rows):
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Age/Sex/Party turnout analysis to: {out_img_path}")
plt.show()
