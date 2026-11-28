#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 10:53:22 2026

@author: linuxlaptop
"""

import os
import pandas as pd

DATA_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/data"
files = sorted([f for f in os.listdir(DATA_DIR) if f.lower().endswith((".xls", ".xlsx"))])

# Check the first file (2017), a middle file, and the newest file (2026)
samples = [files[0], files[len(files)//2], files[-1]]

for f in samples:
    path = os.path.join(DATA_DIR, f)
    print(f"=== {f} ===")
    try:
        # Try standard Excel reader first (requires xlrd)
        xl = pd.ExcelFile(path)
        print("Format: Binary Excel | Sheets:", xl.sheet_names)
        df = xl.parse(xl.sheet_names[0], nrows=8)
        print(df)
    except Exception as e:
        print(f"ExcelFile failed ({e}), trying read_html...")
        try:
            tables = pd.read_html(path)
            print(f"Format: HTML table | Tables found: {len(tables)}")
            print(tables[0].head(8))
        except Exception as e2:
            print(f"Both readers failed: {e2}")
    print("\n")
