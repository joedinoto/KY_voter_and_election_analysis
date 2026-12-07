#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  2 09:07:06 2026

@author: linuxlaptop
"""

import os
import re
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.animation import FuncAnimation, PillowWriter

# ---------------------------------------------------------
# 1. FILE PATHS
# ---------------------------------------------------------
CLEAN_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/output_csv/ky_voter_registration_clean_120_counties.csv"
PARQUET_PATH = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/shapefiles/ky_counties_500k_3089.parquet"
OUTPUT_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/output_png"

os.makedirs(OUTPUT_DIR, exist_ok=True)
GIF_OUT = os.path.join(OUTPUT_DIR, "ky_voter_registration_2017_2026.gif")
MP4_OUT = os.path.join(OUTPUT_DIR, "ky_voter_registration_2017_2026.mp4")

# ---------------------------------------------------------
# 2. LOAD & AGGREGATE REGISTRATION DATA
# ---------------------------------------------------------
df = pd.read_csv(CLEAN_CSV, sep=None, engine="python")
df.columns = df.columns.str.strip()

other_cols = ["Other", "Ind", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
existing_other_cols = [c for c in other_cols if c in df.columns]

for col in ["Dem", "Rep"] + existing_other_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

df["DEM"] = df["Dem"]
df["REP"] = df["Rep"]
df["OTH"] = df[existing_other_cols].sum(axis=1)

# format="mixed" handles both 'YYYY-MM-DD' and 'YYYY-MM'
df["Report_Date"] = pd.to_datetime(df["Report_Date"].astype(str).str.strip(), format="mixed")
df["Year_Month"] = df["Year_Month"].astype(str).str.strip()
df = df.sort_values("Report_Date")
df = df.drop_duplicates(subset=["Year_Month", "County_Name"], keep="last").copy()

def clean_county_name(name):
    s = str(name).strip().upper()
    s = re.sub(r"\s+COUNTY$", "", s)
    s = (
        s.replace("LA RUE", "LARUE")
        .replace("MC CRACKEN", "MCCRACKEN")
        .replace("MC CREARY", "MCCREARY")
        .replace("MC LEAN", "MCLEAN")
    )
    return s

df["join_name"] = df["County_Name"].apply(clean_county_name)
df["Plurality"] = df[["DEM", "REP", "OTH"]].idxmax(axis=1)

# Precompute county plurality counts per Year_Month
county_counts = (
    df.groupby(["Year_Month", "Plurality"])
    .size()
    .unstack(fill_value=0)
    .reindex(columns=["DEM", "REP", "OTH"], fill_value=0)
)

# Statewide totals and percentages per Year_Month
statewide = (
    df.groupby("Year_Month", as_index=False)[["DEM", "REP", "OTH"]]
    .sum()
    .sort_values("Year_Month")
)
statewide["Date_Obj"] = pd.to_datetime(statewide["Year_Month"] + "-01", format="%Y-%m-%d")
statewide["Total"] = statewide["DEM"] + statewide["REP"] + statewide["OTH"]
for party in ["DEM", "REP", "OTH"]:
    statewide[f"{party}_pct"] = (statewide[party] / statewide["Total"]) * 100

months = statewide["Year_Month"].tolist()
max_pct = statewide[["DEM_pct", "REP_pct", "OTH_pct"]].max().max()

# Hold the final frame for 20 extra ticks (~2 seconds at 10 fps) before looping
frame_indices = list(range(len(months))) + [len(months) - 1] * 20

# ---------------------------------------------------------
# 3. LOAD COUNTY PARQUET & MATCH JOIN KEY
# ---------------------------------------------------------
ky_map = gpd.read_parquet(PARQUET_PATH)

candidate_cols = ["NAME", "COUNTY", "County_Name", "COUNTY_NAME", "NAMELSAD", "CNTY_NAME"]
name_col = next((c for c in candidate_cols if c in ky_map.columns), None)

if name_col is None:
    raise ValueError(f"Could not find county name column. Available columns: {list(ky_map.columns)}")

ky_map["join_name"] = ky_map[name_col].apply(clean_county_name)

unmatched = set(df["join_name"].unique()) - set(ky_map["join_name"].unique())
if unmatched:
    print(f"Warning - unmatched counties: {unmatched}")
else:
    print("All 120 counties matched cleanly.")

COLORS = {"DEM": "#2166ac", "REP": "#b2182b", "OTH": "#e6ab02"}

# ---------------------------------------------------------
# 4. BUILD FIGURE & LOCKED HEADER ELEMENTS
# ---------------------------------------------------------
fig = plt.figure(figsize=(12, 8.4), dpi=130, facecolor="white")
# Reserve top 13% of canvas for the title + plurality counter so it never overlaps the map
fig.subplots_adjust(top=0.87, bottom=0.08, left=0.06, right=0.96)

gs = gridspec.GridSpec(2, 1, height_ratios=[2.4, 1], hspace=0.16)

ax_map = fig.add_subplot(gs[0])
ax_map.axis("off")

# Inset pie chart in the top-left negative space of Kentucky
ax_pie = fig.add_axes([0.09, 0.52, 0.24, 0.24])

# Timeline chart below the map
ax_line = fig.add_subplot(gs[1])

# --- Static Title Prefix (locked in place, never redrawn) ---
fig.text(
    0.63,
    0.945,
    "Kentucky Voter Registration Plurality by County —",
    fontsize=15,
    fontweight="bold",
    ha="right",
    va="center",
    color="#111111",
)

# --- Dynamic Date Suffix (anchored at x=0.638, expands right without shifting prefix) ---
date_text = fig.text(
    0.638,
    0.945,
    "",
    fontsize=15,
    fontweight="bold",
    ha="left",
    va="center",
    color="#111111",
)

# --- Fixed-Column County Plurality Counter (no horizontal jumping) ---
fig.text(
    0.26,
    0.903,
    "Counties:",
    fontsize=11.5,
    fontweight="bold",
    ha="right",
    va="center",
    color="#333333",
)

counter_positions = {"DEM": 0.36, "REP": 0.52, "OTH": 0.68}
counter_texts = {}
for party in ["DEM", "REP", "OTH"]:
    # Static colored party label
    fig.text(
        counter_positions[party] - 0.01,
        0.903,
        f"{party}:",
        fontsize=11.5,
        fontweight="bold",
        ha="right",
        va="center",
        color=COLORS[party],
    )
    # Fixed-anchor tabular number right next to the label
    counter_texts[party] = fig.text(
        counter_positions[party],
        0.903,
        "0",
        fontsize=11.5,
        fontweight="bold",
        fontfamily="monospace",
        ha="left",
        va="center",
        color="#222222",
    )

# ---------------------------------------------------------
# 5. ANIMATION UPDATE LOOP
# ---------------------------------------------------------
def update(frame_idx):
    ym = months[frame_idx]
    row = statewide.iloc[frame_idx]
    counts = county_counts.loc[ym]
    current_date = row["Date_Obj"]

    # Update locked-position header texts
    date_text.set_text(current_date.strftime("%B %Y"))
    for party in ["DEM", "REP", "OTH"]:
        counter_texts[party].set_text(f"{counts[party]:>3d}")

    # --- A. County Plurality Map ---
    ax_map.clear()
    ax_map.axis("off")

    frame_df = df[df["Year_Month"] == ym]
    merged = ky_map.merge(frame_df, on="join_name", how="left")
    merged["color"] = merged["Plurality"].map(COLORS).fillna("#d9d9d9")

    merged.plot(
        ax=ax_map,
        color=merged["color"],
        edgecolor="white",
        linewidth=0.5,
    )

    # --- B. Statewide Share Pie Chart ---
    ax_pie.clear()
    sizes = [row["DEM_pct"], row["REP_pct"], row["OTH_pct"]]
    labels = [
        f"DEM\n{row['DEM_pct']:.1f}%",
        f"REP\n{row['REP_pct']:.1f}%",
        f"OTH\n{row['OTH_pct']:.1f}%",
    ]
    ax_pie.pie(
        sizes,
        labels=labels,
        colors=[COLORS["DEM"], COLORS["REP"], COLORS["OTH"]],
        startangle=90,
        textprops={"fontsize": 9, "fontweight": "bold"},
        wedgeprops={"edgecolor": "white", "linewidth": 1.2},
    )
    ax_pie.set_title("Statewide Share", fontsize=10, fontweight="bold", pad=2)

    # --- C. Timeline Chart ---
    ax_line.clear()
    for party, label in [("DEM", "Democratic"), ("REP", "Republican"), ("OTH", "Other / Ind.")]:
        ax_line.plot(
            statewide["Date_Obj"],
            statewide[f"{party}_pct"],
            color=COLORS[party],
            linewidth=2.2,
            label=label,
        )
        ax_line.scatter(
            current_date,
            row[f"{party}_pct"],
            color=COLORS[party],
            s=45,
            zorder=5,
        )

    ax_line.axvline(current_date, color="#333333", linestyle="--", linewidth=1, alpha=0.7)
    ax_line.set_ylim(0, max_pct + 12)
    ax_line.set_ylabel("Share of Voters (%)", fontsize=10)
    ax_line.grid(True, linestyle=":", alpha=0.5)
    ax_line.spines["top"].set_visible(False)
    ax_line.spines["right"].set_visible(False)
    ax_line.legend(loc="upper right", frameon=False, ncol=3, fontsize=9)

print(f"Rendering {len(months)} monthly snapshots...")
anim = FuncAnimation(fig, update, frames=frame_indices, interval=100, repeat=True)

# Save GIF
anim.save(GIF_OUT, writer=PillowWriter(fps=10))
print(f"Saved GIF to: {GIF_OUT}")

## Optional: Uncomment to also export MP4 (requires ffmpeg installed on your system)
anim.save(MP4_OUT, writer="ffmpeg", fps=10, dpi=150)
print(f"Saved MP4 to: {MP4_OUT}")
