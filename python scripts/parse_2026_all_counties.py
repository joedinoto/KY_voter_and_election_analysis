#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Dec  8 17:12:54 2026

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

# Regex patterns for Format A (Harp / Hart)
HARP_PRECINCT_RE = re.compile(
    r"^([A-Z]\d{3}(?:-[A-Z0-9]+)?)\s+([\d,]+)\s+ballots cast", re.I
)
HARP_CAND_RE = re.compile(
    r"^(.+?)(?:\s+(REP|DEM|KY|IND|LIB|GRN|CON|REF|SWP|NON|W))?\s+"
    r"([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%$"
)
HARP_SKIP_PREFIXES = (
    "Precinct Results",
    "Summary Results",
    "GENERAL ELECTION",
    "PRIMARY ELECTION",
    "Ballots Cast",
    "OFFICIAL BALLOT",
    "Polling Places",
    "Run Time",
    "Run Date",
    "Choice Party",
    "Cast Votes:",
    "Undervotes:",
    "Overvotes:",
    "Registered Voters",
    "Voter Turnout",
)

# Regex patterns for Format B (ES&S)
ESS_PRECINCT_RE = re.compile(r"^([A-Z]\d{3}(?:\s+[A-Z])?)\s+(.+)$")
ESS_CAND_RE = re.compile(
    r"^(?:(REP|DEM|KYP|KY|IND|LIB|GRN|CON|REF|SWP|NON|W)\s+)?(.+?)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$"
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
)


def extract_county_from_filename(fname):
  # e.g., 2026_g_clark.pdf -> CLARK, 2026_p_elliott_ocr.pdf -> ELLIOTT
  stem = os.path.splitext(fname)[0]
  stem = re.sub(r"^2026_[gp]_", "", stem, flags=re.I)
  stem = re.sub(r"_ocr$", "", stem, flags=re.I)
  return stem.replace("_", " ").strip().upper()


def parse_harp_hart(pdf_path, election_code, county):
  rows = []
  curr_precinct = "COUNTY_TOTAL"
  curr_precinct_name = ""
  curr_office = "UNKNOWN"
  curr_prim_party = ""

  with pdfplumber.open(pdf_path) as pdf:
    for page in pdf.pages:
      text = page.extract_text() or ""
      for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
          continue

        # Check precinct header (e.g., "A101 1,094 ballots cast")
        m_prec = HARP_PRECINCT_RE.match(line)
        if m_prec:
          curr_precinct = m_prec.group(1).upper()
          continue

        # Skip boilerplate lines
        if any(line.startswith(p) for p in HARP_SKIP_PREFIXES):
          continue
        if re.match(r"^\d{1,2}/\d{1,2}/2026$", line) or re.match(
            r"^[\d,]+$", line
        ):
          continue
        if re.match(r"^\d+\s+of\s+\d+\s*=", line):
          continue

        # Check candidate vote row (5 pairs of votes + percentages)
        m_cand = HARP_CAND_RE.match(line)
        if m_cand:
          cand_name = m_cand.group(1).strip()
          party = (m_cand.group(2) or curr_prim_party or "").strip()
          if party == "KY":
            party = "KYP"
          if "(W)" in cand_name and not party:
            party = "WRI"

          v_abs = int(m_cand.group(3).replace(",", ""))
          v_mail = int(m_cand.group(4).replace(",", ""))
          v_early = int(m_cand.group(5).replace(",", ""))
          v_eday = int(m_cand.group(6).replace(",", ""))
          v_tot = int(m_cand.group(7).replace(",", ""))

          rows.append({
              "election": election_code,
              "vendor": "Harp_Hart",
              "county": county,
              "precinct_code": curr_precinct,
              "precinct_name": curr_precinct_name,
              "office": curr_office,
              "primary_party": curr_prim_party,
              "party": party,
              "candidate": cand_name,
              "absentee_votes": v_abs,
              "mail_votes": v_mail,
              "early_votes": v_early,
              "election_day_votes": v_eday,
              "total_votes": v_tot,
          })
          continue

        # Otherwise treat as contest/office title line
        cleaned_off = re.sub(
            r"\s*-\s*\(Vote for.*?\)\s*$", "", line, flags=re.I
        ).strip()
        if len(cleaned_off) >= 3:
          if cleaned_off.upper() in (
              "REPUBLICAN PRIMARY",
              "DEMOCRATIC PRIMARY",
          ):
            curr_prim_party = "REP" if "REPUBLICAN" in cleaned_off.upper() else "DEM"
          else:
            curr_office = cleaned_off
            if election_code == "2026_G":
              curr_prim_party = ""

  return rows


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
        # Detect precinct header right after "<County> County, Kentucky"
        if idx > 0 and "County, Kentucky" in lines[idx - 1]:
          m_p = ESS_PRECINCT_RE.match(line)
          if m_p:
            curr_precinct = m_p.group(1).split()[0].upper()
            curr_precinct_name = m_p.group(2).strip()
            continue

        if any(line.startswith(p) for p in ESS_SKIP_PREFIXES):
          continue
        if "County, Kentucky" in line:
          continue

        # Check candidate vote row (5 integer columns: TOTAL, Mail, EV6, EV3, Election Day)
        m_cand = ESS_CAND_RE.match(line)
        if m_cand:
          party = (m_cand.group(1) or curr_prim_party or "").strip()
          if party == "KY":
            party = "KYP"
          cand_name = m_cand.group(2).strip()

          v_tot = int(m_cand.group(3).replace(",", ""))
          v_mail = int(m_cand.group(4).replace(",", ""))
          v_ev6 = int(m_cand.group(5).replace(",", ""))
          v_ev3 = int(m_cand.group(6).replace(",", ""))
          v_eday = int(m_cand.group(7).replace(",", ""))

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

        # Contest header line (e.g., "REP UNITED STATES SENATOR" or "UNITED STATES SENATOR")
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


all_rows = []
pdf_files = sorted(glob.glob(os.path.join(RES_2026_DIR, "*.pdf")))
print(f"Scanning {len(pdf_files)} PDFs in {RES_2026_DIR}...")

for fpath in pdf_files:
  fname = os.path.basename(fpath)
  if "statewide" in fname.lower():
    continue

  election_code = "2026_P" if fname.lower().startswith("2026_p_") else "2026_G"
  county = extract_county_from_filename(fname)

  with pdfplumber.open(fpath) as pdf:
    first_txt = (pdf.pages[0].extract_text() or "") if pdf.pages else ""

  if not first_txt.strip():
    print(f"  Skipping image-only scan (run ocrmypdf first): {fname}")
    continue

  if "OFFICIAL BALLOT FOR" in first_txt or "Choice Party" in first_txt:
    extracted = parse_harp_hart(fpath, election_code, county)
  else:
    extracted = parse_ess(fpath, election_code, county)

  all_rows.extend(extracted)

df_precinct = pd.DataFrame(all_rows)

# Build a candidate -> primary_party dictionary from ES&S primary contests
ess_prim_map = (
    df_precinct[
        (df_precinct["election"] == "2026_P")
        & (df_precinct["primary_party"].isin(["REP", "DEM"]))
    ]
    .dropna(subset=["candidate"])
    .set_index("candidate")["primary_party"]
    .to_dict()
)

# Backfill primary_party and party on Harp/Hart 2026_P rows
mask_harp_prim = (df_precinct["election"] == "2026_P") & (
    df_precinct["primary_party"] == ""
)
df_precinct.loc[mask_harp_prim, "primary_party"] = (
    df_precinct.loc[mask_harp_prim, "candidate"].map(ess_prim_map).fillna("")
)
df_precinct.loc[mask_harp_prim & (df_precinct["party"] == ""), "party"] = (
    df_precinct.loc[mask_harp_prim, "primary_party"]
)

df_precinct.to_csv(OUT_PRECINCT_CSV, index=False)

# Aggregate countywide totals across all precincts
vote_cols = [
    "absentee_votes",
    "mail_votes",
    "early_votes",
    "election_day_votes",
    "total_votes",
]
df_county = (
    df_precinct.groupby(
        ["election", "county", "office", "primary_party", "party", "candidate"],
        dropna=False,
    )[vote_cols]
    .sum()
    .reset_index()
)
df_county.to_csv(OUT_COUNTY_CSV, index=False)

print(f"\nSaved precinct results -> {OUT_PRECINCT_CSV}")
print(f"  Total precinct-candidate rows: {len(df_precinct):,}")
print(f"Saved countywide results -> {OUT_COUNTY_CSV}")
print(f"  Total county-candidate rows:   {len(df_county):,}")
print("\nCounties extracted by election:")
print(df_county.groupby("election")["county"].nunique())
