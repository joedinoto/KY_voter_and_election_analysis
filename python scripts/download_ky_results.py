#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec  6 11:58:29 2026

@author: linuxlaptop
"""

import os
import re
import time
import random
import urllib.parse
import requests
from bs4 import BeautifulSoup

# 1. Construct URLs dynamically so protocols never get stripped on copy/paste
PROTO = "https"
SEP = "://"
HOST = "elect.ky.gov"
BASE_URL = PROTO + SEP + HOST
START_PATH = "/results/2020-2029/Pages/default.aspx"
START_URL = BASE_URL + START_PATH

TARGET_DIR = (
    "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/results"
)
os.makedirs(TARGET_DIR, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}

# Complete list of all 120 Kentucky counties (sorted longest-first to avoid partial matches like "Lee")
KY_COUNTIES = sorted(
    [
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
    ],
    key=len,
    reverse=True,
)


def get_soup(url):
  resp = requests.get(url, headers=HEADERS, timeout=20)
  resp.raise_for_status()
  return BeautifulSoup(resp.text, "html.parser")


def build_clean_filename(context_text, file_url):
  raw_name = urllib.parse.unquote(
      os.path.basename(urllib.parse.urlparse(file_url).path)
  )
  ext = os.path.splitext(raw_name)[1].lower() or ".pdf"
  combined = f"{context_text} {raw_name}".lower()

  # 1. Extract 4-digit year (2020-2029)
  year_match = re.search(r"(202\d)", combined)
  year = year_match.group(1) if year_match else "unknown"

  # 2. Extract election type: g (general), p (primary), s (special)
  if "primary" in combined or re.search(r"\bpri\b", combined):
    etype = "p"
  elif "general" in combined or re.search(r"\bgen\b", combined):
    etype = "g"
  elif "special" in combined:
    etype = "s"
  else:
    etype = "u"

  # 3. Extract county name or default to statewide/recap
  county = "statewide"
  for c in KY_COUNTIES:
    if re.search(rf"\b{c.lower()}\b", combined):
      county = c.lower()
      break

  if "recap" in combined and county == "statewide":
    county = "recap_statewide"

  base = f"{year}_{etype}_{county}"
  return base, ext


# Stage 1: Gather all 2020-2029 subpages
print(f"Scanning index page: {START_URL}")
index_soup = get_soup(START_URL)
subpages = {START_URL}

for a in index_soup.find_all("a", href=True):
  full_url = urllib.parse.urljoin(START_URL, a["href"]).split("#")[0]
  if "/results/2020-2029/" in full_url and full_url.lower().endswith(".aspx"):
    subpages.add(full_url)

print(f"Found {len(subpages)} election pages in 2020-2029.")

# Stage 2: Crawl each subpage for downloadable data files (.pdf, .xls, .xlsx, .csv)
DATA_EXTS = (".pdf", ".xls", ".xlsx", ".csv")
seen_file_urls = set()
downloaded = 0

for page_url in sorted(subpages):
  print(f"\nCrawling: {page_url}")
  try:
    soup = get_soup(page_url)
  except Exception as e:
    print(f"  Error reading page: {e}")
    continue

  page_title = soup.title.string.strip() if soup.title else ""

  for a in soup.find_all("a", href=True):
    file_url = urllib.parse.urljoin(page_url, a["href"])
    path_lower = urllib.parse.urlparse(file_url).path.lower()

    if path_lower.endswith(DATA_EXTS) and file_url not in seen_file_urls:
      seen_file_urls.add(file_url)
      link_text = a.get_text(" ", strip=True)
      context = f"{page_title} {page_url} {link_text}"

      base, ext = build_clean_filename(context, file_url)
      filename = f"{base}{ext}"
      save_path = os.path.join(TARGET_DIR, filename)

      # Prevent overwriting if multiple files share the same year/type/county
      counter = 2
      while os.path.exists(save_path):
        filename = f"{base}_{counter}{ext}"
        save_path = os.path.join(TARGET_DIR, filename)
        counter += 1

      print(f"  Downloading -> {filename}")
      try:
        r = requests.get(file_url, headers=HEADERS, timeout=30)
        if r.status_code == 200:
          with open(save_path, "wb") as f:
            f.write(r.content)
          downloaded += 1
        else:
          print(f"    Failed (HTTP {r.status_code})")
        time.sleep(random.uniform(1.5, 2.5)) # Polite pause between requests
      except Exception as e:
        print(f"    Download error: {e}")

print(f"\nFinished! Saved {downloaded} files to:\n{TARGET_DIR}")
