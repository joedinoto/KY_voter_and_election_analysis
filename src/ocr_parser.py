#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 13:09:11 2026

@author: linuxlaptop
"""
import os
os.environ["OMP_THREAD_LIMIT"] = "2"

from pathlib import Path
import re
import pandas as pd
from pdf2image import convert_from_path, pdfinfo_from_path
import pytesseract

from config import KY_COUNTIES, COUNTY_ALIASES
from ocr_cleaner import preprocess_scan, parse_sbn_ocr_line

SORTED_COUNTIES = sorted(KY_COUNTIES)
COUNTY_TO_IDX = {name: i for i, name in enumerate(SORTED_COUNTIES)}

def _match_county_header(ln: str):
    up = ln.upper()
    if "STATE TOTAL" in up or "STATEWIDE" in up:
        return "Statewide", "Statewide"
    m = re.search(r"C[O0]UNTY\s+(\d{1,3})\s+([A-Z\s]+)", up)
    if m:
        code = int(m.group(1))
        raw_name = re.sub(r"\s+COUNTY$", "", m.group(2).strip())
        raw_name = COUNTY_ALIASES.get(raw_name, raw_name)
        if raw_name in KY_COUNTIES:
            return "County", raw_name
        if 1 <= code <= 120:
            return "County", SORTED_COUNTIES[code - 1]
    return None, None

def _infer_missing_counties(page_geos: dict) -> dict:
    """Fills Unknown pages in 120-county books using neighboring recognized county indices."""
    known = [(p, COUNTY_TO_IDX[g[1]]) for p, g in sorted(page_geos.items()) if g[0] == "County"]
    if len(known) < 2:
        return page_geos
    step = 1 if known[-1][1] > known[0][1] else -1
    anchor_p, anchor_idx = known[0]
    for p, (g_type, g_name) in list(page_geos.items()):
        if g_type == "Unknown":
            inferred_idx = anchor_idx + (p - anchor_p) * step
            if 0 <= inferred_idx < 120:
                page_geos[p] = ("County", SORTED_COUNTIES[inferred_idx])
    return page_geos

def _pct(voted: int, reg: int) -> float:
    return round((voted / reg) * 100.0, 1) if reg > 0 else 0.0

def parse_scanned_sbnvrsag_pdf(pdf_path: Path, meta: dict, dpi: int = 200) -> pd.DataFrame:
    """OCRs a scanned 1998-2004 SBNVRSAG PDF in 20-page batches."""
    total_pages = pdfinfo_from_path(pdf_path)["Pages"]
    is_county_book = total_pages >= 115
    reg_limit = 600_000 if is_county_book else 3_500_000
    page_texts, page_geos = {}, {}

    for start in range(1, total_pages + 1, 20):
        end = min(start + 19, total_pages)
        print(f"     OCR pages {start}-{end} of {total_pages}...")
        imgs = convert_from_path(pdf_path, dpi=dpi, first_page=start, last_page=end)

        for offset, raw_img in enumerate(imgs):
            p = start + offset
            txt = pytesseract.image_to_string(
                preprocess_scan(raw_img), config="--psm 6 -c preserve_interword_spaces=1"
            )
            page_texts[p] = txt
            geo = ("Statewide", "Statewide") if not is_county_book else ("Unknown", "UNKNOWN")
            pm = re.search(r"PAGE[:;]\s*(\d{1,3})\b", txt.upper())
            if is_county_book and pm and 1 <= int(pm.group(1)) <= 120:
                geo = ("County", SORTED_COUNTIES[int(pm.group(1)) - 1])
            for ln in txt.splitlines():
                g_t, g_n = _match_county_header(ln.strip())
                if g_t:
                    geo = (g_t, g_n)
                    break
            page_geos[p] = geo

    if is_county_book:
        page_geos = _infer_missing_counties(page_geos)

    records = []
    for p, txt in sorted(page_texts.items()):
        geo_type, geo_name = page_geos[p]
        age_group = "All Ages"
        for raw_ln in txt.splitlines():
            ln = raw_ln.strip()
            age_m = re.search(r"AGE\s+C[O0]D[E3]\s+(\d)\s*\(([^)]+)\)", ln.upper())
            if age_m:
                age_group = f"Age Group {age_m.group(1)} ({age_m.group(2).lower()})"
                continue
            label, vals = parse_sbn_ocr_line(ln, max_reg=reg_limit)
            if not label:
                continue
            sex = "All" if label.startswith("TOTAL") else label.title()
            records.append({
                "Year": meta["Year"], "Election_Type": meta["Election_Type"],
                "Election_Code": meta["Election_Code"], "Page": p,
                "Geography_Type": geo_type, "Geography_Name": geo_name,
                "Age_Group": age_group, "Sex": sex,
                "Total_Reg": vals[0], "Total_Voted": vals[1], "Total_Pct": _pct(vals[1], vals[0]),
                "Dem_Reg": vals[2], "Dem_Voted": vals[3], "Dem_Pct": _pct(vals[3], vals[2]),
                "Rep_Reg": vals[4], "Rep_Voted": vals[5], "Rep_Pct": _pct(vals[5], vals[4]),
                "Other_Reg": vals[6], "Other_Voted": vals[7], "Other_Pct": _pct(vals[7], vals[6]),
                "Source_File": meta["Source_File"],
            })

    df = pd.DataFrame(records)
    if df.empty:
        return df

    age_tots = df[df["Sex"] == "All"].copy()
    sum_cols = ["Total_Reg", "Total_Voted", "Dem_Reg", "Dem_Voted",
                "Rep_Reg", "Rep_Voted", "Other_Reg", "Other_Voted"]
    grp_cols = ["Year", "Election_Type", "Election_Code", "Geography_Type", "Geography_Name", "Source_File"]
    totals = age_tots.groupby(grp_cols, as_index=False).agg({"Page": "min", **{c: "sum" for c in sum_cols}})
    totals["Age_Group"] = "Total"
    totals["Sex"] = "All"
    for pfx in ("Total", "Dem", "Rep", "Other"):
        totals[f"{pfx}_Pct"] = totals.apply(lambda r: _pct(r[f"{pfx}_Voted"], r[f"{pfx}_Reg"]), axis=1)

    return pd.concat([df, totals[df.columns]], ignore_index=True)
