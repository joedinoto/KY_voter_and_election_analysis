#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 16:31:54 2026

@author: linuxlaptop
"""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
from config import MASTER_FULL_CSV

OUT_PNG_DIR = MASTER_FULL_CSV.parent.parent / "output_png"

PRES_YEARS = {2008, 2012, 2016, 2020, 2024}
GOV_YEARS = {2007, 2011, 2015, 2019, 2023}

def classify_cycle(year: int) -> str:
    if year in PRES_YEARS:
        return "Presidential"
    if year in GOV_YEARS:
        return "Gubernatorial"
    return "Midterm"

def load_verified_statewide() -> pd.DataFrame:
    df = pd.read_csv(MASTER_FULL_CSV)
    sw = df[(df["Geography_Type"] == "Statewide") & (df["Year"] >= 2006)].copy()
    sw["Age_Group"] = sw["Age_Group"].str.replace("OVER", "over", regex=False)
    sw = sw.drop_duplicates(subset=["Election_Code", "Age_Group", "Sex"], keep="first")
    sw["Cycle"] = sw["Year"].apply(classify_cycle)
    sw["Type_Order"] = sw["Election_Type"].map({"Primary": 0, "General": 1})
    return sw.sort_values(["Year", "Type_Order"]).reset_index(drop=True)

def plot_election_cycles(sw: pd.DataFrame):
    tot = sw[(sw["Age_Group"] == "Total") & (sw["Sex"] == "All")]
    gen = tot[tot["Election_Type"] == "General"]
    pri = tot[tot["Election_Type"] == "Primary"]

    fig, ax = plt.subplots(figsize=(13, 6.2), dpi=300)
    ax.plot(gen["Year"], gen["Total_Pct"], color="#b0bec5", linewidth=1.4, zorder=1)
    ax.plot(pri["Year"], pri["Total_Pct"], color="#ffe0b2", linewidth=1.4, linestyle="--", zorder=1)

    cycle_styles = {
        "Presidential": ("#1f77b4", "o", 95),
        "Midterm": ("#2ca02c", "s", 80),
        "Gubernatorial": ("#d62728", "^", 90),
    }

    for cycle, (col, marker, sz) in cycle_styles.items():
        g_sub = gen[gen["Cycle"] == cycle]
        p_sub = pri[pri["Cycle"] == cycle]
        ax.scatter(g_sub["Year"], g_sub["Total_Pct"], color=col, marker=marker, s=sz,
                   label=f"General — {cycle}", zorder=3, edgecolors="white", linewidth=0.7)
        ax.scatter(p_sub["Year"], p_sub["Total_Pct"], facecolors="none", edgecolors=col,
                   marker=marker, s=sz, linewidth=1.6, label=f"Primary — {cycle}", zorder=3)
        for _, r in g_sub.iterrows():
            ax.annotate(f"{r['Total_Pct']:.1f}%", (r["Year"], r["Total_Pct"]),
                        textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, fontweight="bold", color=col)

    ax.set_title("Kentucky Statewide Voter Turnout by Election Cycle (2006–2026)", fontsize=14, fontweight="bold", pad=14)
    ax.set_ylabel("Turnout (% of Registered Voters)", fontsize=11)
    ax.set_xticks(sorted(tot["Year"].unique()))
    ax.set_ylim(0, 72)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(ncol=3, frameon=True, facecolor="#f8f9fa", fontsize=9, loc="upper right")
    fig.text(0.01, 0.01, "Source: Kentucky State Board of Elections (2006–2026) | Filled = General Election, Hollow = Primary Election", fontsize=8.5, color="#555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    out = OUT_PNG_DIR / "ky_turnout_by_election_cycle_2006_2026.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved -> {out}")

def plot_generational_gaps(sw: pd.DataFrame):
    gen_age = sw[(sw["Election_Type"] == "General") & (sw["Sex"] == "All") & (sw["Age_Group"] != "Total")]
    piv = gen_age.pivot(index="Election_Code", columns="Age_Group", values="Total_Pct")
    order = gen_age[["Election_Code", "Year"]].drop_duplicates().sort_values("Year")["Election_Code"]
    piv = piv.loc[order]

    fig, ax = plt.subplots(figsize=(13, 6.2), dpi=300)
    palette = ["#d62728", "#ff7f0e", "#9467bd", "#1f77b4", "#2ca02c"]
    cols = sorted(piv.columns)

    for col_name, color in zip(cols, palette):
        lw = 2.8 if ("17-24" in col_name or "62" in col_name) else 1.8
        ax.plot(piv.index, piv[col_name], marker="o", linewidth=lw, label=col_name, color=color)

    ax.fill_between(piv.index, piv[cols[0]], piv[cols[-1]], color="#cfd8dc", alpha=0.35, label="62+ vs. 17–24 Turnout Gap")
    ax.set_title("Kentucky General Election Turnout by Age Cohort (2006–2026)", fontsize=14, fontweight="bold", pad=14)
    ax.set_ylabel("Turnout (% of Registered Cohort)", fontsize=11)
    ax.set_ylim(0, 88)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    plt.xticks(rotation=45, ha="right")
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(ncol=3, frameon=True, facecolor="#f8f9fa", fontsize=9, loc="upper left")
    fig.text(0.01, 0.01, "Source: Kentucky State Board of Elections (2006–2026 General Elections)", fontsize=8.5, color="#555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    out = OUT_PNG_DIR / "ky_generational_turnout_gap_2006_2026.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved -> {out}")

def plot_party_and_gender(sw: pd.DataFrame):
    gen = sw[sw["Election_Type"] == "General"]
    tot = gen[(gen["Age_Group"] == "Total") & (gen["Sex"] == "All")]
    fem = gen[(gen["Age_Group"] == "Total") & (gen["Sex"] == "Females")]
    mal = gen[(gen["Age_Group"] == "Total") & (gen["Sex"] == "Males")]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8.5), dpi=300, sharex=True)

    # Top panel: Turnout by Party
    ax1.plot(tot["Election_Code"], tot["Rep_Pct"], marker="o", linewidth=2.5, color="#d62728", label="Republican")
    ax1.plot(tot["Election_Code"], tot["Dem_Pct"], marker="s", linewidth=2.5, color="#1f77b4", label="Democrat")
    ax1.plot(tot["Election_Code"], tot["Other_Pct"], marker="^", linewidth=2.0, color="#7f7f7f", label="Other / Independent")
    ax1.set_title("Kentucky General Election Turnout by Party Affiliation & Sex (2006–2026)", fontsize=14, fontweight="bold", pad=12)
    ax1.set_ylabel("Turnout Rate (%)", fontsize=11)
    ax1.set_ylim(0, 78)
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.spines[["top", "right"]].set_visible(False)
    ax1.legend(frameon=True, facecolor="#f8f9fa", fontsize=10, loc="upper left")

    # Bottom panel: Turnout by Sex
    ax2.plot(fem["Election_Code"], fem["Total_Pct"], marker="o", linewidth=2.5, color="#e377c2", label="Females")
    ax2.plot(mal["Election_Code"], mal["Total_Pct"], marker="s", linewidth=2.5, color="#17becf", label="Males")
    ax2.set_ylabel("Turnout Rate (%)", fontsize=11)
    ax2.set_ylim(20, 70)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    plt.xticks(rotation=45, ha="right")
    ax2.grid(axis="y", linestyle=":", alpha=0.6)
    ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(frameon=True, facecolor="#f8f9fa", fontsize=10, loc="upper left")

    fig.text(0.01, 0.01, "Source: Kentucky State Board of Elections (2006–2026 General Elections)", fontsize=8.5, color="#555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    out = OUT_PNG_DIR / "ky_partisan_and_gender_turnout_2006_2026.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved -> {out}")

def main():
    OUT_PNG_DIR.mkdir(parents=True, exist_ok=True)
    sw = load_verified_statewide()
    plot_election_cycles(sw)
    plot_generational_gaps(sw)
    plot_party_and_gender(sw)

if __name__ == "__main__":
    main()
