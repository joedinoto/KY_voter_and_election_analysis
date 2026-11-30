#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 17:57:25 2026

@author: linuxlaptop
"""
from pathlib import Path
from pypdf import PdfReader

base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
pdf_cache = base_dir / "data" / "woodford_2026g_cumulative.pdf"

if not pdf_cache.exists():
    raise FileNotFoundError(
        f"Please save the Woodford County PDF to:\n{pdf_cache}\n"
        "from https://ky.gov"
    )

reader = PdfReader(pdf_cache)
print(f"Total pages in Woodford County 2026 General PDF: {len(reader.pages)}\n")

for p_idx in range(min(3, len(reader.pages))):
    print(f"=== PAGE {p_idx + 1} PREVIEW ===")
    txt = reader.pages[p_idx].extract_text() or ""
    for ln in txt.splitlines()[:40]:
        print(ln)
    print()
