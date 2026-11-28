#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 15:30:13 2026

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

party_csv = csv_dir / "ky_party_registration_by_county_2026-10.csv"
turnout_csv = csv_dir / "ky_nov_2026_turnout_by_county.csv"

output_merged_csv = csv_dir / "ky_2026_turnout_vs_party_registration.csv"
output_img_path = img_dir / "ky_2026_turnout_vs_party_scatter.png"

# 2. Load both datasets and clean any UTF-7 underscores ('+AF8-')
party_df = pd.read_csv(party_csv, dtype=str)
party_df.columns = [c.replace("+AF8-", "_").strip() for c in party_df.columns]

turnout_df = pd.read_csv(turnout_csv, dtype=str)
turnout_df.columns = [c.replace("+AF8-", "_").strip() for c in turnout_df.columns]

# Normalize county join keys
party_df["join_name"] = party_df["County_Name"].str.upper().str.strip()
turnout_df["join_name"] = turnout_df["County_Name"].str.upper().str.strip()

# Convert numeric fields cleanly
for col in ("Registered", "DEM", "REP", "OTH", "pct_DEM", "pct_REP", "pct_OTH", "leading_pct"):
    party_df[col] = pd.to_numeric(party_df[col].str.replace(",", "", regex=False), errors="coerce")

turnout_df["Ballots_Cast"] = pd.to_numeric(turnout_df["Ballots_Cast"].str.replace(",", "", regex=False), errors="coerce")

# Merge on normalized county name
df = party_df.merge(
    turnout_df[["join_name", "Ballots_Cast"]],
    on="join_name",
    how="inner"
)
df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100
df["Stronghold"] = df["leading_party"] + " " + df["tier"]

# Save combined dataset
df.sort_values("County_Code").to_csv(output_merged_csv, index=False)
print(f"Merged {len(df)} counties and saved combined CSV to: {output_merged_csv}")

# 3. Compute Pearson & Spearman Correlations
r_rep, p_rep = stats.pearsonr(df["pct_REP"], df["Turnout_Pct"])
r_dem, p_dem = stats.pearsonr(df["pct_DEM"], df["Turnout_Pct"])
r_oth, p_oth = stats.pearsonr(df["pct_OTH"], df["Turnout_Pct"])

print("\n=== Correlation with November 2026 County Turnout (%) ===")
print(f"Republican Share (%): r = {r_rep:+.3f} (p = {p_rep:.4f})")
print(f"Democratic Share (%): r = {r_dem:+.3f} (p = {p_dem:.4f})")
print(f"Other/Ind Share (%):  r = {r_oth:+.3f} (p = {p_oth:.4f})")

# 4. Build Stronghold Turnout Summary Table
stronghold_order = [
    "DEM Majority (≥50%)",
    "DEM Plurality (<50%)",
    "REP Plurality (<50%)",
    "REP Majority (≥50%)",
]

summary_rows = []
for sh in stronghold_order:
    sub = df[df["Stronghold"] == sh]
    if sub.empty:
        continue
    reg_sum = sub["Registered"].sum()
    cast_sum = sub["Ballots_Cast"].sum()
    weighted_turnout = (cast_sum / reg_sum) * 100
    avg_county_turnout = sub["Turnout_Pct"].mean()
    summary_rows.append({
        "Stronghold": sh,
        "Counties": f"{len(sub)}",
        "Registered Voters": f"{int(reg_sum):,}",
        "Ballots Cast": f"{int(cast_sum):,}",
        "Aggregate Turnout": f"{weighted_turnout:.2f}%",
        "Mean County Turnout": f"{avg_county_turnout:.2f}%",
    })

# Statewide total row
total_reg = df["Registered"].sum()
total_cast = df["Ballots_Cast"].sum()
summary_rows.append({
    "Stronghold": "Statewide Total",
    "Counties": f"{len(df)}",
    "Registered Voters": f"{int(total_reg):,}",
    "Ballots Cast": f"{int(total_cast):,}",
    "Aggregate Turnout": f"{(total_cast / total_reg) * 100:.2f}%",
    "Mean County Turnout": f"{df['Turnout_Pct'].mean():.2f}%",
})
summary_table_df = pd.DataFrame(summary_rows)

# 5. Create 2-Row Figure (Top = 2 Side-by-Side Scatter Plots, Bottom = Summary Table)
plt.style.use("seaborn-v0_8-whitegrid")
fig = plt.figure(figsize=(16, 10.2), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[2.8, 1.0])

ax_rep = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_dem = fig.add_subplot(gs.new_subplotspec((0, 1)), sharey=ax_rep)
ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 0), colspan=2))

COLOR_MAP = {
    "DEM Majority (≥50%)": "#08519c",
    "DEM Plurality (<50%)": "#9ecae1",
    "REP Majority (≥50%)": "#a50f15",
    "REP Plurality (<50%)": "#fc9272",
}

highlight_counties = {"JEFFERSON", "FAYETTE", "OLDHAM", "WOODFORD", "BOONE", "KENTON", "WARREN", "PIKE"}

def plot_panel(ax, x_col, r_val, p_val, line_color, x_label, panel_title):
    # Plot points grouped by stronghold category for clean legend
    for sh in stronghold_order:
        sub = df[df["Stronghold"] == sh]
        if sub.empty:
            continue
        ax.scatter(
            sub[x_col],
            sub["Turnout_Pct"],
            c=COLOR_MAP.get(sh, "#888888"),
            edgecolors="#222222",
            linewidth=0.6,
            s=55,
            alpha=0.9,
            label=sh,
            zorder=3,
        )

    # Linear regression trendline
    slope, intercept, _, _, _ = stats.linregress(df[x_col], df["Turnout_Pct"])
    x_vals = np.linspace(df[x_col].min() - 2, df[x_col].max() + 2, 100)
    ax.plot(x_vals, intercept + slope * x_vals, color=line_color, linestyle="--", linewidth=2.0, zorder=4)

    # Annotate key benchmark counties
    for _, row in df[df["join_name"].isin(highlight_counties)].iterrows():
        ax.annotate(
            row["County_Name"].title(),
            xy=(row[x_col], row["Turnout_Pct"]),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=8.0,
            fontweight="bold",
            color="#222222",
        )

    # Correlation stat box
    sig_text = "statistically significant" if p_val < 0.05 else "not significant"
    ax.text(
        0.04, 0.95,
        f"Pearson r = {r_val:+.3f} (p = {p_val:.4f}, {sig_text})\nSlope = {slope:+.2f}% turnout per 1% party share",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=9.5,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#bbbbbb", alpha=0.92),
    )

    ax.set_title(panel_title, fontsize=12.5, fontweight="bold", pad=10)
    ax.set_xlabel(x_label, fontsize=11)
    ax.grid(True, linestyle=":", alpha=0.7)

plot_panel(
    ax_rep,
    "pct_REP",
    r_rep,
    p_rep,
    "#a50f15",
    "Republican Share of Registered Voters (% — Oct 2026)",
    "Turnout vs. Republican Registration Share",
)
ax_rep.set_ylabel("November 2026 Voter Turnout (%)", fontsize=11)
ax_rep.legend(loc="lower right", frameon=True, fontsize=9.0, title="County Stronghold Type", title_fontsize=9.5)

plot_panel(
    ax_dem,
    "pct_DEM",
    r_dem,
    p_dem,
    "#08519c",
    "Democratic Share of Registered Voters (% — Oct 2026)",
    "Turnout vs. Democratic Registration Share",
)

fig.suptitle(
    "Kentucky County Voter Turnout vs. Partisan Registration (November 3, 2026 General Election)",
    fontsize=15.5,
    fontweight="bold",
)

# --- Bottom Panel: Stronghold Summary Table ---
ax_tbl.axis("off")
ax_tbl.set_title("November 2026 Turnout Performance by County Stronghold Type", fontsize=11.5, fontweight="bold", pad=6)

tbl = ax_tbl.table(
    cellText=summary_table_df.values,
    colLabels=summary_table_df.columns.tolist(),
    loc="center",
    cellLoc="center",
)
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.5)
tbl.scale(1.0, 1.45)

n_rows = len(summary_table_df)
for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == n_rows:
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")
    elif c == 0 and r <= len(summary_rows) - 1:
        sh_label = summary_rows[r - 1]["Stronghold"]
        if sh_label in COLOR_MAP:
            cell.set_facecolor(COLOR_MAP[sh_label])
            cell.get_text().set_color("white" if "Majority" in sh_label else "#111111")
            cell.get_text().set_fontweight("bold")

plt.savefig(output_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved scatter + correlation analysis to: {output_img_path}")
plt.show()
