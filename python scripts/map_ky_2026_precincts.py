import os
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet"
)
COUNTY_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_DIR = os.path.join(BASE_DIR, "output_png")
os.makedirs(OUT_DIR, exist_ok=True)

vtd = gpd.read_parquet(VTD_PARQUET)
counties = gpd.read_parquet(COUNTY_PARQUET)

# Colorblind-friendly tri-color colormaps with saturated gold/amber center (no white!)
cmap_gen_tricolor = mcolors.LinearSegmentedColormap.from_list(
    "blue_gold_red",
    ["#1e3a8a", "#2563eb", "#facc15", "#dc2626", "#7f1d1d"],
    N=256,
)
cmap_prim_rep = mcolors.LinearSegmentedColormap.from_list(
    "purple_gold_orange",
    ["#4c1d95", "#7c3aed", "#fde047", "#ea580c", "#7c2d12"],
    N=256,
)
cmap_prim_dem = mcolors.LinearSegmentedColormap.from_list(
    "brown_gold_teal",
    ["#78350f", "#d97706", "#fef08a", "#0d9488", "#115e59"],
    N=256,
)

# --- 1. 2026 GENERAL U.S. SENATE PRECINCT MAP (WITH JEFFERSON & FAYETTE INSETS) ---
fig = plt.figure(figsize=(16, 10), dpi=300)
gs = fig.add_gridspec(2, 2, height_ratios=[2.1, 1.0], hspace=0.14, wspace=0.08)

ax_main = fig.add_subplot(gs[0, :])
ax_jeff = fig.add_subplot(gs[1, 0])
ax_fay = fig.add_subplot(gs[1, 1])

norm_gen = mcolors.TwoSlopeNorm(vmin=-65, vcenter=0, vmax=65)

vtd.plot(ax=ax_main, color="#cbd5e1", edgecolor="none")
vtd.dropna(subset=["sen26_g_margin_filled"]).plot(
    ax=ax_main,
    column="sen26_g_margin_filled",
    cmap=cmap_gen_tricolor,
    norm=norm_gen,
    edgecolor="none",
    legend=True,
    legend_kwds={
        "label": "2026 U.S. Senate Margin: Andy Barr (R) − Charles Booker (D) [%]  |  Gold = Toss-Up (~0%)",
        "orientation": "horizontal",
        "shrink": 0.52,
        "pad": 0.02,
    },
)
counties.boundary.plot(ax=ax_main, color="#1e293b", linewidth=0.45, alpha=0.8)
ax_main.set_title(
    "Kentucky 2026 General Election — U.S. Senate Precinct Results (2,860 Matched VTDs)",
    fontsize=15,
    fontweight="bold",
    pad=10,
)
ax_main.axis("off")

# Metro Inset 1: Jefferson County (Louisville)
jeff_vtd = vtd[vtd["County_Upper"] == "JEFFERSON"]
jeff_vtd.dropna(subset=["sen26_g_margin_filled"]).plot(
    ax=ax_jeff,
    column="sen26_g_margin_filled",
    cmap=cmap_gen_tricolor,
    norm=norm_gen,
    edgecolor="#334155",
    linewidth=0.22,
)
ax_jeff.set_title("Jefferson County (Louisville) Precincts", fontsize=11.5, fontweight="bold")
ax_jeff.axis("off")

# Metro Inset 2: Fayette County (Lexington)
fay_vtd = vtd[vtd["County_Upper"] == "FAYETTE"]
fay_vtd.dropna(subset=["sen26_g_margin_filled"]).plot(
    ax=ax_fay,
    column="sen26_g_margin_filled",
    cmap=cmap_gen_tricolor,
    norm=norm_gen,
    edgecolor="#334155",
    linewidth=0.25,
)
ax_fay.set_title("Fayette County (Lexington) Precincts", fontsize=11.5, fontweight="bold")
ax_fay.axis("off")

out_gen = os.path.join(OUT_DIR, "ky_2026g_senate_precincts.png")
plt.savefig(out_gen, bbox_inches="tight", dpi=300)
plt.close(fig)
print(f"Saved tri-color 2026 General U.S. Senate precinct map -> {out_gen}")

# --- 2. 2026 PRIMARY U.S. SENATE PRECINCT PANEL (REP & DEM) ---
fig, axes = plt.subplots(2, 1, figsize=(15, 13), dpi=300)
norm_prim = mcolors.TwoSlopeNorm(vmin=-55, vcenter=0, vmax=55)

panels = [
    (
        axes[0],
        "sen26_p_barr_margin_filled",
        cmap_prim_rep,
        "2026 Republican Primary U.S. Senate — Andy Barr vs. Daniel Cameron (Barr − Cameron % | Gold = Close)",
    ),
    (
        axes[1],
        "sen26_p_booker_margin_filled",
        cmap_prim_dem,
        "2026 Democratic Primary U.S. Senate — Charles Booker vs. Amy McGrath (Booker − McGrath % | Gold = Close)",
    ),
]

for ax, col, cmap, title in panels:
  vtd.plot(ax=ax, color="#cbd5e1", edgecolor="none")
  vtd.dropna(subset=[col]).plot(
      ax=ax,
      column=col,
      cmap=cmap,
      norm=norm_prim,
      edgecolor="none",
      legend=True,
      legend_kwds={
          "label": "Candidate Margin (%)",
          "orientation": "horizontal",
          "shrink": 0.45,
          "pad": 0.02,
      },
  )
  counties.boundary.plot(ax=ax, color="#1e293b", linewidth=0.45, alpha=0.8)
  ax.set_title(title, fontsize=13, fontweight="bold", pad=8)
  ax.axis("off")

plt.tight_layout()
out_prim = os.path.join(OUT_DIR, "ky_2026p_senate_primary_precincts.png")
plt.savefig(out_prim, bbox_inches="tight", dpi=300)
plt.close(fig)
print(f"Saved tri-color 2026 Primary U.S. Senate precinct map -> {out_prim}")
