#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:21:04 2026

@author: linuxlaptop
"""
import pandas as pd

def validate_election_df(df: pd.DataFrame, meta: dict) -> dict:
    """
    Audits an extracted election DataFrame for completeness and layout shifts.
    """
    audit = {
        "Source_File": meta["Source_File"],
        "Election_Code": meta["Election_Code"],
        "Year": meta["Year"],
        "Election_Type": meta["Election_Type"],
        "Total_Rows": len(df),
        "Counties_Parsed": 0,
        "Unknown_Geo_Rows": 0,
        "Status": "OK",
        "Notes": "",
    }

    if df.empty:
        audit["Status"] = "FAILED_EMPTY"
        audit["Notes"] = "0 rows extracted (scanned image-only PDF)."
        return audit

    totals = df[df["Age_Group"] == "Total"].drop_duplicates(
        subset=["Geography_Type", "Geography_Name"]
    )
    counties = totals[totals["Geography_Type"] == "County"]["Geography_Name"].nunique()
    has_statewide = (totals["Geography_Type"] == "Statewide").any()
    unknown_rows = int((df["Geography_Type"] == "Unknown").sum())

    audit["Counties_Parsed"] = counties
    audit["Unknown_Geo_Rows"] = unknown_rows

    notes = []
    if counties > 0 and counties < 120:
        audit["Status"] = "WARNING"
        notes.append(f"Expected 120 counties, found {counties}")
    elif counties == 0 and has_statewide:
        notes.append("Statewide-only report (verified)")
    elif counties == 0 and not has_statewide:
        audit["Status"] = "WARNING"
        notes.append("No County or Statewide totals found")

    if unknown_rows > 0:
        audit["Status"] = "WARNING"
        notes.append(f"{unknown_rows} rows had Unknown geography headers")

    audit["Notes"] = "; ".join(notes) if notes else "Clean extraction"
    return audit
