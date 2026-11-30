#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 14:17:10 2026

@author: linuxlaptop
"""

from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

races_csv = csv_dir / "woodford_2026g_all_races_by_mode.csv"
precinct_csv = csv_dir / "woodford_precincts_2017_vs_2026.csv"
out_img_path = img_dir / "woodford_2026g_electorate_pie.png"

# 2. Load October 2026 Total Registered Voters in Woodford County
p_df = pd.read_csv(precinct_csv)
p26 = p_df[p_df["Snapshot"] == "2026-10"]
tot_reg = int(p26["Registered"].sum())

# 3. Load November 3, 2026 General Election U.S. Senate & U.S. House Votes
races_df = pd.read_csv(races_csv)

def get_race_slices(race_title):
    sub = races_df[races_df["Race"] == race_title]
    dem_v = int(sub[sub["Party"] == "DEM"]["Total_Votes"].sum())
    rep_v = int(sub[sub["Party"] == "REP"]["Total_Votes"].sum())
    oth_v = int(sub[~sub["Party"].isin(["DEM", "REP"])]["Total_Votes"].sum())
    dnv_v = tot_reg - (dem_v + rep_v + oth_v)
    return dem_v, rep_v, oth_v, dnv_v

sen_dem, sen_rep, sen_oth, sen_dnv = get_race_slices("UNITED STATES SENATOR - (Vote for One)")
cd6_dem, cd6_rep, cd6_oth, cd6_dnv = get_race_slices("UNITED STATES REPRESENTATIVE in CONGRESS 6th Congressional District - (Vote for One)")

print("=== Woodford County 2026 General Election: Full Registered Electorate (U.S. Senate) ===")
print(f"Total Registered Voters: {tot_reg:,} (100.0%)")
print(f"DEM Votes:               {sen_dem:,} ({sen_dem / tot_reg * 100:.2f}%)")
print(f"REP Votes:               {sen_rep:,} ({sen_rep / tot_reg * 100:.2f}%)")
print(f"OTH Votes:               {sen_oth:,} ({sen_oth / tot_reg * 100:.2f}%)")
print(f"DNV / Undervote:         {sen_dnv:,} ({sen_dnv / tot_reg * 100:.2f}%)")

# 4. Create 2-Column Figure (Left = Pie Chart, Right = Breakdown Table)
fig = plt.figure(figsize=(15.0, 7.6), layout="constrained")
gs = fig.add_gridspec(nrows=1, ncols=2, width_ratios=[1.15, 1.05])

ax_pie = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_tbl = fig.add_subplot(gs.new_subplotspec((0, 1)))

labels = [
    f"DEM Votes\n({sen_dem:,})",
    f"REP Votes\n({sen_rep:,})",
    f"OTH Votes\n({sen_oth:,})",
    f"Did Not Vote (DNV)\n({sen_dnv:,})",
]
sizes = [sen_dem, sen_rep, sen_oth, sen_dnv]
colors = ["#08519c", "#a50f15", "#737373", "#d9d9d9"]
explode = (0.025, 0.025, 0.04, 0.0)

wedges, texts, autotexts = ax_pie.pie(
    sizes,
    explode=explode,
    labels=labels,
    colors=colors,
    autopct="%1.1f%%",
    pctdistance=0.72,
    startangle=140,
    wedgeprops={"edgecolor": "#222222", "linewidth": 1.0},
    textprops={"fontsize": 10.0, "fontweight": "bold"},
)

for idx, autotext in enumerate(autotexts):
    autotext.set_color("white" if idx in (0, 1, 2) else "#111111")
    autotext.set_fontsize(9.5)

ax_pie.set_title(
    f"U.S. Senate Votes as % of All Registered Voters\n(Woodford County Oct 2026 Registered: {tot_reg:,})",
    fontsize=12.2,
    fontweight="bold",
    pad=10,
)

# --- Right Panel: U.S. Senate vs. U.S. House Electorate Table ---
ax_tbl.axis("off")
ax_tbl.set_title("November 3, 2026 General Election: Share of Total Registered Electorate", fontsize=11.8, fontweight="bold", pad=10)

tbl_rows = [
    [
        "Democratic Votes (DEM)",
        f"{sen_dem:,} ({sen_dem / tot_reg * 100:.1f}%)",
        f"{cd6_dem:,} ({cd6_dem / tot_reg * 100:.1f}%)",
    ],
    [
        "Republican Votes (REP)",
        f"{sen_rep:,} ({sen_rep / tot_reg * 100:.1f}%)",
        f"{cd6_rep:,} ({cd6_rep / tot_reg * 100:.1f}%)",
    ],
    [
        "Other / Independent (OTH)",
        f"{sen_oth:,} ({sen_oth / tot_reg * 100:.1f}%)",
        f"{cd6_oth:,} ({cd6_oth / tot_reg * 100:.1f}%)",
    ],
    [
        "Did Not Vote / Undervote (DNV)",
        f"{sen_dnv:,} ({sen_dnv / tot_reg * 100:.1f}%)",
        f"{cd6_dnv:,} ({cd6_dnv / tot_reg * 100:.1f}%)",
    ],
    [
        "Total Registered Voters",
        f"{tot_reg:,} (100.0%)",
        f"{tot_reg:,} (100.0%)",
    ],
]

col_labels = [
    "Electorate Slice",
    "U.S. Senate Race",
    "U.S. House KY-06 Race",
]

tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.2)
tbl.scale(1.0, 1.95)

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == len(tbl_rows):
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")

fig.suptitle(
    "Woodford County, Kentucky: November 3, 2026 General Election Electorate Breakdown (Votes vs. DNV)",
    fontsize=14.8,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Woodford County 2026 General Electorate Pie Chart to: {out_img_path}")
plt.show()
