#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 11:20:19 2026

@author: linuxlaptop
"""

import glob
import os
import re
import pandas as pd
import pdfplumber

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
RES_2026_DIR = os.path.join(BASE_DIR, "results", "2026")
OUT_PRECINCT_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_2026_precinct_results.csv"
)
OUT_COUNTY_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_2026_county_results.csv"
)

ESS_PRECINCT_RE = re.compile(r"^([A-Z]\d{3}(?:\s+[A-Z])?)\s+(.+)$")
ESS_CAND_RE = re.compile(
    r"^(?:(REP|DEM|KYP|KY|IND|LIB|GRN|CON|REF|SWP|NON|W)\s+)?(.+?)"
    r"((?:\s+[\d,]+){1,6})$"
)
ESS_SKIP_PREFIXES = (
    "Precinct Summary",
    "Summary Results",
    "2026 General",
    "2026 Primary",
    "May 19, 2026",
    "November 3, 2026",
    "Statistics",
    "TOTAL",
    "Excused",
    "6 Day",
    "Registered Voters",
    "Ballots Cast",
    "Voter Turnout",
    "Vote For",
    "Contest Totals",
    "Write-In Totals",
    "Not Assigned",
    "Undervotes",
    "Overvotes",
    "Total Votes Cast",
)


def extract_county_from_filename(fname):
  stem = os.path.splitext(fname)[0]
  stem = re.sub(r"^2026_[gp]_", "", stem, flags=re.I)
  stem = re.sub(r"_ocr$", "", stem, flags=re.I)
  return stem.replace("_", " ").strip().upper()


def parse_ess(pdf_path, election_code, county):
  rows = []
  curr_precinct = "COUNTY_TOTAL"
  curr_precinct_name = ""
  curr_office = "UNKNOWN"
  curr_prim_party = ""

  with pdfplumber.open(pdf_path) as pdf:
    for page in pdf.pages:
      text = page.extract_text() or ""
      lines = [l.strip() for l in text.splitlines() if l.strip()]
      for idx, line in enumerate(lines):
        if idx > 0 and (
            "County, Kentucky" in lines[idx - 1]
            or "County, KY" in lines[idx - 1]
            or re.search(r"2026\s+\w+\s+County", lines[idx - 1], re.I)
        ):
          m_p = ESS_PRECINCT_RE.match(line)
          if m_p:
            curr_precinct = m_p.group(1).split()[0].upper()
            curr_precinct_name = m_p.group(2).strip()
            continue

        if any(line.startswith(p) for p in ESS_SKIP_PREFIXES):
          continue
        if (
            "County, Kentucky" in line
            or "County, KY" in line
            or re.search(r"2026\s+\w+\s+County", line, re.I)
        ):
          continue

        m_cand = ESS_CAND_RE.match(line)
        if m_cand:
          party = (m_cand.group(1) or curr_prim_party or "").strip()
          if party == "KY":
            party = "KYP"
          cand_name = m_cand.group(2).strip()
          nums = [int(x.replace(",", "")) for x in m_cand.group(3).split()]

          v_tot = nums[0]
          v_mail = nums[1] if len(nums) >= 2 else 0
          v_ev6 = nums[2] if len(nums) >= 3 else 0
          v_ev3 = nums[3] if len(nums) >= 4 else 0
          v_eday = (
              nums[4]
              if len(nums) >= 5
              else (nums[1] if len(nums) == 2 else 0)
          )

          rows.append({
              "election": election_code,
              "vendor": "ESS",
              "county": county,
              "precinct_code": curr_precinct,
              "precinct_name": curr_precinct_name,
              "office": curr_office,
              "primary_party": curr_prim_party,
              "party": party,
              "candidate": cand_name,
              "absentee_votes": v_ev6,
              "mail_votes": v_mail,
              "early_votes": v_ev3,
              "election_day_votes": v_eday,
              "total_votes": v_tot,
          })
          continue

        if len(line) >= 3 and not line[0].isdigit():
          m_prim = re.match(r"^(REP|DEM)\s+(.+)$", line)
          if m_prim:
            curr_prim_party = m_prim.group(1)
            curr_office = m_prim.group(2).strip()
          else:
            curr_office = line
            if election_code == "2026_G":
              curr_prim_party = ""

  return rows


# 1. Load existing precinct CSV and identify already-parsed (election, county) pairs
df_existing = pd.read_csv(OUT_PRECINCT_CSV, low_memory=False)
already_done = set(zip(df_existing["election"], df_existing["county"]))
print(f"Loaded {len(df_existing):,} existing rows.")

new_rows = []
for fpath in sorted(glob.glob(os.path.join(RES_2026_DIR, "*.pdf"))):
  fname = os.path.basename(fpath)
  if "statewide" in fname.lower():
    continue
  election_code = "2026_P" if fname.lower().startswith("2026_p_") else "2026_G"
  county = extract_county_from_filename(fname)

  if (election_code, county) in already_done:
    continue

  with pdfplumber.open(fpath) as pdf:
    first_txt = (pdf.pages[0].extract_text() or "") if pdf.pages else ""
  if not first_txt.strip():
    print(f"  Skipping image-only scan: {fname}")
    continue

  print(f"  Parsing missing file: {fname} ({election_code} - {county})...")
  new_rows.extend(parse_ess(fpath, election_code, county))

print(f"Extracted {len(new_rows):,} new precinct-candidate rows.")

# 2. Combine, backfill primary parties, and save both CSVs
df_combined = pd.concat(
    [df_existing, pd.DataFrame(new_rows)], ignore_index=True
)
df_combined["primary_party"] = df_combined["primary_party"].fillna("")
df_combined["party"] = df_combined["party"].fillna("")

ess_prim_map = (
    df_combined[
        (df_combined["election"] == "2026_P")
        & (df_combined["primary_party"].isin(["REP", "DEM"]))
    ]
    .dropna(subset=["candidate"])
    .set_index("candidate")["primary_party"]
    .to_dict()
)

mask_harp_prim = (df_combined["election"] == "2026_P") & (
    df_combined["primary_party"] == ""
)
df_combined.loc[mask_harp_prim, "primary_party"] = (
    df_combined.loc[mask_harp_prim, "candidate"].map(ess_prim_map).fillna("")
)
df_combined.loc[mask_harp_prim & (df_combined["party"] == ""), "party"] = (
    df_combined.loc[mask_harp_prim, "primary_party"]
)

df_combined.to_csv(OUT_PRECINCT_CSV, index=False)

vote_cols = [
    "absentee_votes",
    "mail_votes",
    "early_votes",
    "election_day_votes",
    "total_votes",
]
df_county = (
    df_combined.groupby(
        ["election", "county", "office", "primary_party", "party", "candidate"],
        dropna=False,
    )[vote_cols]
    .sum()
    .reset_index()
)
df_county.to_csv(OUT_COUNTY_CSV, index=False)

print("\nUpdated counties extracted by election:")
print(df_county.groupby("election")["county"].nunique())
