#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:21:38 2026

@author: linuxlaptop
"""

import pandas as pd
from config import (
    PDF_DIR, PER_ELECTION_DIR, MASTER_FULL_CSV,
    MASTER_COUNTY_CSV, AUDIT_LOG_CSV, TARGET_KEYWORDS
)
from metadata import parse_filename_metadata
from pdf_parser import parse_turnout_pdf
from legacy_sbnvrsag_parser import parse_sbnvrsag_file
from ocr_parser import parse_scanned_sbnvrsag_pdf
from validator import validate_election_df

# Two files on KY SBE that point to wrong/non-turnout scans (their County books are valid)
SKIP_MISLINKED = {
    "2004G_Statewide_Turnout_Age_Gender_Party.pdf",
    "2006G_Statewide_Turnout_Age_Gender_Party.pdf",
}

def is_target_pdf(pdf_path) -> bool:
    upper = pdf_path.stem.upper()
    return any(kw in upper for kw in TARGET_KEYWORDS)

def _load_known_empty_files() -> set:
    """Returns filenames previously logged as FAILED_EMPTY so they aren't re-read."""
    if not AUDIT_LOG_CSV.exists():
        return set()
    try:
        prev = pd.read_csv(AUDIT_LOG_CSV)
        return set(prev[prev["Status"] == "FAILED_EMPTY"]["Source_File"])
    except Exception:
        return set()

def main(force_reparse: bool = False):
    all_pdfs = sorted(PDF_DIR.glob("*.pdf"))
    target_pdfs = [p for p in all_pdfs if is_target_pdf(p)]
    known_empty = set() if force_reparse else _load_known_empty_files()

    print(f"Processing {len(target_pdfs)} Age/Gender/Party files (force_reparse={force_reparse})...\n")
    all_frames, audit_records = [], []

    for pdf_path in target_pdfs:
        meta = parse_filename_metadata(pdf_path)

        # Skip the 2 mislinked non-turnout files on KY SBE
        if pdf_path.name in SKIP_MISLINKED:
            audit_records.append({
                "Source_File": pdf_path.name, "Election_Code": meta["Election_Code"],
                "Year": meta["Year"], "Election_Type": meta["Election_Type"],
                "Total_Rows": 0, "Counties_Parsed": 0, "Unknown_Geo_Rows": 0,
                "Status": "SKIPPED_MISLINKED", "Notes": "Mislinked non-turnout scan on KY SBE",
            })
            print(f"-> [SKIPPED MISLINKED] {pdf_path.name}")
            continue

        scope_tag = f"_{meta['File_Scope']}" if meta["File_Scope"] != "Combined" else ""
        cache_csv = PER_ELECTION_DIR / f"{meta['Election_Code']}{scope_tag}_turnout.csv"

        # 1. Fast path: load from per-election CSV cache if up to date
        if not force_reparse and cache_csv.exists() and cache_csv.stat().st_mtime >= pdf_path.stat().st_mtime:
            df = pd.read_csv(cache_csv)
            audit = validate_election_df(df, meta)
            audit["Notes"] = f"Cached ({audit['Notes']})"
            audit_records.append(audit)
            all_frames.append(df)
            print(f"-> [CACHED] {pdf_path.name}: {len(df):,} rows")
            continue

        # 2. Fast path: skip previously logged empty PDFs
        if not force_reparse and pdf_path.name in known_empty:
            audit_records.append({
                "Source_File": pdf_path.name, "Election_Code": meta["Election_Code"],
                "Year": meta["Year"], "Election_Type": meta["Election_Type"],
                "Total_Rows": 0, "Counties_Parsed": 0, "Unknown_Geo_Rows": 0,
                "Status": "FAILED_EMPTY", "Notes": "Skipped (cached empty PDF)",
            })
            print(f"-> [SKIPPED EMPTY] {pdf_path.name}")
            continue

        # 3. Full parse for new or uncached PDFs (modern, SBNVRSAG text, or OCR fallback)
        print(f"-> Parsing {pdf_path.name} ({meta['Election_Code']})...")
        try:
            raw_head = pdf_path.read_bytes()[:2000]
            is_sbn = not raw_head.startswith(b"%PDF") or (meta["Year"] and 2006 <= meta["Year"] <= 2012)
            df = parse_sbnvrsag_file(pdf_path, meta) if is_sbn else parse_turnout_pdf(pdf_path, meta)

            # If embedded text extraction yielded 0 rows, run OCR fallback
            if df.empty and raw_head.startswith(b"%PDF"):
                print(f"   No embedded text found; running OCR on {pdf_path.name}...")
                df = parse_scanned_sbnvrsag_pdf(pdf_path, meta)

            audit = validate_election_df(df, meta)
            audit_records.append(audit)

            if not df.empty:
                df.to_csv(cache_csv, index=False)
                all_frames.append(df)
            print(f"   [{audit['Status']}] Rows: {audit['Total_Rows']:,} | Counties: {audit['Counties_Parsed']} | {audit['Notes']}")
        except Exception as exc:
            print(f"   [ERROR] {pdf_path.name}: {exc}")

    pd.DataFrame(audit_records).to_csv(AUDIT_LOG_CSV, index=False)

    if all_frames:
        master_df = pd.concat(all_frames, ignore_index=True).sort_values(
            ["Year", "Election_Type", "Geography_Type", "Geography_Name", "Page"]
        )
        master_df.to_csv(MASTER_FULL_CSV, index=False)

        county_totals = master_df[
            (master_df["Geography_Type"] == "County")
            & (master_df["Age_Group"] == "Total")
            & (master_df["Sex"] == "All")
        ].copy()
        county_totals["Rep_minus_Dem_Gap"] = county_totals["Rep_Pct"] - county_totals["Dem_Pct"]
        county_totals.to_csv(MASTER_COUNTY_CSV, index=False)
        print(f"\nSaved Master Full CSV ({len(master_df):,} rows) & County Totals ({len(county_totals):,} rows)")

if __name__ == "__main__":
    main(force_reparse=False)
