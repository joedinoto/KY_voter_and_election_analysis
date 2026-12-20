#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 12:33:13 2026

@author: linuxlaptop
"""

from pypdf import PdfReader
from config import PDF_DIR

SAMPLES = [
    "2018P_Turnout_Age_Gender_Party.pdf",
    "2016G_Turnout_Age_Gender_Party.pdf",
    "2014G_Turnout_Age_Gender_Party.pdf",
    "2012G_County_Turnout_Age_Gender_Party.pdf",
    "2008G_County_Turnout_Age_Gender_Party.pdf",
    "2004G_County_Turnout_Age_Gender_Party.pdf",
    "1998G_County_Turnout_Age_Gender_Party.pdf",
]

def inspect_file(filename: str):
    path = PDF_DIR / filename
    print("=" * 75)
    print(f"FILE: {filename}")
    if not path.exists():
        print("  -> File not found.")
        return

    raw_bytes = path.read_bytes()
    if not raw_bytes.startswith(b"%PDF"):
        print("  -> FORMAT: Plain Text / Non-PDF (starts with:", repr(raw_bytes[:20]), ")")
        text = raw_bytes.decode("latin-1", errors="replace")
        lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
        for ln in lines[:25]:
            print("    ", ln)
        return

    print("  -> FORMAT: Valid %PDF header")
    reader = PdfReader(path)
    print(f"  -> Pages: {len(reader.pages)}")
    text = reader.pages[0].extract_text() or ""
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    print(f"  -> Page 1 non-empty lines: {len(lines)}")
    for ln in lines[:25]:
        print("    ", ln)

if __name__ == "__main__":
    for fname in SAMPLES:
        inspect_file(fname)
