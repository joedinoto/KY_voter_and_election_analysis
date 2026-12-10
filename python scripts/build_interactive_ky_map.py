#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 15:14:56 2026

@author: linuxlaptop
"""

import os
import branca.element
import folium
import geopandas as gpd
import matplotlib
import matplotlib.colors as mcolors
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

CORR_CSV = os.path.join(
    BASE_DIR, "output_csv", "ky_realignment_vs_vote_swing_2020_2026.csv"
)
PARQUET_PATH = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_HTML = os.path.join(BASE_DIR, "maps", "ky_interactive_explorer.html")
OUT_DOCS_HTML = os.path.join(BASE_DIR, "docs", "index.html")

# 1. Load GeoParquet and reproject to WGS84 (EPSG:4326) for Leaflet
gdf = gpd.read_parquet(PARQUET_PATH).to_crs(epsg=4326)
gdf["fips"] = gdf["fips"].astype(str).str.strip()

# 2. Load cross-referenced registration + election metrics (2017–2026)
df = pd.read_csv(CORR_CSV)
df["fips"] = df["fips"].astype(str).str.strip()
geo_merged = gdf.merge(df, on="fips", how="left")

# 3. Create clean offline map canvas
m = folium.Map(
    location=[37.75, -85.75],
    zoom_start=7,
    tiles=None,
    width="100%",
    height="65%",
    attribution_control=False,
)


matplotlib.colormaps.register(
    mcolors.LinearSegmentedColormap.from_list(
        "blue_gold_red",
        ["#1e3a8a", "#2563eb", "#facc15", "#dc2626", "#7f1d1d"],
        N=256,
    ),
    force=True,
)
cmap_tricolor = "blue_gold_red"

layers = [
    ("2026 U.S. Senate Margin (Barr - Booker)", "sen26_margin", cmap_tricolor, True),
    ("2026 U.S. House Margin (Rep - Dem)", "house26_margin", cmap_tricolor, False),
    (
        "2024 Pres to 2026 Senate Swing",
        "pres24_to_sen26_swing",
        "coolwarm",
        False,
    ),
    ("2026 General Election Turnout (%)", "turnout_2026", "YlGnBu", False),
    ("2024 Presidential Margin (Rep - Dem)", "pres24_margin", cmap_tricolor, False),
    (
        "2017–2026 Registration Shift Toward Rep",
        "margin_shift_toward_rep",
        "YlOrRd",
        False,
    ),
    (
        "2023 Gov vs. 2024 Pres Ticket Split",
        "gov23_vs_pres24_split",
        "PuOr",
        False,
    ),
    ("2020–2024 Presidential Swing", "pres_swing_20_to_24", "coolwarm", False),
    ("2024 General Election Turnout (%)", "turnout_2024", "YlGnBu", False),
]

for layer_name, col, cmap, show_default in layers:
  is_div = cmap == "blue_gold_red"
  geo_merged.explore(
      m=m,
      column=col,
      name=layer_name,
      cmap=cmap,
      vmin=-65 if is_div else None,
      vmax=65 if is_div else None,
      overlay=False,
      tooltip=False,
      popup=False,
      style_kwds={"color": "#222222", "weight": 0.6, "fillOpacity": 0.78},
      show=show_default,
  )

# 4. Transparent interaction layer for hover/click & 3-county pinning
interaction_layer = folium.GeoJson(
    geo_merged,
    name="County Hover & Click Selector",
    control=False,
    style_function=lambda _: {
        "fillColor": "transparent",
        "color": "transparent",
        "weight": 0,
        "fillOpacity": 0,
    },
)
interaction_layer.add_to(m)

folium.LayerControl(collapsed=False).add_to(m)

# 5. Build custom UI: exclusive legend sync, docked search, 3-county table, and help drawer
map_var = m.get_name()
layer_var = interaction_layer.get_name()
layer_names_js = (
    "[" + ", ".join(f'"{name}"' for name, _, _, _ in layers) + "]"
)
county_options_html = "\n".join(
    f'<option value="{c.title()}">'
    for c in sorted(geo_merged["County_Name"].dropna().unique())
)

panel_html = f"""
<style>
  .leaflet-container {{
    background: #cbd5e1 !important;
  }}
  html, body {{
    height: 100%;
    margin: 0;
    padding: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #f8f9fa;
    overflow: hidden;
  }}
  #county-search-box {{
    background: #ffffff;
    padding: 10px 12px;
    border-radius: 5px;
    box-shadow: 0 1px 5px rgba(0,0,0,0.35);
    width: 265px;
    box-sizing: border-box;
    margin-top: 8px;
    pointer-events: auto;
  }}
  #county-search-box label {{
    display: block;
    font-size: 12px;
    font-weight: 700;
    color: #334155;
    margin-bottom: 5px;
  }}
  #county-search-input {{
    width: 100%;
    padding: 6px 8px;
    font-size: 13px;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    box-sizing: border-box;
  }}
  #county-dashboard {{
    height: 35%;
    box-sizing: border-box;
    padding: 12px 24px;
    background: #ffffff;
    border-top: 2px solid #cbd5e1;
    overflow-y: auto;
    overflow-x: auto;
  }}
  #county-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  #county-title {{
    font-size: 18px;
    font-weight: 700;
    color: #0f172a;
    margin: 0;
  }}
  #county-controls {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  #county-hint {{
    font-size: 13px;
    color: #64748b;
  }}
  .ui-btn {{
    padding: 5px 11px;
    font-size: 12px;
    font-weight: 600;
    background: #e2e8f0;
    color: #1e293b;
    border: none;
    border-radius: 4px;
    cursor: pointer;
  }}
  .ui-btn:hover {{
    background: #cbd5e1;
  }}
  .ui-btn-primary {{
    background: #0f172a;
    color: #ffffff;
  }}
  .ui-btn-primary:hover {{
    background: #334155;
  }}
  table.ky-stats {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
    white-space: nowrap;
  }}
  table.ky-stats th {{
    background: #f1f5f9;
    color: #334155;
    text-align: left;
    padding: 7px 8px;
    border-bottom: 2px solid #cbd5e1;
    font-weight: 600;
  }}
  table.ky-stats td {{
    padding: 7px 8px;
    border-bottom: 1px solid #e2e8f0;
    color: #0f172a;
    font-variant-numeric: tabular-nums;
  }}
  tr.hover-preview td {{
    background: #f8fafc;
    color: #475569;
    font-style: italic;
  }}
  .pin-badge {{
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 6px;
  }}
  .unpin-btn {{
    background: none;
    border: 1px solid #cbd5e1;
    border-radius: 3px;
    color: #64748b;
    cursor: pointer;
    font-size: 11px;
    padding: 1px 5px;
    margin-left: 6px;
  }}
  .unpin-btn:hover {{
    background: #fee2e2;
    color: #b91c1c;
    border-color: #fca5a5;
  }}
  #glossary-drawer {{
    position: fixed;
    top: 0;
    left: -380px;
    width: 360px;
    height: 100%;
    background: #ffffff;
    box-shadow: 2px 0 12px rgba(0,0,0,0.22);
    z-index: 2000;
    transition: left 0.25s ease;
    display: flex;
    flex-direction: column;
    box-sizing: border-box;
  }}
  #glossary-drawer.open {{
    left: 0;
  }}
  #glossary-header {{
    padding: 16px 20px;
    background: #0f172a;
    color: #ffffff;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  #glossary-header h3 {{
    margin: 0;
    font-size: 16px;
  }}
  #close-glossary-btn {{
    background: none;
    border: none;
    color: #cbd5e1;
    font-size: 18px;
    cursor: pointer;
  }}
  #close-glossary-btn:hover {{
    color: #ffffff;
  }}
  #glossary-body {{
    padding: 16px 20px;
    overflow-y: auto;
    font-size: 13px;
    line-height: 1.5;
    color: #334155;
  }}
  .glossary-item {{
    margin-bottom: 14px;
    padding-bottom: 10px;
    border-bottom: 1px solid #e2e8f0;
  }}
  .glossary-item strong {{
    display: block;
    color: #0f172a;
    font-size: 13.5px;
    margin-bottom: 2px;
  }}
</style>

<div id="county-search-box" class="leaflet-control">
  <label for="county-search-input">Search &amp; Pin County (Max 3):</label>
  <input id="county-search-input" list="ky-county-list" placeholder="Type county name..." autocomplete="off" />
  <datalist id="ky-county-list">
    {county_options_html}
  </datalist>
</div>

<div id="glossary-drawer">
  <div id="glossary-header">
    <h3>Table Column Definitions</h3>
    <button id="close-glossary-btn" type="button" title="Close">✕</button>
  </div>
  <div id="glossary-body">
    <div class="glossary-item">
      <strong>2026 Sen Margin</strong>
      2026 U.S. Senate general election vote share margin (<em>Andy Barr % − Charles Booker %</em>) out of all votes cast. Positive (+) values indicate a Republican win; negative (−) values indicate a Democratic win.
    </div>
    <div class="glossary-item">
      <strong>2026 House Margin</strong>
      2026 U.S. House general election vote share margin (<em>Rep % − Dem %</em>) across Kentucky Congressional Districts 1–6 (includes unopposed races).
    </div>
    <div class="glossary-item">
      <strong>24 Pres → 26 Sen Swing</strong>
      Change in margin from the 2024 Presidential race to the 2026 U.S. Senate race (<em>2026 Sen Margin − 2024 Pres Margin</em>). Negative values show counties that swung toward the Democratic candidate compared to 2024.
    </div>
    <div class="glossary-item">
      <strong>2026 Turnout</strong>
      Total votes cast in the 2026 U.S. Senate race divided by November 2026 registered voters.
    </div>
    <div class="glossary-item">
      <strong>Registered (2026)</strong>
      Total active registered voters in the county as of November 2026.
    </div>
    <div class="glossary-item">
      <strong>Reg Growth (17–26)</strong>
      Percentage change in total registered voters between February 2017 and November 2026.
    </div>
    <div class="glossary-item">
      <strong>2017 Reg Margin &amp; 2026 Reg Margin</strong>
      Republican registration share minus Democratic registration share (<em>Rep % − Dem %</em>).
    </div>
    <div class="glossary-item">
      <strong>Reg Shift (Rep)</strong>
      Net change in registration margin from 2017 to 2026 (<em>2026 Reg Margin − 2017 Reg Margin</em>).
    </div>
    <div class="glossary-item">
      <strong>2020 Pres Margin &amp; 2024 Pres Margin</strong>
      General election presidential margin (<em>Trump % − Biden/Harris %</em>).
    </div>
    <div class="glossary-item">
      <strong>20–24 Pres Swing</strong>
      Change in presidential margin between 2020 and 2024 (<em>2024 Pres Margin − 2020 Pres Margin</em>).
    </div>
    <div class="glossary-item">
      <strong>2023 Gov Margin &amp; Gov-to-Pres Split</strong>
      2023 Gubernatorial margin (<em>Cameron % − Beshear %</em>) and the ticket-splitting gap (<em>2024 Pres Margin − 2023 Gov Margin</em>).
    </div>
    <div class="glossary-item">
      <strong>2024 Turnout</strong>
      Total votes cast in the 2024 Presidential race divided by November 2024 registered voters.
    </div>
  </div>
</div>

<div id="county-dashboard">
  <div id="county-header">
    <h2 id="county-title">County Comparison Table (0 of 3 Pinned)</h2>
    <div id="county-controls">
      <span id="county-hint">Hover to preview • Click or search to pin up to 3 counties</span>
      <button id="toggle-glossary-btn" class="ui-btn ui-btn-primary" type="button">Column Guide</button>
      <button id="clear-pins-btn" class="ui-btn" type="button">Clear Pinned</button>
    </div>
  </div>
  <table class="ky-stats">
    <thead>
      <tr>
        <th>County</th>
        <th>2026 Sen Margin</th>
        <th>2026 House Margin</th>
        <th>24 Pres→26 Sen Swing</th>
        <th>2026 Turnout</th>
        <th>Registered (2026)</th>
        <th>Reg Growth (17–26)</th>
        <th>2017 Reg Margin</th>
        <th>2026 Reg Margin</th>
        <th>Reg Shift (Rep)</th>
        <th>2020 Pres Margin</th>
        <th>2024 Pres Margin</th>
        <th>20–24 Pres Swing</th>
        <th>2023 Gov Margin</th>
        <th>Gov-to-Pres Split</th>
        <th>2024 Turnout</th>
      </tr>
    </thead>
    <tbody id="ky-stats-body">
      <tr class="hover-preview">
        <td colspan="16">Hover over any county on the map to preview its metrics...</td>
      </tr>
    </tbody>
  </table>
</div>

<script>
document.addEventListener("DOMContentLoaded", function() {{

  L.control.attribution({{ position: "bottomright", prefix: false }})
    .addAttribution('Data: <a href="' + "https://elect.ky.gov/results/Pages/default.aspx" + '" target="_blank" rel="noopener">Kentucky State Board of Elections</a>')
    .addTo({map_var});

  const topRightCorner = document.querySelector(".leaflet-top.leaflet-right");
  const bottomLeftCorner = document.querySelector(".leaflet-bottom.leaflet-left");
  const searchBox = document.getElementById("county-search-box");

  // --- 1. Collect the 9 individual SVG color bars inside the legend control ---
  const layerNames = {layer_names_js};
  const legendControl = document.querySelector("#legend.leaflet-control") || document.querySelector(".legend.leaflet-control");
  if (legendControl && bottomLeftCorner) {{
    bottomLeftCorner.appendChild(legendControl);
  }}

  const svgLegends = legendControl
    ? Array.from(legendControl.querySelectorAll("svg"))
    : Array.from(document.querySelectorAll(".leaflet-control svg"));

  if (topRightCorner && searchBox) {{
    topRightCorner.appendChild(searchBox);
    L.DomEvent.disableClickPropagation(searchBox);
    L.DomEvent.disableScrollPropagation(searchBox);
  }}

  function showOnlyLegend(activeIdx) {{
    svgLegends.forEach((svgEl, idx) => {{
      svgEl.style.display = (idx === activeIdx) ? "block" : "none";
    }});
  }}

  // Show only the initial layer's legend (index 0: 2026 U.S. Senate Margin)
  showOnlyLegend(0);

  {map_var}.on("baselayerchange", function(e) {{
    const idx = layerNames.indexOf(e.name);
    if (idx !== -1) {{
      showOnlyLegend(idx);
    }}
    // Keep interactive county borders on top after switching choropleth layers
    {layer_var}.bringToFront();
    pinnedLayers.forEach(lyr => lyr.bringToFront());
  }});

  // --- 2. Column Guide Slide-Out Drawer ---
  const drawer = document.getElementById("glossary-drawer");
  document.getElementById("toggle-glossary-btn").addEventListener("click", function() {{
    drawer.classList.toggle("open");
  }});
  document.getElementById("close-glossary-btn").addEventListener("click", function() {{
    drawer.classList.remove("open");
  }});

  // --- 3. Multi-County Pinning (Up to 3 Counties) & Hover Preview ---
  const pinColors = ["#000000", "#059669", "#7c3aed"];
  let pinnedLayers = [];
  let hoverLayer = null;
  const layerByName = {{}};

  const defaultStyle = {{
    fillColor: "transparent",
    color: "transparent",
    weight: 0,
    fillOpacity: 0
  }};

  const hoverStyle = {{
    color: "#334155",
    weight: 2,
    fillOpacity: 0.12
  }};

  function getPinnedStyle(slotIdx) {{
    return {{
      color: pinColors[slotIdx],
      weight: 4.5,
      fillOpacity: 0.06
    }};
  }}

  function fmtSigned(val) {{
    if (val === null || val === undefined || isNaN(val)) return "—";
    const num = Number(val).toFixed(2);
    return (Number(val) > 0 ? "+" : "") + num + "%";
  }}

  function fmtPct(val) {{
    if (val === null || val === undefined || isNaN(val)) return "—";
    return Number(val).toFixed(2) + "%";
  }}

  function buildRowHtml(props, slotIdx, isPreview) {{
    const badge = isPreview
      ? `<span style="color:#64748b;">(Hover) </span>`
      : `<span class="pin-badge" style="background:${{pinColors[slotIdx]}};"></span>`;
    const removeBtn = isPreview
      ? ""
      : `<button class="unpin-btn" onclick="window.unpinCounty('${{props.County_Name}}')" title="Remove">✕</button>`;

    return `
      <tr class="${{isPreview ? "hover-preview" : ""}}">
        <td>${{badge}}<strong>${{props.County_Name}}</strong>${{removeBtn}}</td>
        <td><strong>${{fmtSigned(props.sen26_margin)}}</strong></td>
        <td>${{fmtSigned(props.house26_margin)}}</td>
        <td><strong>${{fmtSigned(props.pres24_to_sen26_swing)}}</strong></td>
        <td>${{fmtPct(props.turnout_2026)}}</td>
        <td><strong>${{Number(props.reg_end).toLocaleString()}}</strong></td>
        <td>${{fmtSigned(props.reg_growth_pct)}}</td>
        <td>${{fmtSigned(props.margin_start)}}</td>
        <td>${{fmtSigned(props.margin_end)}}</td>
        <td><strong>${{fmtSigned(props.margin_shift_toward_rep)}}</strong></td>
        <td>${{fmtSigned(props.pres20_margin)}}</td>
        <td><strong>${{fmtSigned(props.pres24_margin)}}</strong></td>
        <td>${{fmtSigned(props.pres_swing_20_to_24)}}</td>
        <td>${{fmtSigned(props.gov23_margin)}}</td>
        <td><strong>${{fmtSigned(props.gov23_vs_pres24_split)}}</strong></td>
        <td>${{fmtPct(props.turnout_2024)}}</td>
      </tr>
    `;
  }}

  function refreshStylesAndTable() {{
    pinnedLayers.forEach((lyr, idx) => {{
      lyr.setStyle(getPinnedStyle(idx));
      lyr.bringToFront();
    }});

    document.getElementById("county-title").textContent =
      `County Comparison Table (${{pinnedLayers.length}} of 3 Pinned)`;

    const tbody = document.getElementById("ky-stats-body");
    let rowsHtml = pinnedLayers
      .map((lyr, idx) => buildRowHtml(lyr.feature.properties, idx, false))
      .join("");

    if (hoverLayer && !pinnedLayers.includes(hoverLayer) && pinnedLayers.length < 3) {{
      rowsHtml += buildRowHtml(hoverLayer.feature.properties, -1, true);
    }} else if (pinnedLayers.length === 0 && !hoverLayer) {{
      rowsHtml = `<tr class="hover-preview"><td colspan="16">Hover over any county on the map to preview its metrics...</td></tr>`;
    }}

    tbody.innerHTML = rowsHtml;
  }}

  function togglePinLayer(target) {{
    const existingIdx = pinnedLayers.indexOf(target);
    if (existingIdx !== -1) {{
      pinnedLayers.splice(existingIdx, 1);
      target.setStyle(target === hoverLayer ? hoverStyle : defaultStyle);
    }} else {{
      if (pinnedLayers.length >= 3) {{
        const oldest = pinnedLayers.shift();
        oldest.setStyle(defaultStyle);
      }}
      pinnedLayers.push(target);
    }}
    refreshStylesAndTable();
  }}

  window.unpinCounty = function(countyName) {{
    const target = layerByName[countyName.toUpperCase()];
    if (target) {{
      const idx = pinnedLayers.indexOf(target);
      if (idx !== -1) {{
        pinnedLayers.splice(idx, 1);
        target.setStyle(defaultStyle);
        refreshStylesAndTable();
      }}
    }}
  }};

  document.getElementById("clear-pins-btn").addEventListener("click", function() {{
    pinnedLayers.forEach(lyr => lyr.setStyle(defaultStyle));
    pinnedLayers = [];
    refreshStylesAndTable();
  }});

  {layer_var}.eachLayer(function(layer) {{
    const cname = layer.feature.properties.County_Name.toUpperCase();
    layerByName[cname] = layer;

    layer.on("mouseover", function(e) {{
      hoverLayer = e.target;
      if (!pinnedLayers.includes(hoverLayer)) {{
        hoverLayer.setStyle(hoverStyle);
        hoverLayer.bringToFront();
        pinnedLayers.forEach(lyr => lyr.bringToFront());
      }}
      refreshStylesAndTable();
    }});

    layer.on("mouseout", function(e) {{
      const target = e.target;
      if (hoverLayer === target) {{
        hoverLayer = null;
      }}
      if (!pinnedLayers.includes(target)) {{
        target.setStyle(defaultStyle);
      }}
      refreshStylesAndTable();
    }});

    layer.on("click", function(e) {{
      togglePinLayer(e.target);
    }});
  }});

  const searchInput = document.getElementById("county-search-input");
  searchInput.addEventListener("change", function() {{
    const val = searchInput.value.trim().toUpperCase();
    if (layerByName[val]) {{
      const target = layerByName[val];
      if (!pinnedLayers.includes(target)) {{
        togglePinLayer(target);
      }}
      {map_var}.fitBounds(target.getBounds(), {{ maxZoom: 9 }});
      searchInput.value = "";
    }}
  }});
}});
</script>
"""

m.get_root().html.add_child(branca.element.Element(panel_html))

os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
os.makedirs(os.path.dirname(OUT_DOCS_HTML), exist_ok=True)

m.save(OUT_HTML)
m.save(OUT_DOCS_HTML)
print(f"Saved interactive explorer -> {OUT_HTML}")
print(f"Saved GitHub Pages entry   -> {OUT_DOCS_HTML}")
