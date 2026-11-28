#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 14:41:15 2026

@author: linuxlaptop
"""

from pathlib import Path
from io import BytesIO
import re
import requests
import pandas as pd
from pypdf import PdfReader

base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
csv_dir = base_dir / "output_csv"
turnout_csv = csv_dir / "ky_nov_2026_turnout_by_county.csv"

df = pd.read_csv(turnout_csv, dtype={"County_Code": str})
used_ids = set(df["PDF_ID"].dropna().astype(int))
missing_names = set(df[df["Ballots_Cast"].isna()]["Join_Name"])

print("Looking for:", sorted(missing_names))

headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
sos_host = "vrsws.sos.ky.gov"
sos_path = "/liveresults/CumulativePdf"

county_pattern = re.compile(r"\b(" + "|".join(re.escape(c) for c in missing_names) + r")\s+COUNTY\b", re.IGNORECASE)

for idx in range(1, 136):
    if idx in used_ids:
        continue

    pdf_url = f"https://{sos_host}{sos_path}/{idx}"
    try:
        r = requests.get(pdf_url, headers=headers, timeout=15)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            continue

        reader = PdfReader(BytesIO(r.content))
        text = next(iter(reader.pages)).extract_text() or ""

        c_match = county_pattern.search(text)
        if not c_match:
            continue

        c_name = c_match.group(1).strip().upper()
        print(f"\n=== Found {c_name} at PDF ID {idx} ===")
        print("\n".join(text.splitlines()[:25]))
        print("====================================")

        # Broad pattern: catches 'Ballots Cast', 'Total Ballots', 'Cast Votes', or 'Total Votes'
        cast_match = re.search(
            r"(?:Total\s+Ballots\s+Cast|Ballots\s+Cast(?:\s*-\s*Total)?|Total\s+Ballots|Total\s+Votes)[:\s]+([\d,]+)",
            text,
            re.IGNORECASE
        )
        reg_match = re.search(
            r"(?:Total\s+Registered\s+Voters|Registered\s+Voters(?:\s*-\s*Total)?|Registered\s+Voters)[:\s]+([\d,]+)",
            text,
            re.IGNORECASE
        )

        if cast_match:
            ballots = int(cast_match.group(1).replace(",", ""))
            sos_reg = int(reg_match.group(1).replace(",", "")) if reg_match else None
            mask = df["Join_Name"] == c_name
            df.loc[mask, "Ballots_Cast"] = ballots
            df.loc[mask, "SOS_Registered"] = sos_reg
            df.loc[mask, "PDF_ID"] = idx
            print(f"-> Parsed {c_name}: {ballots:,} ballots cast")

    except Exception as e:
        print(f"ID {idx} error: {e}")

df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100
df.to_csv(turnout_csv, index=False)

still_missing = df[df["Ballots_Cast"].isna()]["County_Name"].tolist()
print(f"\nFinal Matched Count: {df['Ballots_Cast'].notna().sum()} of 120 counties!")
if still_missing:
    print("Still missing:", still_missing)
