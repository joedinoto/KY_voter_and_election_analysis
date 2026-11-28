#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 14:43:04 2026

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
missing_set = set(df[df["Ballots_Cast"].isna()]["Join_Name"])

headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
sos_host = "vrsws.sos.ky.gov"
sos_path = "/liveresults/CumulativePdf"

for idx in range(1, 150):
    if not missing_set:
        break
    url = f"https://{sos_host}{sos_path}/{idx}"
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            continue
        reader = PdfReader(BytesIO(r.content))
        text = next(iter(reader.pages)).extract_text() or ""

        for c_name in list(missing_set):
            if re.search(rf"\b{re.escape(c_name)}\b", text, re.IGNORECASE):
                # Hart InterCivic header format: "Registered Voters\n6057 of 0 = 0.00%"
                hart_match = re.search(r"Registered Voters\s+([\d,]+)\s+of\s+[\d,]+", text, re.IGNORECASE)
                # Standard format fallback
                std_match = re.search(r"Ballots\s+Cast(?:\s*-\s*Total)?[:\s]+([\d,]+)", text, re.IGNORECASE)

                match = hart_match or std_match
                if match:
                    val = int(match.group(1).replace(",", ""))
                    df.loc[df["Join_Name"] == c_name, "Ballots_Cast"] = val
                    df.loc[df["Join_Name"] == c_name, "PDF_ID"] = idx
                    missing_set.remove(c_name)
                    print(f"Patched {c_name} (ID {idx}): {val:,} ballots cast")
    except Exception:
        pass

df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100
df.to_csv(turnout_csv, index=False)

print(f"\nFinal Valid Count: {df['Ballots_Cast'].notna().sum()} of 120 counties")
if missing_set:
    print("Still missing:", missing_set)
