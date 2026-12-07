#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 14:16:21 2026

@author: linuxlaptop
"""

import os
import pdfplumber

RESULTS_DIR = (
    "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/results"
)

for fname in sorted(os.listdir(RESULTS_DIR)):
  if not fname.endswith(".pdf"):
    continue
  path = os.path.join(RESULTS_DIR, fname)
  with pdfplumber.open(path) as pdf:
    first_page_text = pdf.pages[0].extract_text() or ""
    tables = pdf.pages[0].extract_tables()
    print(f"=== {fname} (Pages: {len(pdf.pages)}) ===")
    print(f"Tables detected on Page 1: {len(tables)}")
    print("First 300 chars:")
    print(first_page_text[:300].replace("\n", " | "))
    print("-" * 50)
