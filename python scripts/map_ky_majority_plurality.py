#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:24:36 2026

@author: linuxlaptop
"""

import os
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# --- Paths ---
BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data"
CLEAN_CSV = os.path.join(BASE_DIR, "output_csv", "ky_voter_registration_clean_120_counties.csv")
PNG_DIR = os.path.join(BASE_DIR, "output_png")
CSV_DIR = os.path.join(BASE_DIR, "output_csv")
os.makedirs(PNG_DIR, exist_ok=True)
os.makedirs(CSV_DIR, exist_ok=True)

OUTPUT_IMG = os.path.join(PNG_DIR, "ky_county_majority_plurality_2026_10.png")
OUTPUT_SUMMARY_CSV = os.path.join(CSV_DIR, "ky_county_majority_plurality_2026_10.csv")

# --- 1. Load October 2026 Data ---
df = pd.read_csv(CLEAN_CSV, dtype={"County_Code": str})
oct_df = df[df["Year_Month"] == "2026-10"].copy()

# If October 2026 has multiple snapshots, keep the regular monthly report
oct_df = (
    oct_df.sort_values(["Is_Election_Snapshot", "Report_Date"], ascending=[True, False])
          .drop_duplicates(subset=["County_Code"], keep="first")
          .copy()
)

party_cols = ["Dem", "Rep", "Ind", "Other", "Libert", "Green", "Const", "Reform", "Soc Wk", "KY Prty"]

# Find the leading party and its percentage share for each county
oct_df["Leading_Party"] = oct_df[party_cols].idxmax(axis=1)
oct_df["Leading_Count"] = oct_df[party_cols].max(axis=1)
oct_df["Leading_Pct"] = (oct_df["Leading_Count"] / oct_df["Registered"]) * 100
oct_df["Status"] = oct_df["Leading_Pct"].apply(lambda x: "Majority (>=50%)" if x >= 50.0 else "Plurality (<50%)")

# Create a combined classification label
oct_df["Category"] = oct_df["Leading_Party"] + " " + oct_df["Status"]

# Clean county names to match standard GeoJSON naming (e.g., "MCCRACKEN" -> "MCCRACKEN")
oct_df["Join_Name"] = oct_df["County_Name"].str.upper().str.strip()

# Save county classification summary table to output_csv
summary_cols = ["County_Code", "County_Name", "Registered", "Dem", "Rep", "Ind", "Other", "Leading_Party", "Leading_Pct", "Status"]
oct_df[summary_cols].sort_values("County_Code").to_csv(OUTPUT_SUMMARY_CSV, index=False)
print(f"Saved county summary table to: {OUTPUT_SUMMARY_CSV}")

# Print category breakdown in console
print("\n=== October 2026 County Breakdown ===")
print(oct_df["Category"].value_counts().to_string())
print("\nPlurality Counties (<50%):")
plurality_counties = oct_df[oct_df["Leading_Pct"] < 50.0][["County_Name", "Leading_Party", "Leading_Pct"]].sort_values("Leading_Pct")
print(plurality_counties.to_string(index=False))

# --- 2. Load Kentucky County Boundaries (State FIPS = '21') ---
GEOJSON_URL = "https://githubusercontent.com"
counties_gdf = gpd.read_file(GEOJSON_URL)
ky_gdf = counties_gdf[counties_gdf["STATE"] == "21"].copy()
ky_gdf["Join_Name"] = ky_gdf["NAME"].str.upper().str.strip()

# Merge voter data onto map geometry
merged_gdf = ky_gdf.merge(oct_df, on="Join_Name", how="left")

# Verify all 120 counties matched
unmatched = merged_gdf[merged_gdf["Registered"].isna()]
if not unmatched.empty:
    print("\nWarning - Unmatched counties:", unmatched["NAME"].tolist())

# --- 3. Plot Choropleth Map ---
color_map = {
    "Rep Majority (>=50%)": "#b2182b",   # Deep Red
    "Rep Plurality (<50%)": "#f4a582",   # Light Red / Coral
    "Dem Majority (>=50%)": "#2166ac",   # Deep Blue
    "Dem Plurality (<50%)": "#92c5de",   # Light Blue
}

merged_gdf["Fill_Color"] = merged_gdf["Category"].map(color_map).fillna("#cccccc")

fig, ax = plt.subplots(figsize=(14, 7), dpi=150)

merged_gdf.plot(
    ax=ax,
    color=merged_gdf["Fill_Color"],
    edgecolor="white",
    linewidth=0.6
)

# Add percentage labels inside larger or plurality counties (optional clean look: label all with small font)
for idx, row in merged_gdf.iterrows():
    centroid = row["geometry"].representative_point()
    ax.annotate(
        f"{row['Leading_Pct']:.0f}%",
        xy=(centroid.x, centroid.y),
        ha="center",
        va="center",
        fontsize=5.5,
        color="white" if "Majority" in str(row["Category"]) else "black",
        fontweight="bold"
    )

# Build custom legend with county counts
counts = oct_df["Category"].value_counts().to_dict()
legend_elements = [
    Patch(facecolor="#b2182b", edgecolor="white", label=f"Republican Majority (≥50%) — {counts.get('Rep Majority (>=50%)', 0)} counties"),
    Patch(facecolor="#f4a582", edgecolor="white", label=f"Republican Plurality (<50%) — {counts.get('Rep Plurality (<50%)', 0)} counties"),
    Patch(facecolor="#2166ac", edgecolor="white", label=f"Democratic Majority (≥50%) — {counts.get('Dem Majority (>=50%)', 0)} counties"),
    Patch(facecolor="#92c5de", edgecolor="white", label=f"Democratic Plurality (<50%) — {counts.get('Dem Plurality (<50%)', 0)} counties"),
]

ax.legend(handles=legend_elements, loc="lower left", frameon=True, fontsize=9.5, title="Leading Party Status", title_fontsize=10)
ax.set_title("Kentucky Voter Registration by County: Majority vs. Plurality Party (October 2026)", fontsize=14, fontweight="bold", pad=12)
ax.axis("off")

plt.figtext(0.01, 0.01, "Source: Kentucky State Board of Elections (October 2026 Registration Statistics). Numbers show leading party's share of registered voters.", fontsize=8.5, color="dimgray")
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig(OUTPUT_IMG)
print(f"\nMap saved to: {OUTPUT_IMG}")

plt.show()
