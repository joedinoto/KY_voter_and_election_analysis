#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 12:44:16 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import pandas as pd
from pypdf import PdfReader
from config import KY_COUNTIES, COUNTY_ALIASES

SBN_ROW_RE = re.compile(
    r"^\s*(FEMALES|MALES|NONE|TOTAL CODE \d+)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*$"
)
AGE_CODE_RE = re.compile(r"^AGE CODE\s+(\d+)\s*(\(.*?\))", re.IGNORECASE)
COUNTY_HDR_RE = re.compile(r"^COUNTY\s+\d+\s+(.+)$", re.IGNORECASE)

def _extract_sbn_lines(file_path: Path) -> list:
    raw = file_path.read_bytes()
    if not raw.startswith(b"%PDF"):
        text = raw.decode("latin-1", errors="replace")
        return [ln.strip() for ln in text.splitlines() if ln.strip()]

    reader = PdfReader(file_path)
    lines = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        lines.extend(ln.strip() for ln in txt.splitlines() if ln.strip())
    return lines

def _parse_geo_header(ln: str):
    up = ln.upper().strip()
    if "*** STATE TOTALS ***" in up or up == "STATEWIDE":
        return "Statewide", "Statewide"
    for prefix, gtype, label in [
        ("CONGRESSIONAL", "Congressional", "Congressional District"),
        ("SENATORIAL", "Senate", "Senate District"),
        ("SENATE", "Senate", "Senate District"),
        ("LEGISLATIVE", "House", "House District"),
        ("HOUSE", "House", "House District"),
        ("SUPREME COURT", "Supreme Court", "Supreme Court District"),
    ]:
        m_dist = re.search(rf"^(?:COUNTY\s+\d+\s+)?{prefix}\s+(?:DISTRICT\s+)?(\d+)", up)
        if m_dist:
            return gtype, f"{label} {int(m_dist.group(1))}"
    m = COUNTY_HDR_RE.match(up)
    if m:
        name = re.sub(r"\s+COUNTY$", "", m.group(1).strip())
        name = COUNTY_ALIASES.get(name, name)
        if name in KY_COUNTIES:
            return "County", name
    return None, None



def parse_sbnvrsag_file(file_path: Path, meta: dict) -> pd.DataFrame:
    """Parses 2006-2012 PROGRAM: SBNVRSAG reports with full Statewide, District, and County separation."""
    lines = _extract_sbn_lines(file_path)
    records = []
    geo_type, geo_name, age_group = "Unknown", "UNKNOWN", "All Ages"
    page_num = 1

    for ln in lines:
        if "PAGE:" in ln.upper():
            pm = re.search(r"PAGE:\s*(\d+)", ln, re.IGNORECASE)
            if pm:
                page_num = int(pm.group(1))
            continue

        g_type, g_name = _parse_geo_header(ln)
        if g_type:
            geo_type, geo_name, age_group = g_type, g_name, "All Ages"
            continue

        am = AGE_CODE_RE.match(ln)
        if am:
            age_group = f"Age Group {am.group(1)} {am.group(2)}"
            continue

        rm = SBN_ROW_RE.match(ln)
        if not rm:
            continue

        label = rm.group(1).upper()
        vals = rm.groups()[1:]
        sex = "All" if label.startswith("TOTAL CODE") else label.title()

        records.append({
            "Year": meta["Year"], "Election_Type": meta["Election_Type"],
            "Election_Code": meta["Election_Code"], "Page": page_num,
            "Geography_Type": geo_type, "Geography_Name": geo_name,
            "Age_Group": age_group, "Sex": sex,
            "Total_Reg": int(vals[0].replace(",", "")),
            "Total_Voted": int(vals[1].replace(",", "")),
            "Total_Pct": float(vals[2]),
            "Dem_Reg": int(vals[3].replace(",", "")),
            "Dem_Voted": int(vals[4].replace(",", "")),
            "Dem_Pct": float(vals[5]),
            "Rep_Reg": int(vals[6].replace(",", "")),
            "Rep_Voted": int(vals[7].replace(",", "")),
            "Rep_Pct": float(vals[8]),
            "Other_Reg": int(vals[9].replace(",", "")),
            "Other_Voted": int(vals[10].replace(",", "")),
            "Other_Pct": float(vals[11]),
            "Source_File": meta["Source_File"],
        })

    df = pd.DataFrame(records)
    if df.empty:
        return df

    age_tots = df[df["Sex"] == "All"].copy()
    sum_cols = ["Total_Reg", "Total_Voted", "Dem_Reg", "Dem_Voted",
                "Rep_Reg", "Rep_Voted", "Other_Reg", "Other_Voted"]
    ent_tot = (
        age_tots.groupby(["Year", "Election_Type", "Election_Code", "Geography_Type", "Geography_Name", "Source_File"], as_index=False)
        .agg({"Page": "min", **{c: "sum" for c in sum_cols}})
    )
    ent_tot["Age_Group"] = "Total"
    ent_tot["Sex"] = "All"
    for pfx in ("Total", "Dem", "Rep", "Other"):
        reg = ent_tot[f"{pfx}_Reg"]
        ent_tot[f"{pfx}_Pct"] = (ent_tot[f"{pfx}_Voted"] / reg.where(reg > 0, pd.NA) * 100).round(1).fillna(0.0)

    return pd.concat([df, ent_tot[df.columns]], ignore_index=True)
