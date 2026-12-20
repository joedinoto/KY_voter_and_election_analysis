#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 11:11:40 2026

@author: linuxlaptop
"""
from pathlib import Path
import re

# Base directories
BASE_DIR = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
PDF_DIR = BASE_DIR / "turnout"
CSV_DIR = BASE_DIR / "output_csv"
PER_ELECTION_DIR = CSV_DIR / "by_election"

# Ensure output directories exist
CSV_DIR.mkdir(parents=True, exist_ok=True)
PER_ELECTION_DIR.mkdir(parents=True, exist_ok=True)

# Master output files
MASTER_FULL_CSV = CSV_DIR / "ky_historical_turnout_full.csv"
MASTER_COUNTY_CSV = CSV_DIR / "ky_historical_county_totals.csv"
AUDIT_LOG_CSV = CSV_DIR / "parsing_audit_log.csv"

# Only process Age/Gender/Party files (skips 'by County' and 'by Precinct' PDFs)
TARGET_KEYWORDS = ("AGE", "GENDER")

# Canonical 120 Kentucky Counties (uppercase)
KY_COUNTIES = {
    "ADAIR", "ALLEN", "ANDERSON", "BALLARD", "BARREN", "BATH", "BELL", "BOONE",
    "BOURBON", "BOYD", "BOYLE", "BRACKEN", "BREATHITT", "BRECKINRIDGE", "BULLITT",
    "BUTLER", "CALDWELL", "CALLOWAY", "CAMPBELL", "CARLISLE", "CARROLL", "CARTER",
    "CASEY", "CHRISTIAN", "CLARK", "CLAY", "CLINTON", "CRITTENDEN", "CUMBERLAND",
    "DAVIESS", "EDMONSON", "ELLIOTT", "ESTILL", "FAYETTE", "FLEMING", "FLOYD",
    "FRANKLIN", "FULTON", "GALLATIN", "GARRARD", "GRANT", "GRAVES", "GRAYSON",
    "GREEN", "GREENUP", "HANCOCK", "HARDIN", "HARLAN", "HARRISON", "HART",
    "HENDERSON", "HENRY", "HICKMAN", "HOPKINS", "JACKSON", "JEFFERSON",
    "JESSAMINE", "JOHNSON", "KENTON", "KNOTT", "KNOX", "LARUE", "LAUREL",
    "LAWRENCE", "LEE", "LESLIE", "LETCHER", "LEWIS", "LINCOLN", "LIVINGSTON",
    "LOGAN", "LYON", "MCCRACKEN", "MCCREARY", "MCLEAN", "MADISON", "MAGOFFIN",
    "MARION", "MARSHALL", "MARTIN", "MASON", "MEADE", "MENIFEE", "MERCER",
    "METCALFE", "MONROE", "MONTGOMERY", "MORGAN", "MUHLENBERG", "NELSON",
    "NICHOLAS", "OHIO", "OLDHAM", "OWEN", "OWSLEY", "PENDLETON", "PERRY",
    "PIKE", "POWELL", "PULASKI", "ROBERTSON", "ROCKCASTLE", "ROWAN", "RUSSELL",
    "SCOTT", "SHELBY", "SIMPSON", "SPENCER", "TAYLOR", "TODD", "TRIGG",
    "TRIMBLE", "UNION", "WARREN", "WASHINGTON", "WAYNE", "WEBSTER", "WHITLEY",
    "WOLFE", "WOODFORD"
}

COUNTY_ALIASES = {
    "LA RUE": "LARUE",
    "MC CRACKEN": "MCCRACKEN",
    "MC CREARY": "MCCREARY",
    "MC LEAN": "MCLEAN",
}

NUM_ROW_RE = re.compile(
    r"^(.*?)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*%\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*%\s*$"
)

