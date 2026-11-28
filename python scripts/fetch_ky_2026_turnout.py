#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 14:12:11 2026

@author: linuxlaptop
"""
from pathlib import Path
from io import BytesIO
import re
import time
import requests
import pandas as pd
from pypdf import PdfReader

base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
csv_dir.mkdir(parents=True, exist_ok=True)

clean_reg_csv = csv_dir / "ky_voter_registration_clean_120_counties.csv"
output_turnout_csv = csv_dir / "ky_nov_2026_turnout_by_county.csv"

reg_df = pd.read_csv(clean_reg_csv, dtype={"County_Code": str})
nov_reg = (
    reg_df[reg_df["Year_Month"] == "2026-10"]
    .drop_duplicates(subset=["County_Code"], keep="first")
    .sort_values("County_Code")
    .reset_index(drop=True)
)
nov_reg["Join_Name"] = nov_reg["County_Name"].str.upper().str.strip()
valid_counties = sorted(nov_reg["Join_Name"].tolist(), key=len, reverse=True)
county_pattern = re.compile(r"\b(" + "|".join(re.escape(c) for c in valid_counties) + r")\s+COUNTY\b", re.IGNORECASE)

headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
sos_host = "vrsws.sos.ky.gov"
sos_path = "/liveresults/CumulativePdf"

parsed_by_county = {}

print("Scanning PDF IDs 1 to 135 (matching both ES&S and Harp Enterprises PDF formats)...")

for idx in range(1, 136):
    pdf_url = f"https://{sos_host}{sos_path}/{idx}"

    resp = None
    for attempt in range(3):
        try:
            r = requests.get(pdf_url, headers=headers, timeout=15)
            if r.status_code == 200 and r.content.startswith(b"%PDF"):
                resp = r
            break
        except Exception:
            time.sleep(1.0)

    if resp is None:
        continue

    try:
        reader = PdfReader(BytesIO(resp.content))
        first_page = next(iter(reader.pages))
        text = first_page.extract_text() or ""

        if idx in (3, 58):
            print(f"\n--- Sample text from PDF ID {idx} ---")
            print("\n".join(text.splitlines()[:18]))
            print("------------------------------------\n")

        c_match = county_pattern.search(text)
        if not c_match:
            continue

        c_name = c_match.group(1).strip().upper()

        cast_match = re.search(r"(?:Total\s+)?Ballots\s+Cast(?:\s*-\s*Total)?[:\s]+([\d,]+)", text, re.IGNORECASE)
        reg_match = re.search(r"(?:Total\s+)?Registered\s+Voters(?:\s*-\s*Total)?[:\s]+([\d,]+)", text, re.IGNORECASE)

        if cast_match:
            ballots_cast = int(cast_match.group(1).replace(",", ""))
            sos_reg = int(reg_match.group(1).replace(",", "")) if reg_match else None
            parsed_by_county[c_name] = {
                "Join_Name": c_name,
                "SOS_Registered": sos_reg,
                "Ballots_Cast": ballots_cast,
                "PDF_ID": idx,
            }
            print(f"  [ID {idx:03d}] {c_name:<15} -> {ballots_cast:,} ballots cast")

        time.sleep(0.15)
    except Exception as e:
        print(f"  [ID {idx:03d}] Read error: {e}")

parsed_df = pd.DataFrame(list(parsed_by_county.values()))
merged = nov_reg[["County_Code", "County_Name", "Join_Name", "Registered"]].merge(
    parsed_df, on="Join_Name", how="left"
)
merged["Turnout_Pct"] = (merged["Ballots_Cast"] / merged["Registered"]) * 100
merged.to_csv(output_turnout_csv, index=False)

missing = merged[merged["Ballots_Cast"].isna()]["County_Name"].tolist()
print(f"\nMatched {merged['Ballots_Cast'].notna().sum()} of 120 counties!")
if missing:
    print("Missing counties:", missing)
print(f"Saved turnout dataset to: {output_turnout_csv}")
