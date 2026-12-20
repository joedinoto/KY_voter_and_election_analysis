#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 14:43:17 2026

@author: linuxlaptop
"""

import pandas as pd
from config import MASTER_FULL_CSV, CSV_DIR

QA_SUMMARY_CSV = CSV_DIR / "data_quality_summary.csv"

def run_quality_check():
    df = pd.read_csv(MASTER_FULL_CSV)
    totals = df[(df["Age_Group"] == "Total") & (df["Sex"] == "All")].copy()

    # Deduplicate in case both Combined and Statewide/County files exist for an election
    sw = (
        totals[totals["Geography_Type"] == "Statewide"]
        .drop_duplicates(subset=["Election_Code"], keep="first")
        .set_index("Election_Code")
    )
    cnty = (
        totals[totals["Geography_Type"] == "County"]
        .drop_duplicates(subset=["Election_Code", "Geography_Name"], keep="first")
    )

    cnty_agg = cnty.groupby("Election_Code").agg(
        Counties=("Geography_Name", "nunique"),
        Cnty_Reg_Sum=("Total_Reg", "sum"),
        Cnty_Voted_Sum=("Total_Voted", "sum"),
        Cnty_Turnout_Pct=("Total_Pct", "mean"),
    )

    all_codes = sorted(totals["Election_Code"].unique())
    rows = []

    for code in all_codes:
        year = int(code[:4])
        etype = "Primary" if code.endswith("P") else "General"
        era = "OCR (1998-2004)" if year <= 2004 else ("SBN Text (2006-2012)" if year <= 2012 else "Modern PDF (2014-2026)")

        has_sw = code in sw.index
        sw_reg = int(sw.loc[code, "Total_Reg"]) if has_sw else None
        sw_vot = int(sw.loc[code, "Total_Voted"]) if has_sw else None
        sw_pct = float(sw.loc[code, "Total_Pct"]) if has_sw else None

        has_cnty = code in cnty_agg.index
        n_cnty = int(cnty_agg.loc[code, "Counties"]) if has_cnty else 0
        c_reg = int(cnty_agg.loc[code, "Cnty_Reg_Sum"]) if has_cnty else None
        c_vot = int(cnty_agg.loc[code, "Cnty_Voted_Sum"]) if has_cnty else None

        # Compare County Sum against Official Statewide Report where both exist
        if has_sw and has_cnty and sw_vot > 0:
            vot_ratio = round((c_vot / sw_vot) * 100.0, 2)
            reg_ratio = round((c_reg / sw_reg) * 100.0, 2)
        else:
            vot_ratio, reg_ratio = None, None

        rows.append({
            "Election_Code": code,
            "Year": year,
            "Type": etype,
            "Era": era,
            "Counties": n_cnty,
            "SW_Reg": sw_reg,
            "Cnty_Reg_Sum": c_reg,
            "Reg_Match_Pct": reg_ratio,
            "SW_Voted": sw_vot,
            "Cnty_Voted_Sum": c_vot,
            "Voted_Match_Pct": vot_ratio,
            "SW_Turnout_Pct": sw_pct,
        })

    qa_df = pd.DataFrame(rows)
    qa_df.to_csv(QA_SUMMARY_CSV, index=False)

    pd.set_option("display.max_rows", 60)
    pd.set_option("display.max_columns", 15)
    pd.set_option("display.width", 140)
    print("=== KENTUCKY TURNOUT DATA QUALITY REPORT (1998 - 2026) ===\n")
    print(qa_df.to_string(index=False))
    print(f"\nSaved full QA table -> {QA_SUMMARY_CSV}")

if __name__ == "__main__":
    run_quality_check()
