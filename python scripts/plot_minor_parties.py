#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:12:40 2026

@author: linuxlaptop
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

CLEAN_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_clean_120_counties.csv"
OUTPUT_IMG = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/output_png/ky_ind_other_minor_parties_2017_2026.png"

df = pd.read_csv(CLEAN_CSV, dtype={"County_Code": str})

# Deduplicate to one regular monthly report per county per month
monthly_df = (
    df.sort_values(["Year_Month", "Is_Election_Snapshot", "Report_Date"], ascending=[True, True, False])
      .drop_duplicates(subset=["Year_Month", "County_Code"], keep="first")
      .sort_values(["Year_Month", "County_Code"])
)

non_major_cols = ["Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]
statewide = monthly_df.groupby("Year_Month")[non_major_cols + ["Registered"]].sum().reset_index()
statewide["Date"] = pd.to_datetime(statewide["Year_Month"] + "-01")

# Calculate percentage shares for every non-major party column
for col in non_major_cols:
    statewide[f"{col}_Pct"] = (statewide[col] / statewide["Registered"]) * 100

# Check when KY Prty first appears with > 0 voters
ky_prty_start = statewide[statewide["KY Prty"] > 0].head(1).squeeze()
if not ky_prty_start.empty:
    print(f"KY Prty first appeared in {ky_prty_start['Year_Month']} with {int(ky_prty_start['KY Prty']):,} voters ({ky_prty_start['KY Prty_Pct']:.3f}%).")

# Create two stacked subplots sharing the x-axis
plt.style.use("seaborn-v0_8-whitegrid")
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 9), dpi=150, sharex=True)

# --- TOP PANEL: Independent vs. Other ---
ax1.plot(statewide["Date"], statewide["Ind_Pct"], color="#2ca02c", linewidth=2.5, label="Independent (Ind)")
ax1.plot(statewide["Date"], statewide["Other_Pct"], color="#7f7f7f", linewidth=2.5, label="Other (Unaffiliated)")

ax1.set_title("Kentucky Non-Major Party Registration Share (2017–2026)", fontsize=14, fontweight="bold", pad=12)
ax1.set_ylabel("Share of Registered Voters (%)", fontsize=11)
ax1.set_ylim(2.0, 6.2)
ax1.legend(loc="upper left", frameon=True, fontsize=10.5)

# --- BOTTOM PANEL: Minor Parties ---
minor_styles = [
    ("Libert_Pct", "Libertarian (Libert)", "#ff7f0e", "-"),
    ("Green_Pct", "Green Party (Green)", "#17becf", "-"),
    ("Const_Pct", "Constitution Party (Const)", "#9467bd", "-"),
    ("Soc Wk_Pct", "Socialist Workers (Soc Wk)", "#e377c2", "--"),
    ("Reform_Pct", "Reform Party (Reform)", "#8c564b", "--"),
    ("KY Prty_Pct", "Kentucky Party (KY Prty)", "#bcbd22", "-"),
]

for col_pct, label, color, linestyle in minor_styles:
    ax2.plot(statewide["Date"], statewide[col_pct], color=color, linestyle=linestyle, linewidth=2.0, label=label)

ax2.set_title("Minor Parties Breakdown (Zoomed Scale)", fontsize=12, fontweight="bold", pad=10)
ax2.set_ylabel("Share of Registered Voters (%)", fontsize=11)
ax2.set_xlabel("Year", fontsize=11)
ax2.set_ylim(0, 0.55)
ax2.legend(loc="upper left", ncol=2, frameon=True, fontsize=9.5)

# Format x-axis ticks cleanly by year
ax2.xaxis.set_major_locator(mdates.YearLocator())
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

plt.figtext(0.01, 0.01, "Source: Kentucky State Board of Elections Monthly Registration Statistics (2017–2026)", fontsize=8.5, color="dimgray")
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig(OUTPUT_IMG)
print(f"Chart saved to: {OUTPUT_IMG}")

plt.show()
