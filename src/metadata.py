#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:12:20 2026

@author: linuxlaptop
"""

from pathlib import Path
import re


def parse_filename_metadata(pdf_path: Path) -> dict:
    """
    Extracts Year, Election_Type, and Report_Scope from KY SBE PDF filenames.
    Handles patterns like:
      - '2026P Turnout Age Gender.pdf'
      - '2024G_Turnout_Age_Gender_Party.pdf'
      - '2012G_County_Turnout_by_Age_Gender_Party.pdf'
      - '2012P_Statewide_Turnout_by_Age_Gender_Party.pdf'
    """
    name = pdf_path.stem
    upper_name = name.upper()

    # 1. Extract 4-digit year (1980-2029)
    year_match = re.search(r"(19\d{2}|20\d{2})", name)
    year = int(year_match.group(1)) if year_match else None

    # 2. Extract Election Type (Primary vs General)
    election_type = "Unknown"
    if year_match:
        after_year = upper_name[year_match.end():].lstrip(" _-")
        if after_year.startswith("P") or "PRIMARY" in upper_name:
            election_type = "Primary"
        elif after_year.startswith("G") or "GENERAL" in upper_name:
            election_type = "General"
    elif "PRIMARY" in upper_name:
        election_type = "Primary"
    elif "GENERAL" in upper_name:
        election_type = "General"

    # 3. Determine geographic scope from filename (useful for 2000-2012 split files)
    if "STATEWIDE" in upper_name and "COUNTY" not in upper_name:
        scope = "Statewide_Only"
    elif "COUNTY" in upper_name and "STATEWIDE" not in upper_name:
        scope = "County_Only"
    else:
        scope = "Combined"

    election_code = f"{year}{election_type[0]}" if year and election_type != "Unknown" else name

    return {
        "Source_File": pdf_path.name,
        "Election_Code": election_code,
        "Year": year,
        "Election_Type": election_type,
        "File_Scope": scope,
    }
