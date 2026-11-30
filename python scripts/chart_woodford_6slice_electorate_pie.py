#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 14:22:05 2026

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
out_img_path = img_dir / "woodford_2026p_6slice_electorate_pie.png"

# 2. Load Woodford County party registration & turnout counts
df = pd.read_csv(merged_csv, dtype={"County_Code": str})
wf = df[df["County_Name"].str.upper().str.strip() == "WOODFORD"].iloc[0]

tot_reg = int(wf["Total_Reg"])

dem_voted = int(wf["Dem_Voted"])
dem_dnv = int(wf["Dem_Reg"]) - dem_voted

rep_voted = int(wf["Rep_Voted"])
rep_dnv = int(wf["Rep_Reg"]) - rep_voted

oth_voted = int(wf["Other_Voted"])
oth_dnv = int(wf["Other_Reg"]) - oth_voted

# Verify all 6 mutually exclusive slices sum to 100% of Total_Reg
assert (dem_voted + dem_dnv + rep_voted + rep_dnv + oth_voted + oth_dnv) == tot_reg

print("=== Woodford County 6-Slice Electorate Breakdown (2026 Primary) ===")
print(f"Total Registered:      {tot_reg:,} (100.0%)")
print(f"1. DEM (Voted):        {dem_voted:,} ({dem_voted / tot_reg * 100:.2f}%)")
print(f"2. DEM (DNV):          {dem_dnv:,} ({dem_dnv / tot_reg * 100:.2f}%)")
print(f"3. REP (Voted):        {rep_voted:,} ({rep_voted / tot_reg * 100:.2f}%)")
print(f"4. REP (DNV):          {rep_dnv:,} ({rep_dnv / tot_reg * 100:.2f}%)")
print(f"5. OTH (Voted):        {oth_voted:,} ({oth_voted / tot_reg * 100:.2f}%)")
print(f"6. OTH (DNV):          {oth_dnv:,} ({oth_dnv / tot_reg * 100:.2f}%)")

# 3. Create 2-Column Figure (Left = 6-Slice Pie Chart, Right = Summary Table)
fig = plt.figure(figsize=(15.5, 8.0), layout="constrained")
gs = fig.add_gridspec(nrows=1, ncols=2, width_ratios=[1.2, 1.0])

ax_pie = fig.add_subplot(gs.new_subplotspec((0, 0)))
ax_tbl = fig.add_subplot(gs.new_subplotspec((0, 1)))

labels = [
    f"DEM (Voted)\n{dem_voted:,}",
    f"DEM (DNV)\n{dem_dnv:,}",
    f"REP (Voted)\n{rep_voted:,}",
    f"REP (DNV)\n{rep_dnv:,}",
    f"OTH (Voted)\n{oth_voted:,}",
    f"OTH (DNV)\n{oth_dnv:,}",
]
sizes = [dem_voted, dem_dnv, rep_voted, rep_dnv, oth_voted, oth_dnv]
colors = [
    "#08519c",  # Dark Blue: DEM (Voted)
    "#9ecae1",  # Light Blue: DEM (DNV)
    "#a50f15",  # Dark Red: REP (Voted)
    "#fc9272",  # Light Red: REP (DNV)
    "#238b45",  # Green: OTH (Voted)
    "#bdbdbd",  # Gray: OTH (DNV)
]
explode = (0.03, 0.0, 0.03, 0.0, 0.05, 0.0)

wedges, texts, autotexts = ax_pie.pie(
    sizes,
    explode=explode,
    labels=labels,
    colors=colors,
    autopct="%1.1f%%",
    pctdistance=0.73,
    labeldistance=1.08,
    startangle=140,
    wedgeprops={"edgecolor": "#222222", "linewidth": 1.0},
    textprops={"fontsize": 9.5, "fontweight": "bold"},
)

# White percentage labels on dark slices, dark text on light slices
for idx, autotext in enumerate(autotexts):
    autotext.set_color("white" if idx in (0, 2, 4) else "#111111")
    autotext.set_fontsize(9.0)

ax_pie.set_title(
    f"Full Registered Electorate by Party & Turnout Status\n(Woodford County Total Registered: {tot_reg:,})",
    fontsize=12.2,
    fontweight="bold",
    pad=12,
)

# --- Right Panel: 6-Slice Summary Table ---
ax_tbl.axis("off")
ax_tbl.set_title("Woodford County Electorate Composition", fontsize=12.2, fontweight="bold", pad=12)

tbl_rows = [
    ["DEM (Voted)", f"{dem_voted:,}", f"{dem_voted / tot_reg * 100:.1f}%", f"{wf['Dem_Pct']:.1f}% of Reg. DEM"],
    ["DEM (Did Not Vote)", f"{dem_dnv:,}", f"{dem_dnv / tot_reg * 100:.1f}%", f"{100 - wf['Dem_Pct']:.1f}% of Reg. DEM"],
    ["REP (Voted)", f"{rep_voted:,}", f"{rep_voted / tot_reg * 100:.1f}%", f"{wf['Rep_Pct']:.1f}% of Reg. REP"],
    ["REP (Did Not Vote)", f"{rep_dnv:,}", f"{rep_dnv / tot_reg * 100:.1f}%", f"{100 - wf['Rep_Pct']:.1f}% of Reg. REP"],
    ["OTH (Voted)", f"{oth_voted:,}", f"{oth_voted / tot_reg * 100:.1f}%", f"{wf['Other_Pct']:.1f}% of Reg. OTH"],
    ["OTH (Did Not Vote)", f"{oth_dnv:,}", f"{oth_dnv / tot_reg * 100:.1f}%", f"{100 - wf['Other_Pct']:.1f}% of Reg. OTH"],
    ["Total Registered", f"{tot_reg:,}", "100.0%", f"{wf['Total_Pct']:.1f}% Overall Turnout"],
]

col_labels = ["Electorate Slice", "Voters", "% of All Reg.", "Within-Party Rate"]

tbl = ax_tbl.table(cellText=tbl_rows, colLabels=col_labels, loc="center", cellLoc="center")
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.2)
tbl.scale(1.0, 1.65)

row_swatches = ["#08519c", "#9ecae1", "#a50f15", "#fc9272", "#238b45", "#bdbdbd", "#f5f5f5"]

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == len(tbl_rows):
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")
    elif c == 0:
        bg = row_swatches[r - 1]
        cell.set_facecolor(bg)
        if r - 1 in (0, 2, 4):
            cell.get_text().set_color("white")
        cell.get_text().set_fontweight("bold")

fig.suptitle(
    "Woodford County, Kentucky: 2026 Primary 6-Slice Electorate Breakdown (Voted vs. Did Not Vote by Party)",
    fontsize=14.8,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved 6-slice Woodford County pie chart to: {out_img_path}")
plt.show()
