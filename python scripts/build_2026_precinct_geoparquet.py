#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 17:26:46 2026

@author: linuxlaptop
"""

import os
import geopandas as gpd
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

VTD_ZIP = os.path.join(
    BASE_DIR, "shapefiles", "Ky_SBE_VTD_Boundaries_WM_-967129674520499103.zip"
)
BASE_VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_vtd_precincts_3089.parquet"
)
MERGED_VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet"
)
PREC_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_2026_precinct_results.csv"
)
WIDE_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_2026_precinct_summary_wide.csv"
)

# 1. Load VTD boundaries and reproject to Kentucky Single Zone (EPSG:3089)
gdf = gpd.read_file(VTD_ZIP).to_crs(epsg=3089)
gdf["County_Upper"] = gdf["CountyName"].str.strip().str.upper()
gdf["Precinct_Key"] = gdf["PrecinctCo"].str.strip().str.upper()
gdf.to_parquet(BASE_VTD_PARQUET)
print(f"Saved base VTD GeoParquet -> {BASE_VTD_PARQUET} ({len(gdf):,} precincts)")

# 2. Load 2026 precinct results (excluding COUNTY_TOTAL summary-only rows)
df = pd.read_csv(PREC_CSV, low_memory=False)
df["County_Upper"] = df["county"].str.strip().str.upper()
df["Precinct_Key"] = df["precinct_code"].str.strip().str.upper().str.split("-").str[0]
df = df[df["Precinct_Key"] != "COUNTY_TOTAL"].copy()

# --- A. 2026 General U.S. Senate ---
sen_g = df[
    (df["election"] == "2026_G")
    & (
        df["office"].str.contains("SENATOR", case=False, na=False)

        | df["candidate"].str.contains("BARR|BOOKER|CAMPBELL", case=False, na=False)
    )
    & (~df["office"].str.contains("STATE SENATOR", case=False, na=False))
    & (df["party"].fillna("") != "")
]
sg_dem = sen_g[sen_g["party"] == "DEM"].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_g_dem")
sg_rep = sen_g[sen_g["party"] == "REP"].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_g_rep")
sg_tot = sen_g.groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_g_tot")

# --- B. 2026 General U.S. House ---
house_cands_full = r"James.*COMER|Erin.*BRINSON|Brett.*GUTHRIE|Hank.*LINDSEY|Morgan.*MCGARVEY|Michael.*CRAVEN|Thomas.*MASSIE|Matthew.*GRAY|Harold.*ROGERS|Ned.*PILLERSDORF|Ralph.*ALVARADO|Zach.*DEMBO"
house_g = df[
    (df["election"] == "2026_G")
    & (
        df["office"].str.contains("CONGRESS|U\.S\. REP", case=False, na=False)
        | df["candidate"].str.contains(house_cands_full, case=False, na=False)
    )
    & (~df["office"].str.contains("STATE REPRESENTATIVE", case=False, na=False))
    & (df["party"].fillna("") != "")
]
hg_dem = house_g[house_g["party"] == "DEM"].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("house26_g_dem")
hg_rep = house_g[house_g["party"] == "REP"].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("house26_g_rep")
hg_tot = house_g.groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("house26_g_tot")

# --- C. 2026 Primary U.S. Senate (REP: Barr vs Cameron | DEM: Booker vs McGrath) ---
sen_p = df[
    (df["election"] == "2026_P")
    & (
        df["office"].str.contains("SENATOR", case=False, na=False)

        | df["candidate"].str.contains("BARR|CAMERON|BOOKER|MCGRATH|STEVENSON|FARIS|MORRIS", case=False, na=False)
    )
    & (~df["office"].str.contains("STATE SENATOR", case=False, na=False))
]
sp_rep = sen_p[sen_p["primary_party"] == "REP"]
sp_barr = sp_rep[sp_rep["candidate"].str.contains("BARR", case=False, na=False)].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_barr")
sp_cam = sp_rep[sp_rep["candidate"].str.contains("CAMERON", case=False, na=False)].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_cameron")
sp_rep_tot = sp_rep.groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_rep_tot")

sp_dem = sen_p[sen_p["primary_party"] == "DEM"]
sp_booker = sp_dem[sp_dem["candidate"].str.contains("BOOKER", case=False, na=False)].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_booker")
sp_mcgrath = sp_dem[sp_dem["candidate"].str.contains("McGRATH", case=False, na=False)].groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_mcgrath")
sp_dem_tot = sp_dem.groupby(["County_Upper", "Precinct_Key"])["total_votes"].sum().rename("sen26_p_dem_tot")

wide = pd.concat(
    [sg_dem, sg_rep, sg_tot, hg_dem, hg_rep, hg_tot, sp_barr, sp_cam, sp_rep_tot, sp_booker, sp_mcgrath, sp_dem_tot],
    axis=1,
).fillna(0).astype(int).reset_index()

# Derived margins (%)
wide["sen26_g_margin"] = ((wide["sen26_g_rep"] - wide["sen26_g_dem"]) / wide["sen26_g_tot"].replace(0, float("nan")) * 100).astype(float).round(2)
wide["house26_g_margin"] = ((wide["house26_g_rep"] - wide["house26_g_dem"]) / wide["house26_g_tot"].replace(0, float("nan")) * 100).astype(float).round(2)
wide["sen26_p_barr_margin"] = ((wide["sen26_p_barr"] - wide["sen26_p_cameron"]) / wide["sen26_p_rep_tot"].replace(0, float("nan")) * 100).astype(float).round(2)
wide["sen26_p_booker_margin"] = ((wide["sen26_p_booker"] - wide["sen26_p_mcgrath"]) / wide["sen26_p_dem_tot"].replace(0, float("nan")) * 100).astype(float).round(2)

wide.to_csv(WIDE_CSV, index=False)

# 3. Left-join onto VTD geometries
merged_gdf = gdf.merge(wide, on=["County_Upper", "Precinct_Key"], how="left")
merged_gdf.to_parquet(MERGED_VTD_PARQUET)

matched_g = merged_gdf["sen26_g_tot"].fillna(0).gt(0).sum()
matched_p = (merged_gdf["sen26_p_rep_tot"].fillna(0) + merged_gdf["sen26_p_dem_tot"].fillna(0)).gt(0).sum()

print(f"Saved wide precinct CSV   -> {WIDE_CSV} ({len(wide):,} unique precincts)")
print(f"Saved merged VTD Parquet  -> {MERGED_VTD_PARQUET}")
print(f"VTD polygons matched: {matched_g:,} / {len(gdf):,} for 2026 General | {matched_p:,} / {len(gdf):,} for 2026 Primary")
