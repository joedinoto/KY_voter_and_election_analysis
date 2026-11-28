#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:04:55 2026

@author: linuxlaptop
"""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

CLEAN_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_voter_registration_clean_120_counties.csv"
OUTPUT_IMG = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_dem_rep_registration_share_2017_2026.png"

df = pd.read_csv(CLEAN_CSV, dtype={"County_Code": str})

# Deduplicate to one regular monthly report per county per month
monthly_df = (
    df.sort_values(["Year_Month", "Is_Election_Snapshot", "Report_Date"], ascending=[True, True, False])
      .drop_duplicates(subset=["Year_Month", "County_Code"], keep="first")
      .sort_values(["Year_Month", "County_Code"])
)

# Aggregate statewide totals by month
statewide = monthly_df.groupby("Year_Month")[["Dem", "Rep", "Registered"]].sum().reset_index()
statewide["Date"] = pd.to_datetime(statewide["Year_Month"] + "-01")
statewide["Dem_Pct"] = (statewide["Dem"] / statewide["Registered"]) * 100
statewide["Rep_Pct"] = (statewide["Rep"] / statewide["Registered"]) * 100

# Find the exact crossover month where Republican % first exceeded Democratic %
crossover = statewide[statewide["Rep_Pct"] > statewide["Dem_Pct"]].head(1).squeeze()

# Set up the chart
plt.style.use("seaborn-v0_8-whitegrid")
fig, ax = plt.subplots(figsize=(12, 6), dpi=150)

# Plot Democratic and Republican percentage lines
ax.plot(statewide["Date"], statewide["Dem_Pct"], color="#1f77b4", linewidth=2.5, label="Democratic (%)")
ax.plot(statewide["Date"], statewide["Rep_Pct"], color="#d62728", linewidth=2.5, label="Republican (%)")

# Highlight the crossover point
ax.scatter(crossover["Date"], crossover["Rep_Pct"], color="black", zorder=5, s=45)
ax.annotate(
    f"Crossover: {crossover['Year_Month']}\n(Rep {crossover['Rep_Pct']:.2f}% vs. Dem {crossover['Dem_Pct']:.2f}%)",
    xy=(crossover["Date"], crossover["Rep_Pct"]),
    xytext=(crossover["Date"] - pd.Timedelta(days=480), crossover["Rep_Pct"] - 5.5),
    arrowprops=dict(arrowstyle="->", color="black", lw=1.2),
    fontsize=9.5,
    fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="gray", alpha=0.9)
)

# Formatting axes, title, and labels
ax.set_title("Kentucky Statewide Voter Registration Share: Democratic vs. Republican (2017–2026)", fontsize=14, fontweight="bold", pad=15)
ax.set_ylabel("Share of Total Registered Voters (%)", fontsize=11)
ax.set_xlabel("Year", fontsize=11)
ax.set_ylim(35, 55)

# Format x-axis ticks to show each year cleanly
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
plt.xticks(fontsize=10)
plt.yticks(fontsize=10)

# Add legend and source footer
ax.legend(loc="upper right", frameon=True, fontsize=11)
plt.figtext(0.01, 0.01, "Source: Kentucky State Board of Elections Monthly Registration Statistics (2017–2026)", fontsize=8.5, color="dimgray")

plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig(OUTPUT_IMG)
print(f"Chart saved to: {OUTPUT_IMG}")

plt.show()
