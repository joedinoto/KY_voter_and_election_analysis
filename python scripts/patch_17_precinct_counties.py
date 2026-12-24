#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 18:11:09 2026

@author: linuxlaptop
"""

import os
import re
import geopandas as gpd
import pandas as pd

try:
  from pypdf import PdfReader
except ImportError:
  from PyPDF2 import PdfReader

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
RES_2026 = os.path.join(BASE_DIR, "results", "2026")
P_CSV = os.path.join(BASE_DIR, "output_csv", "ky_2026_precinct_results.csv")

TARGET_COS = [
    "ADAIR", "BRACKEN", "CLINTON", "CRITTENDEN", "ELLIOTT", "JACKSON",
    "KNOTT", "KNOX", "LAUREL", "LETCHER", "MADISON", "MARTIN",
    "MENIFEE", "MORGAN", "OHIO", "POWELL", "WASHINGTON", "WOLFE",
]

ESS_PREC_RE = re.compile(r"^([A-Z]\d{3})\s+(.+)$")
ESS_CAND_RE = re.compile(
    r"^(?:(REP|DEM|KYP|KY|IND|LIB|GRN|CON|REF|SWP|NON|W)\s+)?([A-Za-z.\"'(),\-\s]+?)"
    r"((?:\s*[\d,]+){1,6})$"
)
ESS_SKIP = (
    "Summary Results", "Precinct Summary", "2026 General", "2026 Primary",
    "November 3, 2026", "May 19, 2026", "NOVEMBER GENERAL", "Statistics",
    "TOTAL", "Excused", "6 Day", "Day Excuse", "Registered Voters",
    "Ballots Cast", "Voter Turnout", "Vote For", "Contest Totals",
    "Write-In Totals", "Not Assigned", "Undervotes", "Overvotes",
    "Total Votes Cast", "Straight Party", "OFFICIAL RESULTS",
)

HARP_PREC_RE = re.compile(r"^([A-Z]\d{3})\s+[\d,]+\s+(?:ballots cast|of\s+\d)", re.I)
HARP_CAND_RE = re.compile(
    r"^(.+?)(?:\s+(REP|DEM|KY|IND|LIB|GRN|CON|REF|SWP|NON|W))?\s+"
    r"([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%$"
)
HARP_SKIP = (
    "Precinct Results", "Official Results", "PRIMARY ELECTION", "GENERAL ELECTION",
    "Registered Voters", "Election Night", "Polling Places", "Precincts Reporting",
    "Run Time", "Run Date", "Choice Party", "Cast Votes:", "Undervotes:", "Overvotes:",
)

REP_P_CANDS = re.compile(r"BARR|CAMERON|FARIS|MORRIS|WASHINGTON|FREDRICK|CATLETT|DUNCAN|HOLLIDAY|SHELLEY|WENZEL|LEON", re.I)
DEM_P_CANDS = re.compile(r"BOOKER|McGRATH|STEVENSON|ROMANS|FORSYTHE|THOMPSON|BLANTON", re.I)

def parse_pdf_auto(pdf_path, election_code, county):
  reader = PdfReader(pdf_path)
  if len(reader.pages) <= 8:
    return []
  first_txt = reader.pages[0].extract_text() or ""
  is_harp = ("registered voters =" in first_txt.lower()) or ("ballots cast" in first_txt.lower() and "choice party" in first_txt.lower())

  rows = []
  curr_prec, curr_name, curr_off, curr_prim = "COUNTY_TOTAL", "", "UNKNOWN", ""

  for page in reader.pages:
    lines = [l.strip() for l in (page.extract_text() or "").splitlines() if l.strip()]
    for line in lines:
      if is_harp:
        m_p = HARP_PREC_RE.match(line)
        if m_p:
          curr_prec = m_p.group(1).upper()
          continue
        if any(line.startswith(p) for p in HARP_SKIP) or re.match(r"^[\d,]+$", line) or re.match(r"^\d+/\d+/2026$", line):
          continue
        m_c = HARP_CAND_RE.match(line)
        if m_c:
          cand = m_c.group(1).strip()
          party = (m_c.group(2) or "").strip()
          p_party = ""
          if election_code == "2026_P":
            if REP_P_CANDS.search(cand):
              p_party = party = "REP"
            elif DEM_P_CANDS.search(cand):
              p_party = party = "DEM"
          rows.append({
              "election": election_code, "vendor": "Harp_Hart", "county": county,
              "precinct_code": curr_prec, "precinct_name": "",
              "office": curr_off, "primary_party": p_party, "party": party,
              "candidate": cand,
              "absentee_votes": int(m_c.group(3).replace(",", "")),
              "mail_votes": int(m_c.group(4).replace(",", "")),
              "early_votes": int(m_c.group(5).replace(",", "")),
              "election_day_votes": int(m_c.group(6).replace(",", "")),
              "total_votes": int(m_c.group(7).replace(",", "")),
          })
          continue
        cleaned = re.sub(r"\s*-\s*\(Vote for.*?\)\s*$", "", line, flags=re.I).strip()
        if len(cleaned) >= 3:
          curr_off = cleaned
      else:
        m_p = ESS_PREC_RE.match(line)
        if m_p and not any(line.startswith(s) for s in ESS_SKIP) and not re.search(r"\d+$", line):
          curr_prec = m_p.group(1).upper()
          curr_name = m_p.group(2).strip()
          continue
        if any(line.startswith(p) for p in ESS_SKIP) or f"{county.title()} County" in line or "General Election" in line or "Primary Election" in line:
          continue
        m_c = ESS_CAND_RE.match(line)
        if m_c:
          cand = m_c.group(2).strip()
          if len(cand) < 3 or cand in ("Republican Party", "Democratic Party", "Kentucky Party"):
            continue
          party = (m_c.group(1) or curr_prim or "").strip()
          if party == "KY":
            party = "KYP"
          p_party = curr_prim
          if election_code == "2026_P" and not p_party:
            if REP_P_CANDS.search(cand):
              p_party = party = "REP"
            elif DEM_P_CANDS.search(cand):
              p_party = party = "DEM"
          nums = [int(x.replace(",", "")) for x in m_c.group(3).split()]
          rows.append({
              "election": election_code, "vendor": "ESS", "county": county,
              "precinct_code": curr_prec, "precinct_name": curr_name,
              "office": curr_off, "primary_party": p_party, "party": party,
              "candidate": cand,
              "absentee_votes": nums[2] if len(nums) >= 3 else 0,
              "mail_votes": nums[1] if len(nums) >= 2 else 0,
              "early_votes": nums[3] if len(nums) >= 4 else 0,
              "election_day_votes": nums[4] if len(nums) >= 5 else 0,
              "total_votes": nums[0],
          })
          continue
        if len(line) >= 3 and not line[0].isdigit():
          m_prim = re.match(r"^(REP|DEM)\s+(.+)$", line)
          if m_prim:
            curr_prim = m_prim.group(1)
            curr_off = m_prim.group(2).strip()
          else:
            curr_off = line
            if election_code == "2026_G":
              curr_prim = ""
  return rows

df_p = pd.read_csv(P_CSV, low_memory=False)
new_all = []
replaced_pairs = []

for co in TARGET_COS:
  for el, prefix in [("2026_G", "2026_g_"), ("2026_P", "2026_p_")]:
    fpath = os.path.join(RES_2026, f"{prefix}{co.lower()}.pdf")
    if os.path.exists(fpath):
      parsed = parse_pdf_auto(fpath, el, co)
      prec_only = [r for r in parsed if r["precinct_code"] != "COUNTY_TOTAL"]
      if len(prec_only) > 0:
        new_all.extend(prec_only)
        replaced_pairs.append((el, co))
        print(f"  {co:<12} {el}: extracted {len(prec_only):,} precinct rows")

for el, co in replaced_pairs:
  df_p = df_p[~((df_p["election"] == el) & (df_p["county"] == co))].copy()

df_add = pd.DataFrame(new_all)
bad_cand = re.compile(r"^(Total Votes Cast|Contest Totals|Write-In Totals|Not Assigned|MAGISTRATE|CONSTABLE|JUSTICE OF THE PEACE|MEMBER BOARD)", re.I)
df_add = df_add[~df_add["candidate"].astype(str).str.match(bad_cand)].copy()

df_p = pd.concat([df_p, df_add], ignore_index=True)
df_p.to_csv(P_CSV, index=False)
print(f"\nUpdated {P_CSV} with {len(df_add):,} true precinct rows across {len(replaced_pairs)} county-elections!")
