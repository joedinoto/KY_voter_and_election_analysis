#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 16:59:00 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import pandas as pd
from pypdf import PdfReader

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
data_dir = base_dir / "data"
csv_dir = base_dir / "output_csv"

pdf_path = data_dir / "2026P Turnout Age Gender.pdf"
party_reg_csv = csv_dir / "ky_party_registration_by_county_2026-10.csv"

out_full_csv = csv_dir / "ky_2026p_turnout_by_party_age_sex_full.csv"
out_county_merged_csv = csv_dir / "ky_2026p_county_party_turnout_merged.csv"

party_reg = pd.read_csv(party_reg_csv, dtype={"County_Code": str})
party_reg["join_name"] = party_reg["County_Name"].str.upper().str.strip()
valid_counties = set(party_reg["join_name"])

reader = PdfReader(pdf_path)
print(f"Parsing {len(reader.pages)} pages from {pdf_path.name}...")

NUM_ROW_RE = re.compile(
    r"^(.*?)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)%\s*$"
)

def to_int(s):
    return int(s.replace(",", ""))

def to_float(s):
    return float(s)

def classify_header_line(ln):
    low = ln.lower().strip()
    if low == "statewide":
        return "Statewide", "Statewide"
    if re.match(r"^congressional district\s+\d+$", low):
        return "Congressional", ln.strip()
    if re.match(r"^senate district\s+\d+$", low):
        return "Senate", ln.strip()
    if re.match(r"^house district\s+\d+$", low):
        return "House", ln.strip()
    if re.match(r"^supreme court district\s+\d+$", low):
        return "Supreme Court", ln.strip()

    # Check if line is a valid Kentucky county name (with optional numeric code or 'COUNTY')
    norm = re.sub(r"^\d+\s+", "", ln.upper().strip())
    norm = re.sub(r"\s+COUNTY$", "", norm).strip()
    if norm in valid_counties:
        return "County", norm

    return None, None

records = []

for page_idx, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    current_geo_type = "Unknown"
    current_geo_name = "UNKNOWN"
    current_age_group = "All Ages"

    for ln in lines:
        # Check if this line starts a new geography block (each page holds up to 2 entities)
        g_type, g_name = classify_header_line(ln)
        if g_type is not None:
            current_geo_type = g_type
            current_geo_name = g_name
            current_age_group = "All Ages"
            continue

        m = NUM_ROW_RE.match(ln)
        if not m:
            continue

        row_label = m.group(1).strip()
        vals = m.groups()[1:]

        if row_label.lower().startswith("age group"):
            current_age_group = row_label
            sex = "All"
        elif row_label in ("Females", "Males", "None"):
            sex = row_label
        else:
            current_age_group = "Total"
            sex = "All"

        records.append({
            "Page": page_idx,
            "Geography_Type": current_geo_type,
            "Geography_Name": current_geo_name,
            "Age_Group": current_age_group,
            "Sex": sex,
            "Total_Reg": to_int(vals[0]),
            "Total_Voted": to_int(vals[1]),
            "Total_Pct": to_float(vals[2]),
            "Dem_Reg": to_int(vals[3]),
            "Dem_Voted": to_int(vals[4]),
            "Dem_Pct": to_float(vals[5]),
            "Rep_Reg": to_int(vals[6]),
            "Rep_Voted": to_int(vals[7]),
            "Rep_Pct": to_float(vals[8]),
            "Other_Reg": to_int(vals[9]),
            "Other_Voted": to_int(vals[10]),
            "Other_Pct": to_float(vals[11]),
        })

full_df = pd.DataFrame(records)
full_df.to_csv(out_full_csv, index=False)
print(f"Saved full parsed dataset ({len(full_df):,} rows) -> {out_full_csv}")

# Verify exact entity counts across all geographic levels
entity_counts = (
    full_df[full_df["Age_Group"] == "Total"]
    .drop_duplicates(subset=["Geography_Type", "Geography_Name"])
    .groupby("Geography_Type")["Geography_Name"]
    .count()
)
print("\n=== Unique Entities Parsed by Level ===")
print(entity_counts.to_string())

# Merge all 120 counties with your master county registration CSV
county_tot = full_df[
    (full_df["Geography_Type"] == "County")
    & (full_df["Age_Group"] == "Total")
    & (full_df["Sex"] == "All")
].copy()

county_tot["join_name"] = county_tot["Geography_Name"].str.upper().str.strip()
county_tot = county_tot.drop_duplicates(subset=["join_name"], keep="first")
county_tot["Rep_minus_Dem_Turnout_Gap"] = county_tot["Rep_Pct"] - county_tot["Dem_Pct"]

merged = party_reg.merge(
    county_tot[[
        "join_name", "Total_Reg", "Total_Voted", "Total_Pct",
        "Dem_Reg", "Dem_Voted", "Dem_Pct",
        "Rep_Reg", "Rep_Voted", "Rep_Pct",
        "Other_Reg", "Other_Voted", "Other_Pct",
        "Rep_minus_Dem_Turnout_Gap"
    ]],
    on="join_name",
    how="left",
)

matched = merged["Total_Voted"].notna().sum()
print(f"\nMatched {matched} of 120 counties (total rows: {len(merged)})!")
merged.drop(columns=["join_name"]).to_csv(out_county_merged_csv, index=False)
print(f"Saved complete 120-county party turnout CSV -> {out_county_merged_csv}")
