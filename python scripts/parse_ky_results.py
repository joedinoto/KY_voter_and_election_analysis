#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 14:39:12 2026

@author: linuxlaptop
"""

import os
import re
import pandas as pd
import pdfplumber

RESULTS_DIR = (
    "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/results"
)
OUTPUT_CSV = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/ky_statewide_results_2020_2024.csv"

KY_COUNTIES = [
    "Adair",
    "Allen",
    "Anderson",
    "Ballard",
    "Barren",
    "Bath",
    "Bell",
    "Boone",
    "Bourbon",
    "Boyd",
    "Boyle",
    "Bracken",
    "Breathitt",
    "Breckinridge",
    "Bullitt",
    "Butler",
    "Caldwell",
    "Calloway",
    "Campbell",
    "Carlisle",
    "Carroll",
    "Carter",
    "Casey",
    "Christian",
    "Clark",
    "Clay",
    "Clinton",
    "Crittenden",
    "Cumberland",
    "Daviess",
    "Edmonson",
    "Elliott",
    "Estill",
    "Fayette",
    "Fleming",
    "Floyd",
    "Franklin",
    "Fulton",
    "Gallatin",
    "Garrard",
    "Grant",
    "Graves",
    "Grayson",
    "Green",
    "Greenup",
    "Hancock",
    "Hardin",
    "Harlan",
    "Harrison",
    "Hart",
    "Henderson",
    "Henry",
    "Hickman",
    "Hopkins",
    "Jackson",
    "Jefferson",
    "Jessamine",
    "Johnson",
    "Kenton",
    "Knott",
    "Knox",
    "Larue",
    "Laurel",
    "Lawrence",
    "Lee",
    "Leslie",
    "Letcher",
    "Lewis",
    "Lincoln",
    "Livingston",
    "Logan",
    "Lyon",
    "Madison",
    "Magoffin",
    "Marion",
    "Marshall",
    "Martin",
    "Mason",
    "McCracken",
    "McCreary",
    "McLean",
    "Meade",
    "Menifee",
    "Mercer",
    "Metcalfe",
    "Monroe",
    "Montgomery",
    "Morgan",
    "Muhlenberg",
    "Nelson",
    "Nicholas",
    "Ohio",
    "Oldham",
    "Owen",
    "Owsley",
    "Pendleton",
    "Perry",
    "Pike",
    "Powell",
    "Pulaski",
    "Robertson",
    "Rockcastle",
    "Rowan",
    "Russell",
    "Scott",
    "Shelby",
    "Simpson",
    "Spencer",
    "Taylor",
    "Todd",
    "Trigg",
    "Trimble",
    "Union",
    "Warren",
    "Washington",
    "Wayne",
    "Webster",
    "Whitley",
    "Wolfe",
    "Woodford",
]

COUNTY_LOOKUP = {c.lower().replace(" ", ""): c for c in KY_COUNTIES}
NUM_RE = re.compile(r"^[\d,]+$")
PARTY_START_RE = re.compile(
    r"\b(Republican|Democratic|Libertarian|Independent|Write-In|Write In|Nonpartisan|Yes|No|Kentucky Party)\b",
    re.I,
)


def normalize_county(text):
  cleaned = re.sub(r"[^a-zA-Z]", "", text).lower()
  return COUNTY_LOOKUP.get(cleaned)


def group_words_into_rows(words, y_tol=4.5):
  if not words:
    return []
  words = sorted(words, key=lambda w: (w["top"], w["x0"]))
  rows = []
  current_row = [words[0]]
  current_y = words[0]["top"]

  for w in words[1:]:
    if abs(w["top"] - current_y) <= y_tol:
      current_row.append(w)
    else:
      rows.append(sorted(current_row, key=lambda item: item["x0"]))
      current_row = [w]
      current_y = w["top"]
  rows.append(sorted(current_row, key=lambda item: item["x0"]))
  return rows


def is_header_row(row, row_text):
  if PARTY_START_RE.search(row_text):
    return True
  # Check for ALL-CAPS candidate surnames (excluding Roman numerals/suffixes)
  for w in row:
    letters = re.sub(r"[^A-Z]", "", w["text"])
    if (
        w["text"].isupper()
        and len(letters) >= 3
        and letters not in ("III", "II", "IV", "JR", "SR", "USA", "US")
    ):
      return True
  return False


def extract_party(header_str):
  h = header_str.lower()
  if "republican" in h:
    return "REP"
  if "democratic" in h:
    return "DEM"
  if "libertarian" in h:
    return "LIB"
  if "kentucky party" in h:
    return "KYP"
  if "independent" in h:
    return "IND"
  if "write-in" in h or "write in" in h:
    return "WRI"
  if "nonpartisan" in h:
    return "NP"
  return "OTH"


def clean_candidate_name(header_str):
  cleaned = re.sub(
      r"\b(Republican|Democratic|Libertarian|Kentucky|Independent)\s+Party\b",
      "",
      header_str,
      flags=re.I,
  )
  cleaned = re.sub(
      r"\b(Independent|Write-In|Write In|Nonpartisan)\b",
      "",
      cleaned,
      flags=re.I,
  )
  cleaned = re.sub(r"\s+", " ", cleaned).strip()
  return cleaned


def clean_office_string(raw_office):
  # Clean minor OCR punctuation/spacing artifacts so continuation pages match identically
  cleaned = re.sub(r"\s+", " ", raw_office).strip()
  cleaned = re.sub(r"[._|]+$", "", cleaned).strip()
  return cleaned


def parse_pdf(pdf_path, year):
  records = []
  current_office = "Unknown Office"
  print(f"Parsing {os.path.basename(pdf_path)} (Year: {year})...")

  with pdfplumber.open(pdf_path) as pdf:
    for page in pdf.pages:
      words = page.extract_words(keep_blank_chars=False)
      if not words:
        continue

      rows = group_words_into_rows(words)
      data_rows = []
      first_data_row_idx = None
      header_start_idx = None
      page_office_lines = []

      for idx, row in enumerate(rows):
        row_text = " ".join(w["text"] for w in row)

        if (
            "Commonwealth of Kentucky" in row_text
            or "Secretary of State" in row_text
        ):
          continue

        num_words = [w for w in row if NUM_RE.match(w["text"])]
        text_words = [w for w in row if not NUM_RE.match(w["text"])]

        if len(num_words) >= 1 and len(text_words) >= 1:
          left_text = " ".join(
              w["text"] for w in text_words if w["x0"] < num_words[0]["x0"]
          )
          county = normalize_county(left_text)
          if county:
            if first_data_row_idx is None:
              first_data_row_idx = idx
            data_rows.append((county, num_words))
            continue

        if first_data_row_idx is None:
          if (
              "For the office of" in row_text
              or "Official" in row_text
              or "General Election" in row_text
          ):
            continue

          if header_start_idx is None:
            if is_header_row(row, row_text):
              header_start_idx = idx
            else:
              page_office_lines.append(row_text)

      # Update current_office if this page introduced a new race title
      if page_office_lines:
        candidate_office = clean_office_string(" - ".join(page_office_lines))
        # Guard against short OCR noise lines overriding a valid office title
        if len(candidate_office) >= 5:
          current_office = candidate_office

      # If this was a section divider page (no county rows yet), keep current_office for next page
      if not data_rows or first_data_row_idx is None:
        continue

      if header_start_idx is None:
        header_start_idx = min(len(page_office_lines) + 1, first_data_row_idx)

      col_counts = [len(nums) for _, nums in data_rows]
      expected_cols = max(set(col_counts), key=col_counts.count)
      reference_rows = [
          nums for _, nums in data_rows if len(nums) == expected_cols
      ]

      col_centers = []
      for c_idx in range(expected_cols):
        xs = [(r[c_idx]["x0"] + r[c_idx]["x1"]) / 2.0 for r in reference_rows]
        col_centers.append(sum(xs) / len(xs))

      col_header_objs = [[] for _ in range(expected_cols)]
      for r_idx in range(header_start_idx, first_data_row_idx):
        for w in rows[r_idx]:
          if "Commonwealth of Kentucky" in w["text"]:
            continue
          w_center = (w["x0"] + w["x1"]) / 2.0
          nearest_col = min(
              range(expected_cols), key=lambda i: abs(col_centers[i] - w_center)
          )
          col_header_objs[nearest_col].append(w)

      candidates = []
      parties = []
      for c_idx in range(expected_cols):
        sorted_objs = sorted(
            col_header_objs[c_idx],
            key=lambda item: (round(item["top"], 1), item["x0"]),
        )
        raw_header = " ".join(item["text"] for item in sorted_objs)
        party = extract_party(raw_header)
        parties.append(party)
        cand = clean_candidate_name(raw_header)
        if not cand and party == "WRI":
          cand = f"Write-In_{c_idx + 1}"
        elif not cand:
          cand = f"Candidate_{c_idx + 1}"
        candidates.append(cand)

      for county, num_words in data_rows:
        if len(num_words) == expected_cols:
          for c_idx, nw in enumerate(num_words):
            records.append({
                "year": year,
                "office": current_office,
                "county": county,
                "candidate": candidates[c_idx],
                "party": parties[c_idx],
                "votes": int(nw["text"].replace(",", "")),
            })
        else:
          for nw in num_words:
            nw_center = (nw["x0"] + nw["x1"]) / 2.0
            c_idx = min(
                range(expected_cols),
                key=lambda i: abs(col_centers[i] - nw_center),
            )
            records.append({
                "year": year,
                "office": current_office,
                "county": county,
                "candidate": candidates[c_idx],
                "party": parties[c_idx],
                "votes": int(nw["text"].replace(",", "")),
            })

  print(f"  -> Extracted {len(records):,} county-candidate rows.")
  return records


all_records = []
files_to_parse = [
    ("2020_g_statewide.pdf", 2020),
    ("2022_g_statewide_ocr.pdf", 2022),
    ("2023_g_statewide.pdf", 2023),
    ("2024_g_statewide.pdf", 2024),
]

for fname, yr in files_to_parse:
  fpath = os.path.join(RESULTS_DIR, fname)
  if os.path.exists(fpath):
    all_records.extend(parse_pdf(fpath, yr))

df = pd.DataFrame(all_records)
df.to_csv(OUTPUT_CSV, index=False)

print(f"\nSaved master table to:\n{OUTPUT_CSV}")
print(f"Total rows: {len(df):,}")
print("\n=== COUNTY COUNTS PER MAJOR RACE ===")
for (yr, off), grp in df.groupby(["year", "office"]):
  n_counties = grp["county"].nunique()
  if n_counties >= 100 or any(
      k in str(off)
      for k in [
          "President",
          "Senator",
          "Governor",
          "Secretary of State",
          "Attorney General",
      ]
  ):
      print(f"{yr} | {n_counties:3d} counties | {off[:75]}")