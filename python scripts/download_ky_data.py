#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 10:23:12 2026

@author: linuxlaptop
"""

import os
import time
from urllib.parse import urljoin, unquote
import requests
from bs4 import BeautifulSoup

# Official Kentucky State Board of Elections Registration Statistics URL
BASE_URL = "https://elect.ky.gov/Resources/Pages/Registration-Statistics.aspx"

# Target folder on your Linux Mint machine
SAVE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/data"

# Create the directory if it doesn't already exist
os.makedirs(SAVE_DIR, exist_ok=True)

# Pretend to be a standard web browser so the .gov server doesn't block the script
headers = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

print(f"Fetching webpage: {BASE_URL}")
response = requests.get(BASE_URL, headers=headers)
response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

# Find all links on the page
links = soup.find_all("a", href=True)

excel_urls = []
for link in links:
    href = link["href"]
    # Check if the link points to an .xls or .xlsx file (case-insensitive)
    if href.lower().endswith((".xls", ".xlsx")):
        full_url = urljoin(BASE_URL, href)
        if full_url not in excel_urls:
            excel_urls.append(full_url)

print(f"Found {len(excel_urls)} Excel files. Starting download...\n")

for i, file_url in enumerate(excel_urls, 1):
    # Clean up the filename (e.g., turning '%20' back into spaces)
    raw_filename = os.path.basename(file_url)
    clean_filename = unquote(raw_filename)
    file_path = os.path.join(SAVE_DIR, clean_filename)

    # Skip if already downloaded
    if os.path.exists(file_path):
        print(f"[{i}/{len(excel_urls)}] Already exists, skipping: {clean_filename}")
        continue

    print(f"[{i}/{len(excel_urls)}] Downloading: {clean_filename}")
    try:
        file_resp = requests.get(file_url, headers=headers, timeout=30)
        file_resp.raise_for_status()
        
        with open(file_path, "wb") as f:
            f.write(file_resp.content)
            
        # Pause briefly to be polite to the state server
        time.sleep(0.5)
        
    except requests.exceptions.RequestException as e:
        print(f"  -> Error downloading {clean_filename}: {e}")

print("\nAll downloads complete!")
