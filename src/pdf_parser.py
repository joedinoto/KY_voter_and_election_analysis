#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:19:54 2026

@author: linuxlaptop
"""
from pathlib import Path
import re
import pandas as pd
from pypdf import PdfReader
from config import KY_COUNTIES, COUNTY_ALIASES, NUM_ROW_RE

def _to_int(s: str) -> int:
    return int(s.replace(",", ""))

def _to_float(s: str) -> float:
    return float(s)

def classify_header_line(ln: str) -> tuple:
    """Identifies geography block headers on a PDF page."""
    low = ln.lower().strip()
    if low == "statewide":
        return "Statewide", "Statewide"
    for label, geo_type in [
        ("congressional district", "Congressional"),
        ("senate district", "Senate"),
        ("house district", "House"),
        ("supreme court district", "Supreme Court"),
    ]:
        if re.match(rf"^{label}(?:\s+\d+)?$", low):
            name = ln.strip() if re.search(r"\d+$", low) else f"{ln.strip()} (Unassigned)"
            return geo_type, name

    norm = re.sub(r"^\d+\s+", "", ln.upper().strip())
    norm = re.sub(r"\s+COUNTY$", "", norm).strip()
    norm = COUNTY_ALIASES.get(norm, norm)

    if norm in KY_COUNTIES:
        return "County", norm

    return None, None


def _extract_from_reader(reader: PdfReader, meta: dict, layout_mode: bool = False) -> list:
    records = []
    for page_idx, page in enumerate(reader.pages, start=1):
        text = (
            page.extract_text(extraction_mode="layout")
            if layout_mode
            else page.extract_text()
        ) or ""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

        current_geo_type = "Unknown"
        current_geo_name = "UNKNOWN"
        current_age_group = "All Ages"

        for ln in lines:
            g_type, g_name = classify_header_line(ln)
            if g_type is not None:
                current_geo_type = g_type
                current_geo_name = g_name
                current_age_group = "All Ages"
                continue

            m = NUM_ROW_RE.match(ln)
            if not m:
                continue

            row_label = m.group(1).strip()
            vals = m.groups()[1:]

            if row_label.lower().startswith("age group"):
                current_age_group = row_label
                sex = "All"
            elif row_label in ("Females", "Males", "None"):
                sex = row_label
            else:
                current_age_group = "Total"
                sex = "All"

            records.append({
                "Year": meta["Year"],
                "Election_Type": meta["Election_Type"],
                "Election_Code": meta["Election_Code"],
                "Page": page_idx,
                "Geography_Type": current_geo_type,
                "Geography_Name": current_geo_name,
                "Age_Group": current_age_group,
                "Sex": sex,
                "Total_Reg": _to_int(vals[0]),
                "Total_Voted": _to_int(vals[1]),
                "Total_Pct": _to_float(vals[2]),
                "Dem_Reg": _to_int(vals[3]),
                "Dem_Voted": _to_int(vals[4]),
                "Dem_Pct": _to_float(vals[5]),
                "Rep_Reg": _to_int(vals[6]),
                "Rep_Voted": _to_int(vals[7]),
                "Rep_Pct": _to_float(vals[8]),
                "Other_Reg": _to_int(vals[9]),
                "Other_Voted": _to_int(vals[10]),
                "Other_Pct": _to_float(vals[11]),
                "Source_File": meta["Source_File"],
            })
    return records

def parse_turnout_pdf(pdf_path: Path, meta: dict) -> pd.DataFrame:
    """Parses a modern KY SBE Age/Gender/Party PDF, retrying in layout mode if needed."""
    reader = PdfReader(pdf_path)
    records = _extract_from_reader(reader, meta, layout_mode=False)
    if not records:
        records = _extract_from_reader(reader, meta, layout_mode=True)
    return pd.DataFrame(records)
