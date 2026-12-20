#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 15:44:59 2026

@author: linuxlaptop
"""

import json
from pathlib import Path
import pandas as pd
from turnout_data_loader import load_turnout_and_geo
from config import MASTER_FULL_CSV

DOCS_DIR = MASTER_FULL_CSV.parent.parent / "docs"
OUT_HTML = DOCS_DIR / "ky_historical_turnout_explorer.html"

def build_compact_payload(df: pd.DataFrame) -> dict:
    """Packs Statewide and County time series into a lightweight JSON dict for browser JS."""
    df = df.copy()
    df["Age_Group"] = df["Age_Group"].str.replace("OVER", "over", regex=False)
    payload = {"statewide": {}, "counties": {}}

    for geo_type, bucket in [("Statewide", "statewide"), ("County", "counties")]:
        sub = df[df["Geography_Type"] == geo_type]
        for geo_name, gdf in sub.groupby("Geography_Name"):
            entry = {"overall": {}, "sex": {}, "age": {}, "party": {}}

            # Overall & Party (Age_Group == Total, Sex == All)
            tot = gdf[(gdf["Age_Group"] == "Total") & (gdf["Sex"] == "All")]
            for etype in ("General", "Primary"):
                et = tot[tot["Election_Type"] == etype]
                entry["overall"][etype] = {
                    "x": et["Election_Code"].tolist(),
                    "y": et["Total_Pct"].tolist(),
                    "yr": et["Year"].tolist(),
                }
                entry["party"][etype] = {
                    "x": et["Election_Code"].tolist(),
                    "yr": et["Year"].tolist(),
                    "Dem": et["Dem_Pct"].tolist(),
                    "Rep": et["Rep_Pct"].tolist(),
                    "Other": et["Other_Pct"].tolist(),
                }

            # By Sex (Age_Group == Total, Sex in Females/Males)
            for etype in ("General", "Primary"):
                et = gdf[(gdf["Election_Type"] == etype) & (gdf["Age_Group"] == "Total")]
                entry["sex"][etype] = {}
                for sex in ("Females", "Males"):
                    st = et[et["Sex"] == sex]
                    entry["sex"][etype][sex] = {
                        "x": st["Election_Code"].tolist(),
                        "yr": st["Year"].tolist(),
                        "y": st["Total_Pct"].tolist(),
                    }

            # By Age Cohort (Sex == All, Age_Group != Total)
            for etype in ("General", "Primary"):
                et = gdf[(gdf["Election_Type"] == etype) & (gdf["Sex"] == "All") & (gdf["Age_Group"] != "Total")]
                entry["age"][etype] = {}
                for ag, ag_df in et.groupby("Age_Group"):
                    entry["age"][etype][ag] = {
                        "x": ag_df["Election_Code"].tolist(),
                        "yr": ag_df["Year"].tolist(),
                        "y": ag_df["Total_Pct"].tolist(),
                    }

            if bucket == "statewide":
                payload["statewide"] = entry
            else:
                payload["counties"][geo_name] = entry

    return payload

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Kentucky Historical Voter Turnout Explorer (1998–2026)</title>
  <script src="https://plot.ly"></script>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background: #f8f9fa; color: #222; }
    .container { max-width: 1380px; margin: 0 auto; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.08); }
    .controls { display: flex; flex-wrap: wrap; gap: 20px; align-items: center; padding: 10px 20px; background: #f1f4f8; border-top: 1px solid #dce1e7; border-bottom: 1px solid #dce1e7; font-size: 14px; }
    .ctrl-group { display: flex; align-items: center; gap: 8px; }
    .ctrl-group strong { color: #1a365d; }
    select, label { cursor: pointer; }
  </style>
</head>
<body>
<div class="container">
  <div id="ky-map"></div>
  <div class="controls">
    <div class="ctrl-group">
      <strong>County:</strong>
      <select id="county-select"></select>
    </div>
    <div class="ctrl-group">
      <strong>Breakdown:</strong>
      <label><input type="radio" name="view" value="overall" checked> Overall (G &amp; P)</label>
      <label><input type="radio" name="view" value="sex"> By Sex</label>
      <label><input type="radio" name="view" value="age"> By Age Group</label>
      <label><input type="radio" name="view" value="party"> By Party</label>
    </div>
    <div class="ctrl-group">
      <strong>Election (Sex/Age/Party):</strong>
      <label><input type="radio" name="etype" value="General" checked> General</label>
      <label><input type="radio" name="etype" value="Primary"> Primary</label>
    </div>
    <div class="ctrl-group">
      <strong>Start Year:</strong>
      <label><input type="radio" name="minyr" value="2006" checked> 2006–2026 (Exact)</label>
      <label><input type="radio" name="minyr" value="1998"> 1998–2026 (All)</label>
    </div>
  </div>
  <div id="turnout-chart"></div>
</div>
<script>
const GEOJSON = __GEOJSON__;
const MAP_META = __MAP_META__;
const DATA = __DATA__;

let selectedCounty = "DAVIESS";
const selDropdown = document.getElementById("county-select");
MAP_META.keys.forEach((k, i) => {
  const opt = document.createElement("option");
  opt.value = k;
  opt.textContent = MAP_META.names[i] + " County";
  if (k === selectedCounty) opt.selected = true;
  selDropdown.appendChild(opt);
});

function titleCase(s) {
  return s.toLowerCase().replace(/\\b\\w/g, c => c.toUpperCase());
}

function filterByYear(series, minYr) {
  const x = [], y = [];
  for (let i = 0; i < series.x.length; i++) {
    if (series.yr[i] >= minYr) { x.push(series.x[i]); y.push(series.y[i]); }
  }
  return { x, y };
}

function renderMap() {
  const idx = MAP_META.keys.indexOf(selectedCounty);
  const baseTrace = {
    type: "choropleth", geojson: GEOJSON, locations: MAP_META.keys,
    featureidkey: "properties.COUNTY_KEY", z: MAP_META.z, text: MAP_META.names,
    colorscale: "Blues", colorbar: { title: "Avg General<br>Turnout %", thickness: 14, len: 0.75 },
    hovertemplate: "<b>%{text} County</b><br>Avg General Turnout (2006–2026): %{z:.1f}%<extra></extra>",
    marker: { line: { color: "#444", width: 0.7 } }
  };
  const hiTrace = {
    type: "choropleth", geojson: GEOJSON, locations: [selectedCounty],
    featureidkey: "properties.COUNTY_KEY", z:,
    colorscale: [[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale: false, hoverinfo: "skip",
    marker: { line: { color: "#d62728", width: 3.2 } }
  };
  const layout = {
    title: `Kentucky Voter Turnout Explorer — Selected: ${titleCase(selectedCounty)} County (Click any county)`,
    geo: { fitbounds: "locations", visible: false },
    margin: { l: 10, r: 10, t: 42, b: 5 }, height: 340
  };
  Plotly.react("ky-map", [baseTrace, hiTrace], layout, { displayModeBar: false, responsive: true });
}

function renderChart() {
  const view = document.querySelector('input[name="view"]:checked').value;
  const etype = document.querySelector('input[name="etype"]:checked').value;
  const minYr = parseInt(document.querySelector('input[name="minyr"]:checked').value, 10);
  const sw = DATA.statewide;
  const ct = DATA.counties[selectedCounty];
  const traces = [];
  let title = "";

  if (view === "overall") {
    [["General", "#1f77b4"], ["Primary", "#ff7f0e"]].forEach(([et, col]) => {
      const s1 = filterByYear(sw.overall[et], minYr);
      const c1 = filterByYear(ct.overall[et], minYr);
      traces.push({ x: s1.x, y: s1.y, mode: "lines+markers", name: `Statewide ${et} (Thick)`, line: { width: 4.5, color: col }, marker: { size: 7 } });
      traces.push({ x: c1.x, y: c1.y, mode: "lines+markers", name: `${titleCase(selectedCounty)} ${et}`, line: { width: 2, dash: "dash", color: col }, marker: { size: 6 } });
    });
    title = `${titleCase(selectedCounty)} County vs. Statewide Turnout — General & Primary (${minYr}–2026)`;
  } else if (view === "sex") {
    [["Females", "#e377c2"], ["Males", "#17becf"]].forEach(([sx, col]) => {
      const s1 = filterByYear(sw.sex[etype][sx], minYr);
      const c1 = filterByYear(ct.sex[etype][sx], minYr);
      traces.push({ x: s1.x, y: s1.y, mode: "lines+markers", name: `Statewide ${sx} (Thick)`, line: { width: 4.5, color: col } });
      traces.push({ x: c1.x, y: c1.y, mode: "lines+markers", name: `${titleCase(selectedCounty)} ${sx}`, line: { width: 2, dash: "dash", color: col } });
    });
    title = `${titleCase(selectedCounty)} vs. Statewide ${etype} Turnout by Sex (${minYr}–2026)`;
  } else if (view === "age") {
    const palette = ["#2ca02c", "#1f77b4", "#9467bd", "#ff7f0e", "#d62728"];
    Object.keys(sw.age[etype]).sort().forEach((ag, i) => {
      const col = palette[i % palette.length];
      const s1 = filterByYear(sw.age[etype][ag], minYr);
      const c1 = filterByYear(ct.age[etype][ag], minYr);
      traces.push({ x: s1.x, y: s1.y, mode: "lines+markers", name: `Statewide ${ag} (Thick)`, line: { width: 4, color: col } });
      traces.push({ x: c1.x, y: c1.y, mode: "lines+markers", name: `${titleCase(selectedCounty)} ${ag}`, line: { width: 1.8, dash: "dot", color: col } });
    });
    title = `${titleCase(selectedCounty)} vs. Statewide ${etype} Turnout by Age Group (${minYr}–2026)`;
  } else if (view === "party") {
    [["Dem", "Democrat", "#1f77b4"], ["Rep", "Republican", "#d62728"], ["Other", "Other", "#7f7f7f"]].forEach(([key, lbl, col]) => {
      const sRaw = sw.party[etype], cRaw = ct.party[etype];
      const s1 = filterByYear({ x: sRaw.x, yr: sRaw.yr, y: sRaw[key] }, minYr);
      const c1 = filterByYear({ x: cRaw.x, yr: cRaw.yr, y: cRaw[key] }, minYr);
      traces.push({ x: s1.x, y: s1.y, mode: "lines+markers", name: `Statewide ${lbl} (Thick)`, line: { width: 4.5, color: col } });
      traces.push({ x: c1.x, y: c1.y, mode: "lines+markers", name: `${titleCase(selectedCounty)} ${lbl}`, line: { width: 2, dash: "dash", color: col } });
    });
    title = `${titleCase(selectedCounty)} vs. Statewide ${etype} Turnout by Party (${minYr}–2026)`;
  }
  Plotly.react("turnout-chart", traces, {
    title,
    yaxis: { title: "Turnout (%)", range: [0, 100] },
    xaxis: { title: "Election", tickangle: -45 },
    hovermode: "x unified",
    legend: { orientation: "v", x: 1.01, y: 1.0 },
    margin: { l: 55, r: 20, t: 48, b: 65 },
    height: 440
  }, { responsive: true });
}

renderMap();
renderChart();

document.getElementById("ky-map").on("plotly_click", ev => {
  if (ev && ev.points && ev.points.length) {
    selectedCounty = ev.points[0].location;
    selDropdown.value = selectedCounty;
    renderMap();
    renderChart();
  }
});
selDropdown.addEventListener("change", e => {
  selectedCounty = e.target.value;
  renderMap();
  renderChart();
});
document.querySelectorAll("input[type=radio]").forEach(el => el.addEventListener("change", renderChart));
</script>
</body>
</html>
"""

def export_html():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    df, gdf, _ = load_turnout_and_geo()
    # Simplify geometry slightly (~100m tolerance in degrees) so the HTML file stays lightweight (~450 KB)
    gdf_sim = gdf.copy()
    gdf_sim["geometry"] = gdf_sim["geometry"].simplify(tolerance=0.001, preserve_topology=True)
    geojson = json.loads(gdf_sim[["COUNTY_KEY", "NAME", "geometry"]].to_json())

    map_meta = {
        "keys": gdf_sim["COUNTY_KEY"].tolist(),
        "names": gdf_sim["NAME"].tolist(),
        "z": gdf_sim["Avg_Gen_Turnout_Pct"].tolist(),
    }
    payload = build_compact_payload(df)

    html = (
        HTML_TEMPLATE
        .replace("__GEOJSON__", json.dumps(geojson, separators=(",", ":")))
        .replace("__MAP_META__", json.dumps(map_meta, separators=(",", ":")))
        .replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    )
    OUT_HTML.write_text(html, encoding="utf-8")
    size_kb = OUT_HTML.stat().st_size / 1024
    print(f"Exported standalone GitHub Pages map ({size_kb:.1f} KB) -> {OUT_HTML}")

if __name__ == "__main__":
    export_html()

