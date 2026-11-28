import os
import re

DATA_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/data"

# Set to True to preview changes without renaming; set to False to actually rename
DRY_RUN = False

MONTH_MAP = {
    "jan": "01", "january": "01",
    "feb": "02", "february": "02",
    "mar": "03", "march": "03",
    "apr": "04", "april": "04",
    "may": "05",
    "jun": "06", "june": "06",
    "jul": "07", "july": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10",
    "nov": "11", "november": "11",
    "dec": "12", "december": "12"
}

def extract_year_month(filename):
    # Skip files that already start with YYYY-MM_
    if re.match(r"^\d{4}-\d{2}_", filename):
        return None, None

    # Get just the base filename without extension
    name_lower = os.path.splitext(filename)[0].lower()

    # Pattern A: 8-digit timestamp YYYYMMDD (e.g., "voterstats-20170215-094206")
    # Uses YYYY-MM-DD so multiple snapshots in the same month (like Oct 2018 or Apr 2019) sort in exact order
    m_ts = re.search(r"(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])", name_lower)
    if m_ts:
        return m_ts.group(1), f"{m_ts.group(2)}-{m_ts.group(3)}"

    # Pattern B: Election snapshots like "May Primary 2024" or "Nov General 2023"
    m_elec = re.search(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\s+(?:primary|general)\s+(20\d{2})\b",
        name_lower
    )
    if m_elec:
        month = MONTH_MAP[m_elec.group(1)]
        year = m_elec.group(2)
        return year, month

    # Pattern C: Month name + 2- or 4-digit year (e.g., "jan17", "August 2024")
    m1 = re.search(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)[_\-\s]*(\d{2,4})\b",
        name_lower
    )
    if m1:
        month = MONTH_MAP[m1.group(1)]
        year = m1.group(2)
        year = f"20{year}" if len(year) == 2 else year
        return year, month

    # Pattern D: 4-digit year + month name (e.g., "2024_August")
    m2 = re.search(
        r"\b(20\d{2})[_\-\s]*(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\b",
        name_lower
    )
    if m2:
        year = m2.group(1)
        month = MONTH_MAP[m2.group(2)]
        return year, month

    # Pattern E: Numeric YYYY-MM or YYYY_MM or YYYYMM
    m3 = re.search(r"\b(20\d{2})[_\-\s]?(0[1-9]|1[0-2])\b", name_lower)
    if m3:
        return m3.group(1), m3.group(2)

    # Pattern F: Numeric MM-YYYY or MM_YYYY or MM-YY
    m4 = re.search(r"\b(0[1-9]|1[0-2])[_\-\s](20\d{2}|\d{2})\b", name_lower)
    if m4:
        month = m4.group(1)
        year = m4.group(2)
        year = f"20{year}" if len(year) == 2 else year
        return year, month

    return None, None

files = sorted(os.listdir(DATA_DIR))
renamed_count = 0
unmatched = []

for filename in files:
    if not filename.lower().endswith((".xls", ".xlsx")):
        continue

    year, month = extract_year_month(filename)

    if year and month:
        new_filename = f"{year}-{month}_{filename}"
        old_path = os.path.join(DATA_DIR, filename)
        new_path = os.path.join(DATA_DIR, new_filename)

        print(f"{'[PREVIEW]' if DRY_RUN else '[RENAMED]'} {filename}  -->  {new_filename}")
        if not DRY_RUN:
            os.rename(old_path, new_path)
        renamed_count += 1
    else:
        unmatched.append(filename)

print(f"\nProcessed {renamed_count} files.")
if unmatched:
    print("\nFiles skipped (already formatted or unrecognized date pattern):")
    for f in unmatched:
        print(f"  - {f}")
