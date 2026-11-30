#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 14:14:04 2026

@author: linuxlaptop
"""

from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

merged_csv = csv_dir / "ky_2026p_county_party_turnout_merged.csv"
out_img_path = img_dir / "woodford_2026p_turnout_pie.png"

# 2. Load Woodford County and Statewide 2026 Primary turnout numbers
df = pd.read_csv(merged_csv, dtype={"County_Code": str})
wf = df[df["County_Name"].str.upper().str.strip() == "WOODFORD"].iloc[0]

tot_reg = int(wf["Total_Reg"])
dem_voted = int(wf["Dem_Voted"])
rep_voted = int(wf["Rep_Voted"])
oth_voted = int(wf["Other_Voted"])
tot_voted = int(wf["Total_Voted"])
dnv = tot_reg - tot_voted

# Statewide totals for comparison in the summary table
sw_reg = int(df["Total_Reg"].sum())
sw_dem_v = int(df["Dem_Voted"].sum())
sw_rep_v = int(df["Rep_Voted"].sum())
sw_oth_v = int(df["Other_Voted"].sum())
sw_dnv = sw_reg - int(df["Total_Voted"].sum())

print("=== Woodford County 2026 Primary Electorate Breakdown ===")
print(f"Total Registered: {tot_reg:,}")
print(f"DEM Voted:        {dem_voted:,} ({dem_voted / tot_reg * 100:.2f}% of all reg | {wf['Dem_Pct']:.1f}% of reg DEM)")
print(f"REP Voted:        {rep_voted:,} ({rep_voted / tot_reg * 100:.2f}% of all reg | {wf['Rep_Pct']:.1f}% of reg REP)")
print(f"OTH Voted:        {oth_voted:,} ({oth_voted / tot_reg * 100:.2f}% of all reg | {wf['Other_Pct']:.1f}% of reg OTH)")
print(f"Did Not Vote:     {dnv:,} ({dnv / tot_reg * 100:.2f}% of all reg)")

# 3. Create 2-Column Figure (Left = Pie Chart, Right = Breakdown Table)
fig = plt.figure(figsize=(14.5, 7.2), layout="constrained")
gs = fig.add_gridspec(nrows=1, ncols=2, width_ratios=[1.15, 1.0])

ax_pie = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_tbl = fig.add_subplot(gs.new_subplotspec((0, 1)))

labels = [
    f"DEM Voted\n({dem_voted:,})",
    f"REP Voted\n({rep_voted:,})",
    f"OTH Voted\n({oth_voted:,})",
    f"Did Not Vote (DNV)\n({dnv:,})",
]
sizes = [dem_voted, rep_voted, oth_voted, dnv]
colors = ["#08519c", "#a50f15", "#737373", "#d9d9d9"]
explode = (0.03, 0.03, 0.03, 0.0)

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
    f"Woodford County Electorate Breakdown\n(Total Registered: {tot_reg:,} | Turnout: {tot_voted / tot_reg * 100:.1f}%)",
    fontsize=12.5,
    fontweight="bold",
    pad=10,
)

# --- Right Panel: Woodford vs. Statewide Summary Table ---
ax_tbl.axis("off")
ax_tbl.set_title("2026 Primary Participation Summary", fontsize=12.5, fontweight="bold", pad=10)

tbl_rows = [
    [
        "Democratic Voters (DEM)",
        f"{dem_voted:,}",
        f"{dem_voted / tot_reg * 100:.1f}%",
        f"{sw_dem_v / sw_reg * 100:.1f}%",
        f"{wf['Dem_Pct']:.1f}%",
    ],
    [
        "Republican Voters (REP)",
        f"{rep_voted:,}",
        f"{rep_voted / tot_reg * 100:.1f}%",
        f"{sw_rep_v / sw_reg * 100:.1f}%",
        f"{wf['Rep_Pct']:.1f}%",
    ],
    [
        "Other / Independent (OTH)",
        f"{oth_voted:,}",
        f"{oth_voted / tot_reg * 100:.1f}%",
        f"{sw_oth_v / sw_reg * 100:.1f}%",
        f"{wf['Other_Pct']:.1f}%",
    ],
    [
        "Did Not Vote (DNV)",
        f"{dnv:,}",
        f"{dnv / tot_reg * 100:.1f}%",
        f"{sw_dnv / sw_reg * 100:.1f}%",
        "—",
    ],
    [
        "Total Registered Electorate",
        f"{tot_reg:,}",
        "100.0%",
        "100.0%",
        f"{wf['Total_Pct']:.1f}%",
    ],
]

col_labels = [
    "Electorate Group",
    "Woodford\nVoters",
    "Woodford\nShare",
    "KY Statewide\nShare",
    "Within-Party\nTurnout %",
]

tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.2)
tbl.scale(1.0, 1.85)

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
    "Woodford County, Kentucky: 2026 Primary Voter Participation by Party vs. Non-Voters",
    fontsize=15.0,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Woodford County electorate pie chart to: {out_img_path}")
plt.show()
