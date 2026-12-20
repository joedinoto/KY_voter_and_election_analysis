#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 13:04:43 2026

@author: linuxlaptop
"""

from pdf2image import convert_from_path
import pytesseract
from config import PDF_DIR

SAMPLES = [
    "2004G_Statewide_Turnout_Age_Gender_Party.pdf",
    "1998G_County_Turnout_Age_Gender_Party.pdf",
    "1998P_County_Turnout_Age_Gender_Party.pdf",
]

def probe_page_one(filename: str):
    path = PDF_DIR / filename
    print("=" * 75)
    print(f"OCR PROBE (Page 1): {filename}")
    if not path.exists():
        print("  -> File not found.")
        return

    # Render only page 1 at 300 DPI for crisp table digits
    images = convert_from_path(path, dpi=300, first_page=1, last_page=1)
    img = images[0]
    print(f"  -> Image size: {img.size} (width x height)")

    # Check if sideways (wider than tall) or check OSD orientation
    try:
        osd = pytesseract.image_to_osd(img)
        for line in osd.splitlines():
            if "Rotate:" in line:
                print(f"  -> OSD {line.strip()}")
    except Exception:
        pass

    # Run Tesseract with preserve_interword_spaces to keep columns separated
    text = pytesseract.image_to_string(img, config="--psm 6 -c preserve_interword_spaces=1")
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    for ln in lines[:25]:
        print("    ", ln)

if __name__ == "__main__":
    for fn in SAMPLES:
        probe_page_one(fn)
