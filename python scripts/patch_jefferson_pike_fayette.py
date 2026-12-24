#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 17:31:27 2026

@author: linuxlaptop
"""

import os
import re
import pandas as pd

try:
  from pypdf import PdfReader
except ImportError:
  from PyPDF2 import PdfReader

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
RES_2026 = os.path.join(BASE_DIR, "results", "2026")
P_CSV = os.path.join(BASE_DIR, "output_csv", "ky_2026_precinct_results.csv")

ESS_CAND_RE = re.compile(
    r"^(?:(REP|DEM|KYP|KY|IND|LIB|GRN|CON|REF|SWP|NON|W)\s+)?(.+?)"
    r"((?:\s+[\d,]+){1,6})$"
)
ESS_SKIP = (
    "Summary Results", "Precinct Summary", "2026 General", "2026 Primary",
    "November 3, 2026", "May 19, 2026", "Statistics", "TOTAL", "Excused",
    "6 Day", "Day Excuse", "Registered Voters", "Ballots Cast", "Voter Turnout",
    "Vote For", "Contest Totals", "Write-In Totals", "Not Assigned",
    "Undervotes", "Overvotes", "Total Votes Cast", "Straight Party",
)

def parse_jefferson_fast(pdf_path, election_code):
  reader = PdfReader(pdf_path)
  print(f"Streaming {os.path.basename(pdf_path)} ({len(reader.pages)} pages)...")
  rows = []
  curr_prec = "COUNTY_TOTAL"
  curr_off = "UNKNOWN"
  curr_prim = ""

  for page in reader.pages:
    txt = page.extract_text() or ""
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    for idx, line in enumerate(lines):
      # Standalone precinct code (e.g., "A107") right after county/date line
      if re.match(r"^[A-Z]\d{3}$", line):
        curr_prec = line
        continue
      if any(line.startswith(p) for p in ESS_SKIP) or "Jefferson County" in line:
        continue

      m_c = ESS_CAND_RE.match(line)
      if m_c:
        party = (m_c.group(1) or curr_prim or "").strip()
        if party == "KY":
          party = "KYP"
        cand = m_c.group(2).strip()
        if cand in ("Republican Party", "Democratic Party", "Kentucky Party", "Libertarian Party"):
          continue
        nums = [int(x.replace(",", "")) for x in m_c.group(3).split()]
        rows.append({
            "election": election_code,
            "vendor": "ESS",
            "county": "JEFFERSON",
            "precinct_code": curr_prec,
            "precinct_name": "",
            "office": curr_off,
            "primary_party": curr_prim,
            "party": party,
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
          off_raw = m_prim.group(2).strip()
        else:
          off_raw = line
          if election_code == "2026_G":
            curr_prim = ""
        # Normalize "U.S. SENATOR" -> "UNITED STATES SENATOR"
        off_raw = re.sub(r"^U\.S\.\s+SENATOR", "UNITED STATES SENATOR", off_raw, flags=re.I)
        off_raw = re.sub(r"^U\.S\.\s+REP(?:RESENTATIVE)?", "UNITED STATES REPRESENTATIVE IN CONGRESS", off_raw, flags=re.I)
        curr_off = off_raw
  return rows

HARP_PREC_RE = re.compile(r"^([A-Z]\d{3})\s+[\d,]+\s+(?:ballots cast|of\s+\d)", re.I)
HARP_CAND_RE = re.compile(
    r"^(.+?)(?:\s+(REP|DEM|KY|IND|LIB|GRN|CON|REF|SWP|NON|W))?\s+"
    r"([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%\s+"
    r"([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+[\d.]+%$"
)
HARP_SKIP = (
    "Precinct Results", "PRIMARY ELECTION", "Registered Voters", "Election Night",
    "Polling Places", "Run Time", "Run Date", "Choice Party", "Cast Votes:",
    "Undervotes:", "Overvotes:",
)

def parse_pike_primary_fast(pdf_path):
  reader = PdfReader(pdf_path)
  print(f"Streaming {os.path.basename(pdf_path)} ({len(reader.pages)} pages)...")
  rows = []
  curr_prec = "COUNTY_TOTAL"
  curr_off = "UNKNOWN"
  for page in reader.pages:
    txt = page.extract_text() or ""
    for raw in txt.splitlines():
      line = raw.strip()
      if not line:
        continue
      m_p = HARP_PREC_RE.match(line)
      if m_p:
        curr_prec = m_p.group(1).upper()
        continue
      if any(line.startswith(p) for p in HARP_SKIP) or re.match(r"^[\d,]+$", line) or re.match(r"^\d+/\d+/2026$", line):
        continue
      m_c = HARP_CAND_RE.match(line)
      if m_c:
        rows.append({
            "election": "2026_P",
            "vendor": "Harp_Hart",
            "county": "PIKE",
            "precinct_code": curr_prec,
            "precinct_name": "",
            "office": curr_off,
            "primary_party": "",
            "party": (m_c.group(2) or "").strip(),
            "candidate": m_c.group(1).strip(),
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
  return rows

df_p = pd.read_csv(P_CSV, low_memory=False)
df_p = df_p[~(
    ((df_p["county"] == "JEFFERSON") & (df_p["election"].isin(["2026_G", "2026_P"])))
    | ((df_p["county"] == "PIKE") & (df_p["election"] == "2026_P"))
)].copy()

new_rows = []
new_rows.extend(parse_jefferson_fast(os.path.join(RES_2026, "2026_g_jefferson.pdf"), "2026_G"))
new_rows.extend(parse_jefferson_fast(os.path.join(RES_2026, "2026_p_jefferson.pdf"), "2026_P"))
new_rows.extend(parse_pike_primary_fast(os.path.join(RES_2026, "2026_p_pike.pdf")))

df_add = pd.DataFrame(new_rows)
bad_cand = re.compile(r"^(Total Votes Cast|Contest Totals|Write-In Totals|Not Assigned|MAGISTRATE|CONSTABLE|JUSTICE OF THE PEACE|MEMBER BOARD)", re.I)
df_add = df_add[~df_add["candidate"].astype(str).str.match(bad_cand)].copy()

df_p = pd.concat([df_p, df_add], ignore_index=True)
df_p["primary_party"] = df_p["primary_party"].fillna("")
df_p["party"] = df_p["party"].fillna("")

# Backfill primary party on Pike 2026_P rows
ess_map = (
    df_p[(df_p["election"] == "2026_P") & (df_p["primary_party"].isin(["REP", "DEM"]))]
    .dropna(subset=["candidate"])
    .set_index("candidate")["primary_party"]
    .to_dict()
)
mask_p = (df_p["election"] == "2026_P") & (df_p["primary_party"] == "")
df_p.loc[mask_p, "primary_party"] = df_p.loc[mask_p, "candidate"].map(ess_map).fillna("")
df_p.loc[mask_p & (df_p["party"] == ""), "party"] = df_p.loc[mask_p, "primary_party"]

df_p.to_csv(P_CSV, index=False)
print(f"Added {len(df_add):,} Jefferson + Pike precinct rows cleanly!")

# Patch build_2026_precinct_geoparquet.py to strip '-NAME' on Fayette precinct codes
geo_script = os.path.join(SCRIPT_DIR, "build_2026_precinct_geoparquet.py")
with open(geo_script, "r") as f:
  gcode = f.read()
gcode = gcode.replace(
    'df["Precinct_Key"] = df["precinct_code"].str.strip().str.upper()',
    'df["Precinct_Key"] = df["precinct_code"].str.strip().str.upper().str.split("-").str[0]',
)
with open(geo_script, "w") as f:
  f.write(gcode)
print("Patched Fayette '-NAME' normalization in build_2026_precinct_geoparquet.py.")
