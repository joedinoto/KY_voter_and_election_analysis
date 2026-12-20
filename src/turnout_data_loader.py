#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 15:33:22 2026

@author: linuxlaptop
"""

import json
import geopandas as gpd
import pandas as pd
from config import MASTER_FULL_CSV

SHAPEFILE_PATH = MASTER_FULL_CSV.parent.parent / "shapefiles" / "ky_counties_500k_3089.parquet"

def load_turnout_and_geo():
    """Loads the master turnout CSV and reprojects the 120-county parquet to WGS84 GeoJSON."""
    df = pd.read_csv(MASTER_FULL_CSV)
    df = df.drop_duplicates(
        subset=["Election_Code", "Geography_Type", "Geography_Name", "Age_Group", "Sex"],
        keep="first",
    ).copy()

    df["Age_Group"] = df["Age_Group"].str.replace("OVER", "over", regex=False)
    df["Type_Order"] = df["Election_Type"].map({"Primary": 0, "General": 1}).fillna(2)
    df = df.sort_values(["Year", "Type_Order", "Geography_Name"]).reset_index(drop=True)

    gdf = gpd.read_parquet(SHAPEFILE_PATH).to_crs(epsg=4326)
    gdf["COUNTY_KEY"] = gdf["NAME"].str.upper().str.strip()
    gdf = gdf.sort_values("COUNTY_KEY").reset_index(drop=True)

    gen_summary = (
        df[(df["Geography_Type"] == "County")
           & (df["Election_Type"] == "General")
           & (df["Age_Group"] == "Total")
           & (df["Sex"] == "All")
           & (df["Year"] >= 2006)]
        .groupby("Geography_Name", as_index=False)["Total_Pct"]
        .mean()
        .rename(columns={"Geography_Name": "COUNTY_KEY", "Total_Pct": "Avg_Gen_Turnout_Pct"})
    )
    gen_summary["Avg_Gen_Turnout_Pct"] = gen_summary["Avg_Gen_Turnout_Pct"].round(1)
    gdf = gdf.merge(gen_summary, on="COUNTY_KEY", how="left")

    geojson = json.loads(gdf[["COUNTY_KEY", "NAME", "geometry"]].to_json())
    return df, gdf, geojson
