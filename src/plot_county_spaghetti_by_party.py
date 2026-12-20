#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 16:43:11 2026

@author: linuxlaptop
"""
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
from config import MASTER_FULL_CSV

OUT_DIR = MASTER_FULL_CSV.parent.parent / "output_png"

PARTY_PANELS = [
    ("Rep_Pct", "Republican Turnout", "#d62728", "o"),
    ("Dem_Pct", "Democratic Turnout", "#1f77b4", "s"),
    ("Other_Pct", "Other / Independent Turnout", "#7f7f7f", "^"),
]

def load_data() -> pd.DataFrame:
    df = pd.read_csv(MASTER_FULL_CSV)
    sub = df[
        (df["Year"] >= 2006)
        & (df["Age_Group"] == "Total")
        & (df["Sex"] == "All")
        & (df["Geography_Type"].isin(["County", "Statewide"]))
    ].copy()
    sub = sub.drop_duplicates(subset=["Election_Code", "Geography_Type", "Geography_Name"], keep="first")
    return sub.sort_values(["Year", "Geography_Name"]).reset_index(drop=True)

def build_three_panel_chart(sub: pd.DataFrame, etype: str, y_max: int, out_filename: str):
    et = sub[sub["Election_Type"] == etype]
    sw = et[et["Geography_Type"] == "Statewide"]
    counties = et[et["Geography_Type"] == "County"]
    x_order = sw["Election_Code"].tolist()

    fig, axes = plt.subplots(3, 1, figsize=(13, 10.5), dpi=300, sharex=True)
    halo = [pe.Stroke(linewidth=4.8, foreground="white"), pe.Normal()]

    for ax, (col, label, color, marker) in zip(axes, PARTY_PANELS):
        # 1. Plot all 120 counties with low alpha
        piv = counties.pivot(index="Election_Code", columns="Geography_Name", values=col).reindex(x_order)
        ax.plot(piv.index, piv.values, color=color, alpha=0.11, linewidth=0.85, zorder=1)

        # 2. Plot thick Statewide official line on top
        ax.plot(
            sw["Election_Code"], sw[col],
            color=color, linewidth=3.2, marker=marker, markersize=6.5,
            label=f"Statewide {label}", zorder=4, path_effects=halo,
        )

        # Annotate Statewide values cleanly above markers
        for x_val, y_val in zip(sw["Election_Code"], sw[col]):
            ax.annotate(
                f"{y_val:.1f}%", (x_val, y_val),
                textcoords="offset points", xytext=(0, 8),
                ha="center", fontsize=8, fontweight="bold", color=color,
            )

        ax.set_title(label, fontsize=11.5, fontweight="bold", loc="left", color=color, pad=6)
        ax.set_ylabel("Turnout (%)", fontsize=10)
        ax.set_ylim(0, y_max)
        ax.yaxis.set_major_formatter(mtick.PercentFormatter())
        ax.grid(axis="y", linestyle=":", alpha=0.55)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=True, facecolor="#f8f9fa", fontsize=9.5, loc="upper left")

    plt.setp(axes[-1].get_xticklabels(), rotation=45, ha="right")
    fig.suptitle(
        f"Kentucky {etype} Election Turnout by Party Across All 120 Counties (2006–2026)",
        fontsize=14.5, fontweight="bold", y=0.985,
    )
    fig.text(
        0.01, 0.008,
        "Source: Kentucky State Board of Elections | Faint lines = individual counties (N = 120, alpha = 0.11); Thick line = Statewide average",
        fontsize=8.5, color="#555",
    )
    fig.tight_layout(rect=[0, 0.022, 1, 0.962])
    out_path = OUT_DIR / out_filename
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Saved -> {out_path}")

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sub = load_data()
    build_three_panel_chart(sub, "General", y_max=85, out_filename="ky_county_spaghetti_general_by_party_2006_2026.png")
    build_three_panel_chart(sub, "Primary", y_max=65, out_filename="ky_county_spaghetti_primary_by_party_2006_2026.png")

if __name__ == "__main__":
    main()
