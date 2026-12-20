#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:34:20 2026

@author: linuxlaptop
"""

import re
import time
import random
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from config import PDF_DIR

BASE_SITE = "https://" + "elect.ky.gov"
PAGE_PATH = "/Resources/Pages/Turnout.aspx"
TURNOUT_URL = BASE_SITE + PAGE_PATH
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) KY-Turnout-Research/1.0"}


def build_clean_filename(year: str, link_text: str) -> str:
    """Builds a standardized filename from the section year and link text."""
    upper = link_text.upper()
    etype = "P" if "PRIMARY" in upper else ("G" if "GENERAL" in upper else "U")

    if "STATEWIDE" in upper and "COUNTY" not in upper:
        scope = "_Statewide"
    elif "COUNTY" in upper and "STATEWIDE" not in upper:
        scope = "_County"
    else:
        scope = ""

    return f"{year}{etype}{scope}_Turnout_Age_Gender_Party.pdf"


def scrape_turnout_pdfs(min_year: int = 1998, dry_run: bool = True):
    """
    Top (def scrape_turnout_pdfs(..., dry_run: bool = True):): 
    This is the default fallback value if someone calls the function without specifying dry_run. 
    Keeping it True is a nice safety net against accidental downloads.
    Scrapes the KY SBE Turnout page for Age/Gender/Party PDFs from min_year onward
    and saves them with standardized names into PDF_DIR.
    """
    resp = requests.get(TURNOUT_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    current_year = None
    targets = []

    for tag in soup.find_all(["h6", "a"]):
        if tag.name == "h6":
            heading_text = " ".join(tag.get_text(" ", strip=True).split())
            m = re.match(r"^(19\d{2}|20\d{2})$", heading_text)
            current_year = m.group(1) if m else None
            continue

        href = tag.get("href", "").strip()
        text = " ".join(tag.get_text(" ", strip=True).split())
        upper_text = text.upper()

        if not current_year or int(current_year) < min_year or not href:
            continue
        if "AGE" not in upper_text and "GENDER" not in upper_text:
            continue

        full_url = urljoin(TURNOUT_URL, href)
        clean_name = build_clean_filename(current_year, text)
        targets.append((current_year, text, full_url, PDF_DIR / clean_name))

    print(f"Discovered {len(targets)} Age/Gender/Party links (>= {min_year}).\n")

    for year, text, url, dest_path in targets:
        if dest_path.exists():
            print(f"[SKIP] Exists: {dest_path.name}")
            continue
        if dry_run:
            print(f"[DRY RUN] {dest_path.name}  <--  '{text}'")
            continue

        print(f"[DOWNLOADING] {dest_path.name}...")
        pdf_resp = requests.get(url, headers=HEADERS, timeout=60)
        pdf_resp.raise_for_status()
        dest_path.write_bytes(pdf_resp.content)
        time.sleep(random.uniform(1.5, 2.5))


if __name__ == "__main__":
    # Run with dry_run=True first to verify all discovered filenames!
    scrape_turnout_pdfs(min_year=1998, dry_run=False)
    '''
    Bottom (scrape_turnout_pdfs(min_year=1998, dry_run=False)): 
    This is the actual function call that executes when you press F5 in Spyder, 
    so passing dry_run=False there overrides the default and triggers the downloads.
    '''
