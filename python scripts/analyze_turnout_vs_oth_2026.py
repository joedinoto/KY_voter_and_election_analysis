#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:32:59 2026

@author: linuxlaptop
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

clean_reg_csv = csv_dir / "ky_voter_registration_clean_120_counties.csv"
turnout_csv = csv_dir / "ky_nov_2026_turnout_by_county.csv"

output_img_path = img_dir / "ky_2026_turnout_vs_oth_scatter.png"

# 2. Load October 2026 registration data (with individual Ind, Other, Minor columns)
reg_df = pd.read_csv(clean_reg_csv, dtype={"County_Code": str})
oct_df = (
    reg_df[reg_df["Year_Month"] == "2026-10"]
    .sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
    .drop_duplicates(subset=["County_Code"], keep="first")
    .copy()
)
oct_df["join_name"] = oct_df["County_Name"].str.upper().str.strip()

minor_cols = ["Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
all_oth_cols = ["Ind", "Other"] + minor_cols

oct_df["OTH"] = oct_df[all_oth_cols].sum(axis=1)
oct_df["pct_DEM"] = (oct_df["Dem"] / oct_df["Registered"]) * 100
oct_df["pct_REP"] = (oct_df["Rep"] / oct_df["Registered"]) * 100
oct_df["pct_OTH"] = (oct_df["OTH"] / oct_df["Registered"]) * 100
oct_df["pct_Ind"] = (oct_df["Ind"] / oct_df["Registered"]) * 100
oct_df["pct_Other_Only"] = (oct_df["Other"] / oct_df["Registered"]) * 100

# Identify stronghold category for coloring
pct_cols = ["pct_DEM", "pct_REP", "pct_OTH"]
oct_df["leading_party"] = oct_df[pct_cols].idxmax(axis=1).str.replace("pct_", "", regex=False)
oct_df["leading_pct"] = oct_df[pct_cols].max(axis=1)
oct_df["tier"] = oct_df["leading_pct"].apply(lambda x: "Majority (≥50%)" if x >= 50.0 else "Plurality (<50%)")
oct_df["Stronghold"] = oct_df["leading_party"] + " " + oct_df["tier"]

# Load November 2026 turnout data
turnout_df = pd.read_csv(turnout_csv, dtype=str)
turnout_df.columns = [c.replace("+AF8-", "_").strip() for c in turnout_df.columns]
turnout_df["join_name"] = turnout_df["County_Name"].str.upper().str.strip()
turnout_df["Ballots_Cast"] = pd.to_numeric(turnout_df["Ballots_Cast"].str.replace(",", "", regex=False), errors="coerce")

# Merge on county name
df = oct_df.merge(turnout_df[["join_name", "Ballots_Cast"]], on="join_name", how="inner")
df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100

# 3. Compute Correlations
r_oth, p_oth = stats.pearsonr(df["pct_OTH"], df["Turnout_Pct"])
rho_oth, sp_oth = stats.spearmanr(df["pct_OTH"], df["Turnout_Pct"])

r_ind, p_ind = stats.pearsonr(df["pct_Ind"], df["Turnout_Pct"])
r_other_only, p_other_only = stats.pearsonr(df["pct_Other_Only"], df["Turnout_Pct"])

print("=== Correlation with November 2026 County Turnout (%) ===")
print(f"Combined OTH Share (%):   Pearson r = {r_oth:+.3f} (p = {p_oth:.4f}) | Spearman rho = {rho_oth:+.3f}")
print(f"Independent (Ind) Only:   Pearson r = {r_ind:+.3f} (p = {p_ind:.4f})")
print(f"Other Only:               Pearson r = {r_other_only:+.3f} (p = {p_other_only:.4f})")

print("\n=== Top 5 Highest OTH-Share Counties ===")
print(df.sort_values("pct_OTH", ascending=False)[["County_Name", "pct_OTH", "pct_Ind", "pct_Other_Only", "Turnout_Pct"]].head(5).to_string(index=False))

# 4. Build OTH-Share Tier Table
bins = (0, 6.0, 8.0, 10.0, 100.0)
tier_labels = ["Under 6.0% OTH", "6.0% – 7.9% OTH", "8.0% – 9.9% OTH", "10.0%+ OTH"]
df["OTH_Tier"] = pd.cut(df["pct_OTH"], bins=bins, labels=tier_labels, right=False)

tier_rows = []
for lbl in tier_labels:
    sub = df[df["OTH_Tier"] == lbl]
    if sub.empty:
        continue
    reg_sum = sub["Registered"].sum()
    cast_sum = sub["Ballots_Cast"].sum()
    tier_rows.append({
        "Non-Major (OTH) Share Tier": lbl,
        "Counties": f"{len(sub)}",
        "Registered Voters": f"{int(reg_sum):,}",
        "Ballots Cast": f"{int(cast_sum):,}",
        "Aggregate Turnout": f"{(cast_sum / reg_sum) * 100:.2f}%",
        "Mean County Turnout": f"{sub['Turnout_Pct'].mean():.2f}%",
    })

tier_df = pd.DataFrame(tier_rows)

# 5. Create 2-Row Figure (Top = 2 Scatter Panels, Bottom = OTH Tier Table)
plt.style.use("seaborn-v0_8-whitegrid")
fig = plt.figure(figsize=(16, 10.2), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[2.8, 0.95])

ax_left = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_right = fig.add_subplot(gs.new_subplotspec((0, 1)), sharey=ax_left)
ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0), colspan=2))

COLOR_MAP = {
    "DEM Majority (≥50%)": "#08519c",
    "DEM Plurality (<50%)": "#9ecae1",
    "REP Majority (≥50%)": "#a50f15",
    "REP Plurality (<50%)": "#fc9272",
}

highlight_counties = {"JEFFERSON", "FAYETTE", "BOONE", "KENTON", "CAMPBELL", "HARDIN", "CHRISTIAN", "OLDHAM", "WARREN"}

# --- Left Panel: Combined OTH Share vs. Turnout ---
for sh in ("DEM Majority (≥50%)", "DEM Plurality (<50%)", "REP Plurality (<50%)", "REP Majority (≥50%)"):
    sub = df[df["Stronghold"] == sh]
    if sub.empty:
        continue
    ax_left.scatter(
        sub["pct_OTH"],
        sub["Turnout_Pct"],
        c=COLOR_MAP.get(sh, "#777777"),
        edgecolors="#222222",
        linewidth=0.6,
        s=55,
        alpha=0.9,
        label=sh,
        zorder=3,
    )

slope, intercept, _, _, _ = stats.linregress(df["pct_OTH"], df["Turnout_Pct"])
x_vals = np.linspace(df["pct_OTH"].min() - 0.5, df["pct_OTH"].max() + 0.5, 100)
ax_left.plot(x_vals, intercept + slope * x_vals, color="#333333", linestyle="--", linewidth=2.0, zorder=4)

for _, row in df[df["join_name"].isin(highlight_counties)].iterrows():
    ax_left.annotate(
        row["County_Name"].title(),
        xy=(row["pct_OTH"], row["Turnout_Pct"]),
        xytext=(4, 4),
        textcoords="offset points",
        fontsize=8.0,
        fontweight="bold",
        color="#222222",
    )

sig_text = "statistically significant" if p_oth < 0.05 else "not significant"
ax_left.text(
    0.04, 0.95,
    f"Pearson r = {r_oth:+.3f} (p = {p_oth:.4f}, {sig_text})\n"
    f"Spearman ρ = {rho_oth:+.3f} | Slope = {slope:+.2f}% turnout per 1% OTH",
    transform=ax_left.transAxes,
    va="top",
    ha="left",
    fontsize=9.2,
    fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#bbbbbb", alpha=0.92),
)

ax_left.set_title("Turnout vs. Combined Non-Major Share (Ind + Other + Minor)", fontsize=12.0, fontweight="bold", pad=10)
ax_left.set_xlabel("Combined Non-Major (OTH) Registration Share (% — Oct 2026)", fontsize=11)
ax_left.set_ylabel("November 2026 Voter Turnout (%)", fontsize=11)
ax_left.legend(loc="lower right", frameon=True, fontsize=8.8, title="County Stronghold Type", title_fontsize=9.5)

# --- Right Panel: Independent (Ind) vs. Other Only ---
ax_right.scatter(
    df["pct_Ind"],
    df["Turnout_Pct"],
    color="#2ca02c",
    edgecolors="#222222",
    linewidth=0.5,
    s=48,
    alpha=0.85,
    label=f"Independent (Ind) Only (r = {r_ind:+.3f}, p = {p_ind:.3f})",
)
ax_right.scatter(
    df["pct_Other_Only"],
    df["Turnout_Pct"],
    color="#7f7f7f",
    marker="s",
    edgecolors="#222222",
    linewidth=0.5,
    s=44,
    alpha=0.85,
    label=f"Other Only (r = {r_other_only:+.3f}, p = {p_other_only:.3f})",
)

s_ind, i_ind, _, _, _ = stats.linregress(df["pct_Ind"], df["Turnout_Pct"])
x_ind = np.linspace(df["pct_Ind"].min(), df["pct_Ind"].max(), 100)
ax_right.plot(x_ind, i_ind + s_ind * x_ind, color="#1b7837", linestyle="--", linewidth=1.8)

s_oth, i_oth, _, _, _ = stats.linregress(df["pct_Other_Only"], df["Turnout_Pct"])
x_oth = np.linspace(df["pct_Other_Only"].min(), df["pct_Other_Only"].max(), 100)
ax_right.plot(x_oth, i_oth + s_oth * x_oth, color="#4d4d4d", linestyle=":", linewidth=1.8)

ax_right.set_title("Breakdown: Independent (Ind) vs. Other Registration Share", fontsize=12.0, fontweight="bold", pad=10)
ax_right.set_xlabel("Share of Registered Voters (% — Oct 2026)", fontsize=11)
ax_right.legend(loc="lower right", frameon=True, fontsize=9.2)

fig.suptitle(
    "Kentucky County Voter Turnout vs. Independent & Unaffiliated Registration (November 3, 2026)",
    fontsize=15.0,
    fontweight="bold",
)

# --- Bottom Panel: OTH Share Tier Table ---
ax_tbl.axis("off")
ax_tbl.set_title("November 2026 Turnout Grouped by County Non-Major (OTH) Registration Share", fontsize=11.5, fontweight="bold", pad=6)

tbl = ax_tbl.table(
    cellText=tier_df.values,
    colLabels=tier_df.columns.tolist(),
    loc="center",
    cellLoc="center",
)
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.5)
tbl.scale(1.0, 1.45)

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved OTH turnout analysis chart to: {output_img_path}")
plt.show()
