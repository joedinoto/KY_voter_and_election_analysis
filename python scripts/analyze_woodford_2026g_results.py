#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov 29 18:02:57 2026

@author: linuxlaptop
"""

from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from pypdf import PdfReader

# 1. File paths
base_dir = Path("/home/linuxlaptop/Documents/Python Experiments/KY Election Data")
data_dir = base_dir / "data"
csv_dir = base_dir / "output_csv"
img_dir = base_dir / "output_png"

pdf_cache = data_dir / "woodford_2026g_cumulative.pdf"
precinct_csv = csv_dir / "woodford_precincts_2017_vs_2026.csv"

out_races_csv = csv_dir / "woodford_2026g_all_races_by_mode.csv"
out_img_path = img_dir / "woodford_2026g_ticket_splitting_and_modes.png"

reader = PdfReader(pdf_cache)
print(f"Parsing all {len(reader.pages)} pages of {pdf_cache.name}...")

# Regex for candidate lines with 5 pairs of (votes, pct):
# Absentee, Mail-In, Early Voting, Election Day, Total
CAND_RE = re.compile(
    r"^(.*?)\s+(REP|DEM|KY|IND|LIB|GRN|CON|REF|SWP|NON|W)\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s*$"
)

# Regex for nonpartisan candidate lines (no party code before the 5 vote/pct pairs)
NONPART_RE = re.compile(
    r"^(?!Cast Votes:|Undervotes:|Overvotes:)(.*?)\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s+"
    r"([\d,]+)\s+([\d.]+)%\s*$"
)

def to_int(s):
    return int(s.replace(",", ""))

def to_float(s):
    return float(s)

SKIP_PREFIXES = (
    "general election held on",
    "official ballot for",
    "11/3/2026",
    "page ",
    "unofficial results",
    "ballots cast",
    "polling places reporting",
    "cumulative results report",
    "run time",
    "run date",
    "choice party",
    "cast votes:",
    "undervotes:",
    "overvotes:",
)

records = []
current_race = "UNKNOWN"

for page_idx, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        low = ln.lower()

        if any(low.startswith(p) for p in SKIP_PREFIXES) or re.match(r"^[\d,]+$", ln) or re.match(r"^\d+\s+of\s+\d+", low) or re.match(r"^\d{1,2}:\d{2}\s+[ap]m$", low) or re.match(r"^\d{2}/\d{2}/\d{4}$", low):
            continue

        m = CAND_RE.match(ln)
        if m:
            cand, party = m.group(1).strip(), m.group(2).strip()
            vals = m.groups()[2:]
            records.append({
                "Page": page_idx,
                "Race": current_race,
                "Candidate": cand,
                "Party": party,
                "Absentee_Votes": to_int(vals[0]),
                "Absentee_Pct": to_float(vals[1]),
                "Mail_Votes": to_int(vals[2]),
                "Mail_Pct": to_float(vals[3]),
                "Early_Votes": to_int(vals[4]),
                "Early_Pct": to_float(vals[5]),
                "ElectionDay_Votes": to_int(vals[6]),
                "ElectionDay_Pct": to_float(vals[7]),
                "Total_Votes": to_int(vals[8]),
                "Total_Pct": to_float(vals[9]),
            })
            continue

        m_np = NONPART_RE.match(ln)
        if m_np:
            cand = m_np.group(1).strip()
            vals = m_np.groups()[1:]
            records.append({
                "Page": page_idx,
                "Race": current_race,
                "Candidate": cand,
                "Party": "NON",
                "Absentee_Votes": to_int(vals[0]),
                "Absentee_Pct": to_float(vals[1]),
                "Mail_Votes": to_int(vals[2]),
                "Mail_Pct": to_float(vals[3]),
                "Early_Votes": to_int(vals[4]),
                "Early_Pct": to_float(vals[5]),
                "ElectionDay_Votes": to_int(vals[6]),
                "ElectionDay_Pct": to_float(vals[7]),
                "Total_Votes": to_int(vals[8]),
                "Total_Pct": to_float(vals[9]),
            })
            continue

        # Otherwise this line is a race title header
        current_race = ln

races_df = pd.DataFrame(records)
races_df.to_csv(out_races_csv, index=False)
print(f"Extracted {len(races_df)} candidate rows across {races_df['Race'].nunique()} races -> {out_races_csv}")

# 2. Load October 2026 Woodford County Voter Registration benchmark
p_df = pd.read_csv(precinct_csv)
p26 = p_df[p_df["Snapshot"] == "2026-10"]
reg_tot = p26["Registered"].sum()
reg_dem_pct = (p26["Dem"].sum() / reg_tot) * 100
reg_rep_pct = (p26["Rep"].sum() / reg_tot) * 100
reg_oth_pct = (p26["OTH"].sum() / reg_tot) * 100

print(f"\nWoodford Oct 2026 Registration Baseline: DEM={reg_dem_pct:.1f}% | REP={reg_rep_pct:.1f}% | OTH={reg_oth_pct:.1f}%")

# Select major contested partisan races in Woodford County for comparison
KEY_RACES = [
    ("UNITED STATES SENATOR - (Vote for One)", "U.S. Senate\n(Barr vs. Booker)"),
    ("UNITED STATES REPRESENTATIVE in CONGRESS 6th Congressional District - (Vote for One)", "U.S. House KY-06\n(Alvarado vs. Dembo)"),
    ("STATE REPRESENTATIVE 56th Representative District - (Vote for One)", "State House HD-56\n(Fister vs. Graves)"),
    ("COUNTY JUDGE/EXECUTIVE - (Vote for One)", "County Judge/Exec\n(Duckworth vs. Kay)"),
    ("COUNTY ATTORNEY - (Vote for One)", "County Attorney\n(Iaccarino vs. Barnes)"),
    ("STRAIGHT PARTY", "Straight-Party\nTicket Voters"),
]

comp_rows = []
for raw_race, short_lbl in KEY_RACES:
    sub = races_df[races_df["Race"] == raw_race]
    if sub.empty:
        continue
    d_pct = sub[sub["Party"] == "DEM"]["Total_Pct"].sum()
    r_pct = sub[sub["Party"] == "REP"]["Total_Pct"].sum()
    o_pct = sub[~sub["Party"].isin(["DEM", "REP"])]["Total_Pct"].sum()
    comp_rows.append({
        "Label": short_lbl,
        "DEM_Pct": d_pct,
        "REP_Pct": r_pct,
        "OTH_Pct": o_pct,
        "Margin_R_minus_D": r_pct - d_pct,
    })

comp_df = pd.DataFrame(comp_rows)

# 3. Build 3-Panel Woodford County 2026 General Election Chart
plt.style.use("seaborn-v0_8-whitegrid")
fig = plt.figure(figsize=(16.5, 11.2), layout="constrained")
gs = fig.add_gridspec(nrows=2, ncols=2, height_ratios=[1.25, 1.0])

ax_top = fig.add_subplot(gs.new_subplotspec((0, 0), colspan=2))
ax_mode = fig.add_subplot(gs.new_subplotspec((1, 0)))
ax_tbl = fig.add_subplot(gs.new_subplotspec((1, 1)))

# --- Top Panel: Ticket-Splitting Across Contested Races vs. Registration Baseline ---
labels_all = ["Oct 2026 Voter\nRegistration"] + comp_df["Label"].tolist()
dem_vals = [reg_dem_pct] + comp_df["DEM_Pct"].tolist()
rep_vals = [reg_rep_pct] + comp_df["REP_Pct"].tolist()
oth_vals = [reg_oth_pct] + comp_df["OTH_Pct"].tolist()

x = np.arange(len(labels_all))
w = 0.26

b_dem = ax_top.bar(x - w, dem_vals, width=w, color="#08519c", edgecolor="#222222", linewidth=0.6, label="Democratic (DEM)")
b_rep = ax_top.bar(x, rep_vals, width=w, color="#a50f15", edgecolor="#222222", linewidth=0.6, label="Republican (REP)")
b_oth = ax_top.bar(x + w, oth_vals, width=w, color="#737373", edgecolor="#222222", linewidth=0.6, label="Other / Independent")

for bars in (b_dem, b_rep, b_oth):
    for bar in bars:
        h = bar.get_height()
        ax_top.annotate(
            f"{h:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
        )

ax_top.axvline(0.5, color="#333333", linestyle="--", linewidth=1.2)
ax_top.set_title("Woodford County Ticket-Splitting: Voter Registration vs. November 3, 2026 General Election Vote Share", fontsize=13.0, fontweight="bold", pad=10)
ax_top.set_xticks(x)
ax_top.set_xticklabels(labels_all, fontsize=9.8, fontweight="bold")
ax_top.set_ylabel("Share (%)", fontsize=11)
ax_top.set_ylim(0, 68)
ax_top.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax_top.legend(loc="upper right", frameon=True, fontsize=9.5)

# --- Bottom Left: Voting Mode Polarization (U.S. Senate: Barr vs. Booker) ---
sen = races_df[races_df["Race"] == "UNITED STATES SENATOR - (Vote for One)"]
sen_rep = sen[sen["Party"] == "REP"].iloc[0]
sen_dem = sen[sen["Party"] == "DEM"].iloc[0]

modes = ["In-Person\nAbsentee", "Mail-In\nAbsentee", "Walk-In\nEarly Voting", "Election Day\nVoting", "All Ballots\nTotal"]
rep_mode_pcts = [sen_rep["Absentee_Pct"], sen_rep["Mail_Pct"], sen_rep["Early_Pct"], sen_rep["ElectionDay_Pct"], sen_rep["Total_Pct"]]
dem_mode_pcts = [sen_dem["Absentee_Pct"], sen_dem["Mail_Pct"], sen_dem["Early_Pct"], sen_dem["ElectionDay_Pct"], sen_dem["Total_Pct"]]

xm = np.arange(len(modes))
wm = 0.34
bm_d = ax_mode.bar(xm - wm / 2, dem_mode_pcts, width=wm, color="#08519c", edgecolor="#222222", linewidth=0.6, label="Charles Booker (DEM)")
bm_r = ax_mode.bar(xm + wm / 2, rep_mode_pcts, width=wm, color="#a50f15", edgecolor="#222222", linewidth=0.6, label="Andy Barr (REP)")

for bars in (bm_d, bm_r):
    for bar in bars:
        h = bar.get_height()
        ax_mode.annotate(
            f"{h:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold",
        )

ax_mode.set_title("U.S. Senate Vote Share by Voting Method in Woodford County", fontsize=11.8, fontweight="bold", pad=8)
ax_mode.set_xticks(xm)
ax_mode.set_xticklabels(modes, fontsize=9.2, fontweight="bold")
ax_mode.set_ylabel("Vote Share (%)", fontsize=10.5)
ax_mode.set_ylim(0, 72)
ax_mode.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax_mode.legend(loc="upper right", fontsize=8.8, frameon=True)

# --- Bottom Right: Ballots Cast by Voting Method Summary Table ---
ax_tbl.axis("off")
ax_tbl.set_title("Woodford County Ballots Cast by Voting Mode (U.S. Senate)", fontsize=11.8, fontweight="bold", pad=8)

tot_abs = sen["Absentee_Votes"].sum()
tot_mail = sen["Mail_Votes"].sum()
tot_early = sen["Early_Votes"].sum()
tot_eday = sen["ElectionDay_Votes"].sum()
tot_all = sen["Total_Votes"].sum()

mode_rows = [
    ["In-Person Absentee", f"{int(tot_abs):,}", f"{tot_abs / tot_all * 100:.1f}%", f"{sen_dem['Absentee_Pct'] - sen_rep['Absentee_Pct']:+.1f} pts DEM"],
    ["Mail-In Absentee", f"{int(tot_mail):,}", f"{tot_mail / tot_all * 100:.1f}%", f"{sen_rep['Mail_Pct'] - sen_dem['Mail_Pct']:+.1f} pts REP"],
    ["Walk-In Early Voting", f"{int(tot_early):,}", f"{tot_early / tot_all * 100:.1f}%", f"{sen_dem['Early_Pct'] - sen_rep['Early_Pct']:+.1f} pts DEM"],
    ["Election Day Voting", f"{int(tot_eday):,}", f"{tot_eday / tot_all * 100:.1f}%", f"{sen_rep['ElectionDay_Pct'] - sen_dem['ElectionDay_Pct']:+.1f} pts REP"],
    ["Total Cast Votes", f"{int(tot_all):,}", "100.0%", f"{sen_rep['Total_Pct'] - sen_dem['Total_Pct']:+.1f} pts REP"],
]

tbl = ax_tbl.table(
    cellText=mode_rows,
    colLabels=["Voting Method", "Votes Cast", "Share of Vote", "U.S. Senate Margin"],
    loc="center",
    cellLoc="center",
)
tbl.auto_set_font_size(False)
tbl.set_fontsize(9.2)
tbl.scale(1.0, 1.55)

for (r, c), cell in tbl.get_celld().items():
    cell.set_edgecolor("#444444")
    cell.set_linewidth(0.6)
    if r == 0:
        cell.set_facecolor("#eaeaea")
        cell.get_text().set_fontweight("bold")
    elif r == len(mode_rows):
        cell.set_facecolor("#f5f5f5")
        cell.get_text().set_fontweight("bold")

fig.suptitle(
    "Woodford County, Kentucky: November 3, 2026 General Election Ticket-Splitting & Voting Mode Breakdown",
    fontsize=15.5,
    fontweight="bold",
)

plt.savefig(out_img_path, dpi=300, bbox_inches="tight")
print(f"\nSaved Woodford County 2026 General Election analysis to: {out_img_path}")
plt.show()
