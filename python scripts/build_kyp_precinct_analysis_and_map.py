import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

CSV_PATH = os.path.join(BASE_DIR, "output_csv", "ky_2026_precinct_results.csv")
VTD_PARQUET = os.path.join(BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet")
COUNTY_PARQUET = os.path.join(BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet")

OUT_CSV = os.path.join(BASE_DIR, "output_csv", "ky_2026g_kyp_precinct_analysis.csv")
OUT_DIST_PNG = os.path.join(BASE_DIR, "output_png", "ky_2026g_kyp_precinct_distribution.png")
OUT_MAP_PNG = os.path.join(BASE_DIR, "output_png", "ky_2026g_kyp_precinct_map_3089.png")

df = pd.read_csv(CSV_PATH, low_memory=False)
g = df[df["election"].astype("string").str.contains("2026_G", na=False)].copy()

g["party_norm"] = g["party"].fillna("").astype(str).str.upper().str.strip()
g.loc[g["party_norm"] == "KY", "party_norm"] = "KYP"
is_campbell_sen = (
    g["office"].astype(str).str.upper().str.contains("UNITED STATES SENAT", na=False)
    & g["candidate"].astype(str).str.upper().str.contains("CHRISTOPHER CAMPBELL", na=False)
)
g.loc[is_campbell_sen, "party_norm"] = "KYP"

g["county_clean"] = g["county"].fillna("").astype(str).str.upper().str.strip()
g["pcode_clean"] = g["precinct_code"].fillna("").astype(str).str.upper().str.strip()
g["pname_clean"] = g["precinct_name"].fillna("").astype(str).str.strip()
g["PrecinctID"] = g["county_clean"] + "_" + g["pcode_clean"]

off_up = g["office"].fillna("").astype(str).str.upper()
is_us_sen = off_up.str.contains("UNITED STATES SENAT", na=False) & ~off_up.str.contains("STATE SENAT|STATE REP", na=False)
sen = g[is_us_sen].copy()

sen_tot = (
    sen.groupby(["PrecinctID", "county_clean", "pcode_clean"], as_index=False)["total_votes"]
    .sum()
    .rename(columns={"county_clean": "county", "pcode_clean": "precinct_code", "total_votes": "sen_total_votes"})
)
pname_map = sen[sen["pname_clean"] != ""].groupby("PrecinctID")["pname_clean"].first()
sen_tot["precinct_name"] = sen_tot["PrecinctID"].map(pname_map).fillna("")

sen_kyp = sen[sen["party_norm"] == "KYP"].groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "sen_kyp_votes"})
sen_rep = sen[sen["party_norm"] == "REP"].groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "sen_rep_votes"})
sen_dem = sen[sen["party_norm"] == "DEM"].groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "sen_dem_votes"})

prec = (
    sen_tot.merge(sen_kyp, on="PrecinctID", how="left")
    .merge(sen_rep, on="PrecinctID", how="left")
    .merge(sen_dem, on="PrecinctID", how="left")
)
for col in ["sen_kyp_votes", "sen_rep_votes", "sen_dem_votes"]:
    prec[col] = prec[col].fillna(0).astype(int)

prec["sen_kyp_pct"] = np.where(prec["sen_total_votes"] > 0, prec["sen_kyp_votes"] / prec["sen_total_votes"] * 100.0, np.nan)
prec["sen_margin_rd"] = np.where(prec["sen_total_votes"] > 0, (prec["sen_rep_votes"] - prec["sen_dem_votes"]) / prec["sen_total_votes"] * 100.0, np.nan)

is_us_house = off_up.str.contains("CONGRESS|UNITED STATES REP", na=False) & ~off_up.str.contains("STATE SENAT|STATE REP", na=False)
house = g[is_us_house].copy()
house_tot = house.groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "house_total_votes"})
house_kyp = house[house["party_norm"] == "KYP"].groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "house_kyp_votes"})

prec = prec.merge(house_tot, on="PrecinctID", how="left").merge(house_kyp, on="PrecinctID", how="left")
prec["house_kyp_votes"] = prec["house_kyp_votes"].fillna(0).astype(int)

sp = g[off_up.str.contains("STRAIGHT PARTY")].copy()
sp_kyp = sp[sp["party_norm"] == "KYP"].groupby("PrecinctID", as_index=False)["total_votes"].sum().rename(columns={"total_votes": "sp_kyp_votes"})
prec = prec.merge(sp_kyp, on="PrecinctID", how="left")
prec["sp_kyp_votes"] = prec["sp_kyp_votes"].fillna(0).astype(int)

prec.sort_values("sen_kyp_pct", ascending=False).to_csv(OUT_CSV, index=False)
active = prec[prec["sen_total_votes"] >= 50].copy()

print("=================================================================")
print("2026 GENERAL ELECTION: KENTUCKY PARTY (KYP) PRECINCT QA & SUMMARY")
print("=================================================================")
print(f"Total Senate precincts parsed : {len(prec):,}")
print(f"Active precincts (>=50 votes) : {len(active):,}")
print(f"Total KYP U.S. Senate votes   : {prec['sen_kyp_votes'].sum():,} / {prec['sen_total_votes'].sum():,} ({prec['sen_kyp_votes'].sum()/prec['sen_total_votes'].sum()*100:.2f}%)")
print(f"Total KYP U.S. House votes    : {prec['house_kyp_votes'].sum():,}")
print(f"Total KYP Straight-Party votes: {prec['sp_kyp_votes'].sum():,}")
print(f"Precincts with 0 KYP Sen votes: {(active['sen_kyp_votes'] == 0).sum():,} ({(active['sen_kyp_votes'] == 0).mean()*100:.1f}%)")

print("\n=== Distribution of KYP U.S. Senate Vote Share (Active >= 50 votes) ===")
for pct_label, val in active["sen_kyp_pct"].quantile([0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99, 1.0]).items():
    print(f"  {int(pct_label*100):3d}th percentile : {val:6.2f}%")
print(f"  Mean            : {active['sen_kyp_pct'].mean():6.2f}% (SD: {active['sen_kyp_pct'].std():.2f}%)")

print("\n=== TOP 15 PRECINCTS FOR KYP (U.S. Senate %, min 50 votes) ===")
print(active.sort_values(["sen_kyp_pct", "sen_kyp_votes"], ascending=[False, False]).head(15)[["county", "precinct_code", "precinct_name", "sen_kyp_votes", "sen_total_votes", "sen_kyp_pct", "sen_margin_rd"]].to_string(index=False))

print("\n=== BOTTOM 15 PRECINCTS FOR KYP (Lowest %, largest turnout first) ===")
print(active.sort_values(["sen_kyp_pct", "sen_total_votes"], ascending=[True, False]).head(15)[["county", "precinct_code", "precinct_name", "sen_kyp_votes", "sen_total_votes", "sen_kyp_pct", "sen_margin_rd"]].to_string(index=False))

co = prec.groupby("county", as_index=False).agg(sen_kyp_votes=("sen_kyp_votes", "sum"), sen_total_votes=("sen_total_votes", "sum"), house_kyp_votes=("house_kyp_votes", "sum"), sp_kyp_votes=("sp_kyp_votes", "sum"))
co["co_kyp_pct"] = co["sen_kyp_votes"] / co["sen_total_votes"] * 100.0
print("\n=== TOP 15 COUNTIES BY KYP U.S. SENATE VOTE SHARE ===")
print(co.sort_values("co_kyp_pct", ascending=False).head(15).to_string(index=False))

fig, axes = plt.subplots(1, 3, figsize=(16, 5), dpi=150)
axes[0].hist(active["sen_kyp_pct"].dropna(), bins=40, color="#3b528b", edgecolor="white", alpha=0.9)
axes[0].axvline(active["sen_kyp_pct"].median(), color="#21918c", linestyle="--", linewidth=2, label=f"Median: {active['sen_kyp_pct'].median():.2f}%")
axes[0].axvline(active["sen_kyp_pct"].mean(), color="#d97706", linestyle=":", linewidth=2, label=f"Mean: {active['sen_kyp_pct'].mean():.2f}%")
axes[0].set_title("Precinct KYP U.S. Senate Share Distribution\n(Active Precincts >= 50 Votes)")
axes[0].set_xlabel("KYP Share of U.S. Senate Vote (%)")
axes[0].set_ylabel("Number of Precincts")
axes[0].legend()

axes[1].scatter(active["sen_margin_rd"], active["sen_kyp_pct"], alpha=0.30, s=14, color="#21918c")
axes[1].axvline(0, color="#64748b", linestyle="--", linewidth=1)
axes[1].set_title("KYP Senate Share vs. Partisan Lean\n(R - D Margin)")
axes[1].set_xlabel("U.S. Senate Margin: R - D (%)")
axes[1].set_ylabel("KYP Senate Share (%)")

top12_co = co.sort_values("co_kyp_pct", ascending=True).tail(12)
axes[2].barh(top12_co["county"], top12_co["co_kyp_pct"], color="#3b528b")
axes[2].set_title("Top 12 Counties: KYP U.S. Senate Share (%)")
axes[2].set_xlabel("KYP Share of County Senate Vote (%)")

plt.tight_layout()
plt.savefig(OUT_DIST_PNG, dpi=180)
plt.close(fig)

vtd = gpd.read_parquet(VTD_PARQUET)
counties = gpd.read_parquet(COUNTY_PARQUET)

vtd["join_id"] = vtd["CountyName"].astype(str).str.upper().str.strip() + "_" + vtd["PrecinctCo"].astype(str).str.upper().str.strip()
prec["join_id"] = prec["PrecinctID"]
vtd = vtd.merge(prec[["join_id", "sen_kyp_votes", "sen_total_votes", "sen_kyp_pct"]], on="join_id", how="left")

tri_colors = ["#2c115f", "#482878", "#21918c", "#35b779", "#fde725"]
cmap = mcolors.LinearSegmentedColormap.from_list("kyp_tricolor_cb", tri_colors, N=256)
vmax = max(4.0, round(float(vtd["sen_kyp_pct"].dropna().quantile(0.98)), 1))
norm = mcolors.Normalize(vmin=0.0, vmax=vmax)

fig, ax = plt.subplots(figsize=(16, 8.5), dpi=220)
fig.patch.set_facecolor("#ffffff")
ax.set_facecolor("#f8fafc")

missing = vtd[vtd["sen_kyp_pct"].isna()]
if len(missing) > 0:
    missing.plot(ax=ax, color="#e2e8f0", edgecolor="#94a3b8", linewidth=0.18, hatch="////")

present = vtd[vtd["sen_kyp_pct"].notna()]
present.plot(ax=ax, column="sen_kyp_pct", cmap=cmap, norm=norm, edgecolor="#1e293b", linewidth=0.12)
counties.boundary.plot(ax=ax, color="#0f172a", linewidth=0.75, alpha=0.85)

sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, ax=ax, fraction=0.024, pad=0.015, shrink=0.68, extend="max")
cbar.set_label("Kentucky Party (KYP) Share of 2026 U.S. Senate Vote (%)", fontsize=11, fontweight="bold", color="#0f172a")

no_data_patch = mpatches.Patch(facecolor="#e2e8f0", edgecolor="#94a3b8", hatch="////", label="No Precinct-Level Data Reported")
ax.legend(handles=[no_data_patch], loc="lower left", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1", fontsize=9.5)

total_kyp, total_sen = int(prec["sen_kyp_votes"].sum()), int(prec["sen_total_votes"].sum())
sw_pct = (total_kyp / total_sen * 100.0) if total_sen > 0 else 0.0

ax.set_title("Kentucky Party (KYP) Vote Share by Precinct — 2026 General Election (U.S. Senate)", fontsize=15.5, fontweight="bold", color="#0f172a", pad=18)
plt.suptitle(f"KYP Candidate: {total_kyp:,} votes ({sw_pct:.2f}% statewide across {len(present):,} reported precincts)  |  Tri-Color Colorblind-Safe Scale (Indigo -> Teal -> Gold)", fontsize=10.5, color="#334155", y=0.925)
ax.text(0.99, 0.01, "Projection: NAD83 / Kentucky Single Zone (EPSG:3089)  •  Source: Kentucky State Board of Elections & County ENR Reports", transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5, color="#475569")

ax.set_axis_off()
plt.tight_layout()
plt.savefig(OUT_MAP_PNG, dpi=220, bbox_inches="tight")
plt.close(fig)

print(f"\nMatched VTD polygons       : {len(present):,} / {len(vtd):,}")
print(f"Saved precinct KYP table   -> {OUT_CSV}")
print(f"Saved distribution chart   -> {OUT_DIST_PNG}")
print(f"Saved tri-color map PNG    -> {OUT_MAP_PNG} (vmax capped at {vmax:.1f}%)")
