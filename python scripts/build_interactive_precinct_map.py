#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 17:57:33 2026

@author: linuxlaptop
"""
import os
import branca.colormap as bcm
import branca.element
import folium
import geopandas as gpd
from shapely.wkt import dumps, loads

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet"
)
COUNTY_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_HTML = os.path.join(BASE_DIR, "maps", "ky_2026_precinct_explorer.html")

# 1. Load VTD GeoParquet in EPSG:3089, simplify, reproject to WGS84, and round coordinates
vtd = gpd.read_parquet(VTD_PARQUET)
vtd["geometry"] = vtd["geometry"].simplify(
    tolerance=250, preserve_topology=True
)
vtd = vtd.to_crs(epsg=4326)
vtd["geometry"] = vtd["geometry"].apply(
    lambda g: loads(dumps(g, rounding_precision=5))
)

counties = gpd.read_parquet(COUNTY_PARQUET)
counties["geometry"] = counties["geometry"].simplify(
    tolerance=250, preserve_topology=True
)
counties = counties.to_crs(epsg=4326)
counties["geometry"] = counties["geometry"].apply(
    lambda g: loads(dumps(g, rounding_precision=5))
)

# Race-specific precinct availability flags
vtd["has_sen_g"] = vtd["sen26_g_tot"].fillna(0).gt(0)
vtd["has_house_g"] = vtd["house26_g_tot"].fillna(0).gt(0)
vtd["has_sen_p_rep"] = vtd["sen26_p_rep_tot"].fillna(0).gt(0)
vtd["has_sen_p_dem"] = vtd["sen26_p_dem_tot"].fillna(0).gt(0)

vtd["PrecinctNa"] = vtd["PrecinctNa"].fillna("").astype(str)
vtd["PrecinctCo"] = vtd["PrecinctCo"].fillna("").astype(str)
vtd["CountyName"] = vtd["CountyName"].fillna("").astype(str)
vtd["CD_Label"] = vtd["CD_Label"].fillna("").astype(str) if "CD_Label" in vtd.columns else ""

keep_cols = [
    "PrecinctID",
    "CountyName",
    "County_Upper",
    "CD_Label",
    "PrecinctCo",
    "PrecinctNa",
    "has_sen_g",
    "has_house_g",
    "has_sen_p_rep",
    "has_sen_p_dem",
    "sen26_g_dem",
    "sen26_g_rep",
    "sen26_g_tot",
    "sen26_g_margin",
    "house26_g_dem",
    "house26_g_rep",
    "house26_g_tot",
    "house26_g_margin",
    "sen26_p_barr",
    "sen26_p_cameron",
    "sen26_p_rep_tot",
    "sen26_p_barr_margin",
    "sen26_p_booker",
    "sen26_p_mcgrath",
    "sen26_p_dem_tot",
    "sen26_p_booker_margin",
    "geometry",
]
vtd_slim = vtd[keep_cols].copy()

float_cols = vtd_slim.select_dtypes(include=["float64", "float32"]).columns
vtd_slim[float_cols] = vtd_slim[float_cols].round(2)


# 3. Initialize offline Leaflet canvas (prefer_canvas=False so SVG hatch patterns render cleanly)
PALETTES = {
    "blue_gold_red_9": [
        "#0f172a",
        "#1e3a8a",
        "#2563eb",
        "#60a5fa",
        "#facc15",
        "#fb923c",
        "#dc2626",
        "#991b1b",
        "#450a0a",
    ],
    "purple_gold_orange_9": [
        "#2e1065",
        "#5b21b6",
        "#7c3aed",
        "#c4b5fd",
        "#fde047",
        "#fdba74",
        "#ea580c",
        "#9a3412",
        "#431407",
    ],
    "brown_gold_teal_9": [
        "#451a03",
        "#92400e",
        "#d97706",
        "#fcd34d",
        "#fef9c3",
        "#5eead4",
        "#0d9488",
        "#115e59",
        "#042f2e",
    ],
}

layers = [
    (
        "2026 General U.S. Senate (Barr - Booker)",
        "sen26_g_margin",
        "blue_gold_red_9",
    ),
    (
        "2026 General U.S. House (Rep - Dem)",
        "house26_g_margin",
        "blue_gold_red_9",
    ),
    (
        "2026 REP Primary Senate (Barr - Cameron)",
        "sen26_p_barr_margin",
        "purple_gold_orange_9",
    ),
    (
        "2026 DEM Primary Senate (Booker - McGrath)",
        "sen26_p_booker_margin",
        "brown_gold_teal_9",
    ),
]

m = folium.Map(
    location=[37.75, -85.75],
    zoom_start=7,
    tiles=None,
    width="100%",
    height="66%",
    prefer_canvas=False,
    attribution_control=False,
)

for layer_name, col, cmap_name in layers:
  bcm.LinearColormap(
      colors=PALETTES[cmap_name], vmin=-85, vmax=85, caption=col
  ).add_to(m)

interaction_layer = folium.GeoJson(
    vtd_slim,
    name="Precinct Choropleth",
    control=False,
    style_function=lambda _: {
        "fillColor": "#e2e8f0",
        "color": "#334155",
        "weight": 0.22,
        "fillOpacity": 0.90,
    },
)
interaction_layer.add_to(m)

county_borders = folium.GeoJson(
    counties[["geometry"]],
    name="County Borders",
    overlay=True,
    control=True,
    interactive=False,
    style_function=lambda _: {
        "fillColor": "transparent",
        "color": "#0f172a",
        "weight": 0.95,
        "fillOpacity": 0,
    },
)
county_borders.add_to(m)

folium.LayerControl(collapsed=False).add_to(m)

map_var = m.get_name()
layer_var = interaction_layer.get_name()
layer_names_js = "[" + ", ".join(f'"{name}"' for name, _, _ in layers) + "]"
county_options_html = "\n".join(
    f'<option value="{c.title()}">'
    for c in sorted(vtd_slim["CountyName"].dropna().unique())
    if c.strip()
)

panel_html = f"""
<style>
  html, body {{
    height: 100%;
    margin: 0;
    padding: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #f8f9fa;
    overflow: hidden;
  }}
  .leaflet-container {{
    background: #cbd5e1 !important;
  }}
  #top-nav-pill {{
    background: #ffffff;
    padding: 7px 12px;
    border-radius: 5px;
    box-shadow: 0 1px 5px rgba(0,0,0,0.35);
    font-size: 12.5px;
    font-weight: 600;
    width: 265px;
    box-sizing: border-box;
    margin-top: 8px;
    pointer-events: auto;
  }}
  #county-zoom-box {{
    background: #ffffff;
    padding: 10px 12px;
    border-radius: 5px;
    box-shadow: 0 1px 5px rgba(0,0,0,0.35);
    width: 265px;
    box-sizing: border-box;
    margin-top: 8px;
    pointer-events: auto;
  }}
  #county-zoom-box label {{
    display: block;
    font-size: 12px;
    font-weight: 700;
    color: #334155;
    margin-bottom: 5px;
  }}
  #county-zoom-input {{
    width: 100%;
    padding: 6px 8px;
    font-size: 13px;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    box-sizing: border-box;
  }}
  #hover-race-card {{
    background: rgba(255, 255, 255, 0.96);
    padding: 10px 13px;
    border-radius: 6px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.28);
    border-left: 4px solid #2563eb;
    width: 295px;
    box-sizing: border-box;
    margin-bottom: 6px;
    font-size: 12.5px;
    color: #0f172a;
    pointer-events: none;
  }}
  #hover-race-card .hc-title {{
    font-weight: 700;
    font-size: 13px;
    margin-bottom: 3px;
    color: #0f172a;
  }}
  #hover-race-card .hc-race {{
    font-size: 11px;
    font-weight: 600;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.3px;
    margin-bottom: 6px;
  }}
  #hover-race-card .hc-missing {{
    background: #fef2f2;
    color: #991b1b;
    border: 1px solid #fecaca;
    padding: 5px 8px;
    border-radius: 4px;
    font-weight: 600;
    font-size: 12px;
  }}
  #hover-race-card .hc-row {{
    display: flex;
    justify-content: space-between;
    margin-bottom: 2px;
    font-variant-numeric: tabular-nums;
  }}
  #precinct-dashboard {{
    height: 34%;
    box-sizing: border-box;
    padding: 10px 20px;
    background: #ffffff;
    border-top: 2px solid #cbd5e1;
    overflow-y: auto;
    overflow-x: auto;
  }}
  #precinct-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  #precinct-title {{
    font-size: 17px;
    font-weight: 700;
    color: #0f172a;
    margin: 0;
  }}
  #precinct-controls {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  #precinct-hint {{
    font-size: 12.5px;
    color: #64748b;
    margin-right: 4px;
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
  .guide-btn {{
    background: #dbeafe;
    color: #1e40af;
  }}
  .guide-btn:hover {{
    background: #bfdbfe;
  }}
  #column-guide-drawer {{
    max-height: 0;
    overflow: hidden;
    transition: max-height 0.28s ease-out, padding 0.28s ease-out, margin 0.28s ease-out;
    background: #f8fafc;
    border-left: 3px solid #2563eb;
    border-radius: 4px;
    font-size: 12px;
    color: #334155;
    padding: 0 12px;
    margin-bottom: 0;
  }}
  #column-guide-drawer.open {{
    max-height: 220px;
    padding: 9px 12px;
    margin-bottom: 9px;
    border: 1px solid #cbd5e1;
    border-left: 3px solid #2563eb;
  }}
  .guide-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 6px 18px;
  }}
  table.ky-prec-stats {{
    width: 100%;
    border-collapse: collapse;
    font-size: 12.5px;
    white-space: nowrap;
  }}
  table.ky-prec-stats th {{
    background: #f1f5f9;
    color: #334155;
    text-align: left;
    padding: 6px 8px;
    border-bottom: 2px solid #cbd5e1;
    font-weight: 600;
  }}
  table.ky-prec-stats td {{
    padding: 6px 8px;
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
</style>

<div id="top-nav-pill" class="leaflet-control">
  <a id="county-view-link" href="#" style="color:#2563eb; text-decoration:none; margin-right:10px;">&larr; County View (120 Counties)</a>
  <span style="color:#64748b;">|</span>
  <span style="color:#0f172a; margin-left:10px;">Precinct View (3,194 VTDs)</span>
</div>

<div id="race-radio-box" class="leaflet-control" style="background:#fff; padding:8px 12px; border-radius:5px; box-shadow:0 1px 5px rgba(0,0,0,0.35); width:265px; box-sizing:border-box; margin-bottom:6px; font-size:12.5px;">
  <label style="display:block; padding:2px 0; cursor:pointer;"><input type="radio" name="ky_race_layer" value="0" checked> 2026 General U.S. Senate (Barr - Booker)</label>
  <label style="display:block; padding:2px 0; cursor:pointer;"><input type="radio" name="ky_race_layer" value="1"> 2026 General U.S. House (Rep - Dem)</label>
  <label style="display:block; padding:2px 0; cursor:pointer;"><input type="radio" name="ky_race_layer" value="2"> 2026 REP Primary Senate (Barr - Cameron)</label>
  <label style="display:block; padding:2px 0; cursor:pointer;"><input type="radio" name="ky_race_layer" value="3"> 2026 DEM Primary Senate (Booker - McGrath)</label>
</div>


<div id="county-zoom-box" class="leaflet-control">
  <label for="county-zoom-input">Zoom to County:</label>
  <input id="county-zoom-input" list="ky-county-zoom-list" placeholder="Type county (e.g. Jefferson, Fayette)..." autocomplete="off" />
  <datalist id="ky-county-zoom-list">
    {county_options_html}
  </datalist>
</div>

<div id="hover-race-card" class="leaflet-control">
  <div class="hc-title">Hover over a precinct</div>
  <div id="hc-active-race" class="hc-race">2026 General U.S. Senate (Barr - Booker)</div>
  <div id="hc-body">
    <span style="color:#64748b;">Move cursor over any VTD polygon to see exact vote counts and percentages for the selected race.</span>
  </div>
</div>

<div id="precinct-dashboard">
  <div id="precinct-header">
    <h2 id="precinct-title">2026 Precinct Comparison Table (0 of 3 Pinned)</h2>
    <div id="precinct-controls">
      <span id="precinct-hint">Hover any VTD to preview &bull; Click to pin up to 3 precincts</span>
      <button id="toggle-guide-btn" class="ui-btn guide-btn" type="button">Column Guide &#9662;</button>
      <button id="reset-zoom-btn" class="ui-btn" type="button">Reset Statewide Zoom</button>
      <button id="clear-pins-btn" class="ui-btn" type="button">Clear Pinned</button>
    </div>
  </div>

  <div id="column-guide-drawer">
    <div class="guide-grid">
      <div><strong>County &amp; Precinct [CD]:</strong> County name, SBE VTD code (e.g. A101), precinct name, and U.S. House district (KY-01 to KY-06).</div>
      <div><strong>Source (G / P):</strong> Indicates whether 2026 General (G) and 2026 Primary (P) figures come from true precinct splits (<em>Prec</em>) or lack precinct breakdowns (<em>No Data</em>, hatched gray/red).</div>
      <div><strong>2026 Sen Margin:</strong> Nov 3, 2026 General U.S. Senate margin (<em>Andy Barr R &minus; Charles Booker D</em>) as % of total Senate votes. Gold (&approx;0%) = toss-up.</div>
      <div><strong>Barr (R) / Booker (D):</strong> Certified precinct vote totals for Andy Barr (R) and Charles Booker (D) in the 2026 General Election.</div>
      <div><strong>2026 House Margin:</strong> Nov 3, 2026 General U.S. House margin (<em>Rep &minus; Dem</em>) as % of total House votes in that precinct.</div>
      <div><strong>REP Primary (Barr&minus;Cam):</strong> May 19, 2026 Republican Primary U.S. Senate margin (<em>Andy Barr &minus; Daniel Cameron</em>) and raw vote counts.</div>
      <div><strong>DEM Primary (Booker&minus;McG):</strong> May 19, 2026 Democratic Primary U.S. Senate margin (<em>Charles Booker &minus; Amy McGrath</em>) and raw vote counts.</div>
    </div>
  </div>

  <table class="ky-prec-stats">
    <thead>
      <tr>
        <th>County &amp; Precinct [CD]</th>
        <th>Source (G / P)</th>
        <th>2026 Sen Margin</th>
        <th>Barr (R)</th>
        <th>Booker (D)</th>
        <th>2026 House Margin</th>
        <th>REP Primary (Barr&minus;Cam)</th>
        <th>Barr / Cameron</th>
        <th>DEM Primary (Booker&minus;McG)</th>
        <th>Booker / McGrath</th>
      </tr>
    </thead>
    <tbody id="ky-prec-body">
      <tr class="hover-preview">
        <td colspan="10">Hover over any precinct polygon on the map to preview its 2026 General and Primary results...</td>
      </tr>
    </tbody>
  </table>
</div>

<script>
document.addEventListener("DOMContentLoaded", function() {{
  // 1. Build KY SBE attribution URL safely via string concatenation
  const sbeUrl = "https" + "://" + "elect.ky.gov" + "/results/Pages/default.aspx";
  L.control.attribution({{ position: "bottomright", prefix: false }})
    .addAttribution('Data: <a href="' + sbeUrl + '" target="_blank" rel="noopener">Kentucky State Board of Elections</a>')
    .addTo({map_var});

  // 2. Build County View link safely so it works both locally (file://) and on GitHub Pages
  const countyLink = document.getElementById("county-view-link");
  if (countyLink) {{
    if (window.location.protocol === "file:") {{
      countyLink.href = window.location.href.includes("/docs/")
        ? "index.html"
        : "ky_interactive_explorer.html";
    }} else {{
      countyLink.href = "index.html";
    }}
  }}

  // 3. Sliding Column Guide toggle
  const guideBtn = document.getElementById("toggle-guide-btn");
  const guideDrawer = document.getElementById("column-guide-drawer");
  if (guideBtn && guideDrawer) {{
    guideBtn.addEventListener("click", function() {{
      const isOpen = guideDrawer.classList.toggle("open");
      guideBtn.innerHTML = isOpen ? "Column Guide &#9652;" : "Column Guide &#9662;";
    }});
  }}

  const topRightCorner = document.querySelector(".leaflet-top.leaflet-right");
  const bottomLeftCorner = document.querySelector(".leaflet-bottom.leaflet-left");
  const bottomRightCorner = document.querySelector(".leaflet-bottom.leaflet-right");
  const zoomBox = document.getElementById("county-zoom-box");
  const hoverCard = document.getElementById("hover-race-card");

  const layerNames = {layer_names_js};
  let activeLayerIdx = 0;

  const legendControl = document.querySelector("#legend.leaflet-control") || document.querySelector(".legend.leaflet-control");
  if (legendControl && bottomLeftCorner) {{
    bottomLeftCorner.appendChild(legendControl);
  }}

  const svgLegends = legendControl
    ? Array.from(legendControl.querySelectorAll("svg"))
    : Array.from(document.querySelectorAll(".leaflet-control svg"));

  const navPill = document.getElementById("top-nav-pill");
  if (topRightCorner && navPill) {{
    topRightCorner.appendChild(navPill);
    L.DomEvent.disableClickPropagation(navPill);
  }}
  if (topRightCorner && zoomBox) {{
    topRightCorner.appendChild(zoomBox);
    L.DomEvent.disableClickPropagation(zoomBox);
    L.DomEvent.disableScrollPropagation(zoomBox);
  }}

  if (bottomRightCorner && hoverCard) {{
    bottomRightCorner.appendChild(hoverCard);
  }}

  // Move any Folium-generated "No Precinct Data" legend out of bottom-right into bottom-left
  function relocateMissingLegends() {{
    if (!bottomRightCorner) return;
    let keptOne = false;
    Array.from(bottomRightCorner.children).forEach(el => {{
      if (el.id === "hover-race-card" || el.classList.contains("leaflet-control-attribution")) return;
      if (!keptOne && bottomLeftCorner) {{
        el.style.marginBottom = "4px";
        bottomLeftCorner.insertBefore(el, bottomLeftCorner.firstChild);
        keptOne = true;
      }} else {{
        el.remove();
      }}
    }});
  }}
  setTimeout(relocateMissingLegends, 120);
  {map_var}.on("baselayerchange", function() {{ setTimeout(relocateMissingLegends, 100); }});

  // 4. Inject SVG pattern (#e2e8f0 gray fill + #fca5a5 light-red 45-degree diagonal slash) for missing precinct data
  const svgNs = "http" + "://www.w3.org/2000/svg";
  function applyDiagonalHatchToMissing() {{
    const mapSvgs = document.querySelectorAll(".leaflet-overlay-pane svg");
    mapSvgs.forEach(svg => {{
      let defs = svg.querySelector("defs");
      if (!defs) {{
        defs = document.createElementNS(svgNs, "defs");
        svg.insertBefore(defs, svg.firstChild);
      }}
      if (!svg.querySelector("#no-precinct-hatch")) {{
        const pat = document.createElementNS(svgNs, "pattern");
        pat.setAttribute("id", "no-precinct-hatch");
        pat.setAttribute("width", "8");
        pat.setAttribute("height", "8");
        pat.setAttribute("patternTransform", "rotate(45 0 0)");
        pat.setAttribute("patternUnits", "userSpaceOnUse");

        const bg = document.createElementNS(svgNs, "rect");
        bg.setAttribute("width", "8");
        bg.setAttribute("height", "8");
        bg.setAttribute("fill", "#e2e8f0");

        const line = document.createElementNS(svgNs, "line");
        line.setAttribute("x1", "0");
        line.setAttribute("y1", "0");
        line.setAttribute("x2", "0");
        line.setAttribute("y2", "8");
        line.setAttribute("stroke", "#fca5a5");
        line.setAttribute("stroke-width", "2.2");

        pat.appendChild(bg);
        pat.appendChild(line);
        defs.appendChild(pat);
      }}
    }});

    document.querySelectorAll(".leaflet-overlay-pane path").forEach(pathEl => {{
      const fillVal = (pathEl.getAttribute("fill") || "").toLowerCase();
      if (fillVal === "#e2e8f0" || fillVal === "rgb(226, 232, 240)") {{
        pathEl.setAttribute("fill", "url(#no-precinct-hatch)");
        pathEl.setAttribute("fill-opacity", "0.95");
      }}
    }});
  }}

  function showOnlyLegend(activeIdx) {{
    svgLegends.forEach((svgEl, idx) => {{
      svgEl.style.display = (idx === activeIdx) ? "block" : "none";
    }});
  }}

  const pinColors = ["#000000", "#059669", "#7c3aed"];
  let pinnedLayers = [];
  let hoverLayer = null;
  const layerById = {{}};
  const boundsByCounty = {{}};

  const JS_PALETTES = [
    ["#0f172a","#1e3a8a","#2563eb","#60a5fa","#facc15","#fb923c","#dc2626","#991b1b","#450a0a"],
    ["#0f172a","#1e3a8a","#2563eb","#60a5fa","#facc15","#fb923c","#dc2626","#991b1b","#450a0a"],
    ["#2e1065","#5b21b6","#7c3aed","#c4b5fd","#fde047","#fdba74","#ea580c","#9a3412","#431407"],
    ["#451a03","#92400e","#d97706","#fcd34d","#fef9c3","#5eead4","#0d9488","#115e59","#042f2e"]
  ];

  function interpHex(c1, c2, t) {{
    const r1 = parseInt(c1.slice(1,3), 16), g1 = parseInt(c1.slice(3,5), 16), b1 = parseInt(c1.slice(5,7), 16);
    const r2 = parseInt(c2.slice(1,3), 16), g2 = parseInt(c2.slice(3,5), 16), b2 = parseInt(c2.slice(5,7), 16);
    const r = Math.round(r1 + (r2 - r1) * t).toString(16).padStart(2, "0");
    const g = Math.round(g1 + (g2 - g1) * t).toString(16).padStart(2, "0");
    const b = Math.round(b1 + (b2 - b1) * t).toString(16).padStart(2, "0");
    return "#" + r + g + b;
  }}

  function getFillForMargin(val, idx) {{
    if (val === null || val === undefined || isNaN(val)) return "#e2e8f0";
    const clamped = Math.max(-85, Math.min(85, Number(val)));
    const scaled = ((clamped + 85) / 170) * 8;
    const lo = Math.floor(scaled);
    const hi = Math.min(8, lo + 1);
    return interpHex(JS_PALETTES[idx][lo], JS_PALETTES[idx][hi], scaled - lo);
  }}

  function getLayerVal(p, idx) {{
    if (idx === 0) return p.has_sen_g ? p.sen26_g_margin : null;
    if (idx === 1) return p.has_house_g ? p.house26_g_margin : null;
    if (idx === 2) return p.has_sen_p_rep ? p.sen26_p_barr_margin : null;
    return p.has_sen_p_dem ? p.sen26_p_booker_margin : null;
  }}

  function recolorAllPolygons() {{
    {layer_var}.eachLayer(function(lyr) {{
      const p = lyr.feature.properties;
      const pinIdx = pinnedLayers.indexOf(lyr);
      const fill = getFillForMargin(getLayerVal(p, activeLayerIdx), activeLayerIdx);
      if (pinIdx !== -1) {{
        lyr.setStyle({{ fillColor: fill, color: pinColors[pinIdx], weight: 3.5, fillOpacity: 0.90 }});
      }} else if (lyr === hoverLayer) {{
        lyr.setStyle({{ fillColor: fill, color: "#0f172a", weight: 2, fillOpacity: 0.95 }});
      }} else {{
        lyr.setStyle({{ fillColor: fill, color: "#334155", weight: 0.22, fillOpacity: 0.90 }});
      }}
    }});
    setTimeout(applyDiagonalHatchToMissing, 40);
  }}

  function switchRaceLayer(idx) {{
    activeLayerIdx = Number(idx);
    showOnlyLegend(activeLayerIdx);
    recolorAllPolygons();
    {layer_var}.bringToFront();
    pinnedLayers.forEach(lyr => lyr.bringToFront());
    const raceTitle = document.getElementById("hc-active-race");
    if (raceTitle && layerNames[activeLayerIdx]) {{
      raceTitle.textContent = layerNames[activeLayerIdx];
    }}
    updateHoverCard(hoverLayer ? hoverLayer.feature.properties : null);
  }}

  document.querySelectorAll("input[name='ky_race_layer']").forEach((radio, rIdx) => {{
    radio.addEventListener("change", function() {{
      const val = (this.value !== "" && !isNaN(Number(this.value))) ? Number(this.value) : rIdx;
      switchRaceLayer(val);
    }});
  }});

  document.querySelectorAll(".leaflet-control-layers-base input[type='radio']").forEach((radio, rIdx) => {{
    radio.addEventListener("change", function() {{
      switchRaceLayer(rIdx);
    }});
  }});

  showOnlyLegend(0);
  recolorAllPolygons();

  {map_var}.on("baselayerchange", function(e) {{
    const n = e.name || "";
    let idx = 0;
    if (n.includes("House")) idx = 1;
    else if (n.includes("REP Primary")) idx = 2;
    else if (n.includes("DEM Primary")) idx = 3;
    activeLayerIdx = idx;
    showOnlyLegend(idx);
    recolorAllPolygons();
    document.getElementById("hc-active-race").textContent = n;
    setTimeout(applyDiagonalHatchToMissing, 80);
    {layer_var}.bringToFront();
    pinnedLayers.forEach(lyr => lyr.bringToFront());
    updateHoverCard(hoverLayer ? hoverLayer.feature.properties : null);
  }});

  {map_var}.on("zoomend moveend", function() {{
    setTimeout(applyDiagonalHatchToMissing, 50);
  }});



  function fmtSigned(val) {{
    if (val === null || val === undefined || isNaN(val)) return "&mdash;";
    const num = Number(val).toFixed(2);
    return (Number(val) > 0 ? "+" : "") + num + "%";
  }}

  function updateHoverCard(p) {{
    const titleEl = hoverCard.querySelector(".hc-title");
    const bodyEl = document.getElementById("hc-body");
    if (!p) {{
      titleEl.textContent = "Hover over a precinct";
      bodyEl.innerHTML = `<span style="color:#64748b;">Move cursor over any VTD polygon to see exact vote counts and percentages for the selected race.</span>`;
      return;
    }}
    const cdTag = p.CD_Label ? ` [${{p.CD_Label}}]` : "";
    titleEl.textContent = p.PrecinctNa
      ? `${{p.CountyName}} &mdash; ${{p.PrecinctCo}} (${{p.PrecinctNa}})${{cdTag}}`
      : `${{p.CountyName}} &mdash; ${{p.PrecinctCo}}${{cdTag}}`;

    if (activeLayerIdx === 0) {{
      if (!p.has_sen_g) {{
        bodyEl.innerHTML = `<div class="hc-missing">No precinct-level data reported for 2026 General U.S. Senate in ${{p.CountyName}} County.</div>`;
        return;
      }}
      const rep = Number(p.sen26_g_rep || 0);
      const dem = Number(p.sen26_g_dem || 0);
      const tot = Number(p.sen26_g_tot || (rep + dem));
      const repPct = tot > 0 ? (rep / tot * 100).toFixed(1) : "0.0";
      const demPct = tot > 0 ? (dem / tot * 100).toFixed(1) : "0.0";
      bodyEl.innerHTML = `<div class="hc-row"><span>Andy Barr (R):</span><strong>${{rep.toLocaleString()}} (${{repPct}}%)</strong></div><div class="hc-row"><span>Charles Booker (D):</span><strong>${{dem.toLocaleString()}} (${{demPct}}%)</strong></div><div class="hc-row" style="border-top:1px solid #e2e8f0; margin-top:4px; padding-top:4px;"><span>Margin (R &minus; D):</span><strong>${{fmtSigned(p.sen26_g_margin)}}</strong></div>`;
    }} else if (activeLayerIdx === 1) {{
      if (!p.has_house_g) {{
        bodyEl.innerHTML = `<div class="hc-missing">No precinct-level data reported for 2026 General U.S. House in ${{p.CountyName}} County.</div>`;
        return;
      }}
      const rep = Number(p.house26_g_rep || 0);
      const dem = Number(p.house26_g_dem || 0);
      const tot = Number(p.house26_g_tot || (rep + dem));
      const repPct = tot > 0 ? (rep / tot * 100).toFixed(1) : "0.0";
      const demPct = tot > 0 ? (dem / tot * 100).toFixed(1) : "0.0";
      bodyEl.innerHTML = `<div class="hc-row"><span>U.S. House (R):</span><strong>${{rep.toLocaleString()}} (${{repPct}}%)</strong></div><div class="hc-row"><span>U.S. House (D):</span><strong>${{dem.toLocaleString()}} (${{demPct}}%)</strong></div><div class="hc-row" style="border-top:1px solid #e2e8f0; margin-top:4px; padding-top:4px;"><span>Margin (R &minus; D):</span><strong>${{fmtSigned(p.house26_g_margin)}}</strong></div>`;
    }} else if (activeLayerIdx === 2) {{
      if (!p.has_sen_p_rep) {{
        bodyEl.innerHTML = `<div class="hc-missing">No precinct-level data reported for 2026 REP Primary Senate in ${{p.CountyName}} County.</div>`;
        return;
      }}
      const barr = Number(p.sen26_p_barr || 0);
      const cam = Number(p.sen26_p_cameron || 0);
      const tot = Number(p.sen26_p_rep_tot || (barr + cam));
      const barrPct = tot > 0 ? (barr / tot * 100).toFixed(1) : "0.0";
      const camPct = tot > 0 ? (cam / tot * 100).toFixed(1) : "0.0";
      bodyEl.innerHTML = `<div class="hc-row"><span>Andy Barr:</span><strong>${{barr.toLocaleString()}} (${{barrPct}}%)</strong></div><div class="hc-row"><span>Daniel Cameron:</span><strong>${{cam.toLocaleString()}} (${{camPct}}%)</strong></div><div class="hc-row" style="border-top:1px solid #e2e8f0; margin-top:4px; padding-top:4px;"><span>Margin (Barr &minus; Cam):</span><strong>${{fmtSigned(p.sen26_p_barr_margin)}}</strong></div>`;
    }} else {{
      if (!p.has_sen_p_dem) {{
        bodyEl.innerHTML = `<div class="hc-missing">No precinct-level data reported for 2026 DEM Primary Senate in ${{p.CountyName}} County.</div>`;
        return;
      }}
      const booker = Number(p.sen26_p_booker || 0);
      const mcg = Number(p.sen26_p_mcgrath || 0);
      const tot = Number(p.sen26_p_dem_tot || (booker + mcg));
      const bookerPct = tot > 0 ? (booker / tot * 100).toFixed(1) : "0.0";
      const mcgPct = tot > 0 ? (mcg / tot * 100).toFixed(1) : "0.0";
      bodyEl.innerHTML = `<div class="hc-row"><span>Charles Booker:</span><strong>${{booker.toLocaleString()}} (${{bookerPct}}%)</strong></div><div class="hc-row"><span>Amy McGrath:</span><strong>${{mcg.toLocaleString()}} (${{mcgPct}}%)</strong></div><div class="hc-row" style="border-top:1px solid #e2e8f0; margin-top:4px; padding-top:4px;"><span>Margin (Booker &minus; McG):</span><strong>${{fmtSigned(p.sen26_p_booker_margin)}}</strong></div>`;
    }}
  }}

  function buildRowHtml(p, slotIdx, isPreview) {{
    const badge = isPreview
      ? `<span style="color:#64748b;">(Hover) </span>`
      : `<span class="pin-badge" style="background:${{pinColors[slotIdx]}};"></span>`;
    const removeBtn = isPreview
      ? ""
      : `<button class="unpin-btn" onclick="window.unpinPrecinct('${{p.PrecinctID}}')" title="Remove">&#10005;</button>`;
    const cdTag = p.CD_Label ? ` [${{p.CD_Label}}]` : "";
    const precLabel = p.PrecinctNa
      ? `${{p.CountyName}} &mdash; ${{p.PrecinctCo}} (${{p.PrecinctNa}})${{cdTag}}`
      : `${{p.CountyName}} &mdash; ${{p.PrecinctCo}}${{cdTag}}`;
    const srcLabel = `${{p.has_sen_g ? "Prec" : "No Data"}} / ${{(p.has_sen_p_rep || p.has_sen_p_dem) ? "Prec" : "No Data"}}`;

    const senRepStr = p.has_sen_g ? Number(p.sen26_g_rep || 0).toLocaleString() : "&mdash;";
    const senDemStr = p.has_sen_g ? Number(p.sen26_g_dem || 0).toLocaleString() : "&mdash;";
    const primRepStr = p.has_sen_p_rep
      ? `${{Number(p.sen26_p_barr || 0).toLocaleString()}} / ${{Number(p.sen26_p_cameron || 0).toLocaleString()}}`
      : "&mdash;";
    const primDemStr = p.has_sen_p_dem
      ? `${{Number(p.sen26_p_booker || 0).toLocaleString()}} / ${{Number(p.sen26_p_mcgrath || 0).toLocaleString()}}`
      : "&mdash;";

    return `
      <tr class="${{isPreview ? "hover-preview" : ""}}">
        <td>${{badge}}<strong>${{precLabel}}</strong>${{removeBtn}}</td>
        <td>${{srcLabel}}</td>
        <td><strong>${{fmtSigned(p.sen26_g_margin)}}</strong></td>
        <td>${{senRepStr}}</td>
        <td>${{senDemStr}}</td>
        <td>${{fmtSigned(p.house26_g_margin)}}</td>
        <td><strong>${{fmtSigned(p.sen26_p_barr_margin)}}</strong></td>
        <td>${{primRepStr}}</td>
        <td><strong>${{fmtSigned(p.sen26_p_booker_margin)}}</strong></td>
        <td>${{primDemStr}}</td>
      </tr>
    `;
  }}

  function refreshTable() {{
    pinnedLayers.forEach((lyr, idx) => {{
      recolorAllPolygons();
      lyr.bringToFront();
    }});
    document.getElementById("precinct-title").textContent =
      `2026 Precinct Comparison Table (${{pinnedLayers.length}} of 3 Pinned)`;

    const tbody = document.getElementById("ky-prec-body");
    let html = pinnedLayers
      .map((lyr, idx) => buildRowHtml(lyr.feature.properties, idx, false))
      .join("");

    if (hoverLayer && !pinnedLayers.includes(hoverLayer) && pinnedLayers.length < 3) {{
      html += buildRowHtml(hoverLayer.feature.properties, -1, true);
    }} else if (pinnedLayers.length === 0 && !hoverLayer) {{
      html = `<tr class="hover-preview"><td colspan="10">Hover over any precinct polygon on the map to preview its 2026 General and Primary results...</td></tr>`;
    }}
    tbody.innerHTML = html;
  }}

  function togglePin(target) {{
    const idx = pinnedLayers.indexOf(target);
    if (idx !== -1) {{
      pinnedLayers.splice(idx, 1);
      recolorAllPolygons();
    }} else {{
      if (pinnedLayers.length >= 3) {{
        const oldest = pinnedLayers.shift();
        recolorAllPolygons();
      }}
      pinnedLayers.push(target);
    }}
    refreshTable();
  }}

  window.unpinPrecinct = function(pid) {{
    const target = layerById[pid];
    if (target) {{
      const idx = pinnedLayers.indexOf(target);
      if (idx !== -1) {{
        pinnedLayers.splice(idx, 1);
        recolorAllPolygons();
        refreshTable();
      }}
    }}
  }};

  document.getElementById("clear-pins-btn").addEventListener("click", function() {{
    pinnedLayers.forEach(lyr => recolorAllPolygons());
    pinnedLayers = [];
    refreshTable();
  }});

  document.getElementById("reset-zoom-btn").addEventListener("click", function() {{
    {map_var}.setView([37.75, -85.75], 7);
  }});

  {layer_var}.eachLayer(function(layer) {{
    const p = layer.feature.properties;
    layerById[p.PrecinctID] = layer;
    const coKey = (p.County_Upper || "").toUpperCase();
    if (coKey) {{
      if (!boundsByCounty[coKey]) {{
        boundsByCounty[coKey] = L.latLngBounds(layer.getBounds());
      }} else {{
        boundsByCounty[coKey].extend(layer.getBounds());
      }}
    }}

    layer.on("mouseover", function(e) {{
      hoverLayer = e.target;
      if (!pinnedLayers.includes(hoverLayer)) {{
        recolorAllPolygons();
        hoverLayer.bringToFront();
        pinnedLayers.forEach(lyr => lyr.bringToFront());
      }}
      updateHoverCard(hoverLayer.feature.properties);
      refreshTable();
    }});

    layer.on("mouseout", function(e) {{
      if (hoverLayer === e.target) hoverLayer = null;
      if (!pinnedLayers.includes(e.target)) recolorAllPolygons();
      updateHoverCard(null);
      refreshTable();
    }});

    layer.on("click", function(e) {{
      togglePin(e.target);
    }});
  }});

  const zoomInput = document.getElementById("county-zoom-input");
  zoomInput.addEventListener("change", function() {{
    const val = zoomInput.value.trim().toUpperCase();
    if (boundsByCounty[val]) {{
      {map_var}.fitBounds(boundsByCounty[val], {{ padding: [20, 20] }});
      zoomInput.value = "";
    }}
  }});
}});
</script>
"""

m.get_root().html.add_child(branca.element.Element(panel_html))
os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
m.save(OUT_HTML)
print(f"Saved upgraded interactive precinct explorer -> {{OUT_HTML}}")
