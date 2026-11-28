#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 14:46:50 2026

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

headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
sos_host = "vrsws.sos.ky.gov"
sos_path = "/liveresults/CumulativePdf"

print("Searching PDF IDs 1 to 250 for LAUREL...")

for idx in range(1, 251):
    url = f"https://{sos_host}{sos_path}/{idx}"
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            continue
        reader = PdfReader(BytesIO(r.content))
        text = next(iter(reader.pages)).extract_text() or ""

        if re.search(r"\bLAUREL\b", text, re.IGNORECASE):
            print(f"\n=== Found LAUREL at PDF ID {idx} ===")
            print("\n".join(text.splitlines()[:22]))
            print("=====================================")

            # Try Hart InterCivic format, then standard format, then 'Cast Votes:' sum
            m1 = re.search(r"Registered Voters\s+([\d,]+)\s+of\s+[\d,]+", text, re.IGNORECASE)
            m2 = re.search(r"Ballots\s+Cast(?:\s*-\s*Total)?[:\s]+([\d,]+)", text, re.IGNORECASE)
            match = m1 or m2
            if match:
                val = int(match.group(1).replace(",", ""))
                df.loc[df["Join_Name"] == "LAUREL", "Ballots_Cast"] = val
                df.loc[df["Join_Name"] == "LAUREL", "PDF_ID"] = idx
                print(f"Patched LAUREL (ID {idx}): {val:,} ballots cast")
                break
    except Exception:
        pass

df["Turnout_Pct"] = (df["Ballots_Cast"] / df["Registered"]) * 100
df.to_csv(turnout_csv, index=False)

print(f"\nFinal Valid Count: {df['Ballots_Cast'].notna().sum()} of 120 counties!")
