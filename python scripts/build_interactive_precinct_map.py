#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  9 17:57:33 2026

@author: linuxlaptop
"""

import os
import branca.element
import folium
import geopandas as gpd
import matplotlib
import matplotlib.colors as mcolors

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)

VTD_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_2026_precincts_merged_3089.parquet"
)
COUNTY_PARQUET = os.path.join(
    BASE_DIR, "shapefiles", "ky_counties_500k_3089.parquet"
)
OUT_HTML = os.path.join(BASE_DIR, "maps", "ky_2026_precinct_explorer.html")

# 1. Load VTD GeoParquet in EPSG:3089, simplify slightly for snappy browser performance, then reproject to WGS84
vtd = gpd.read_parquet(VTD_PARQUET)
vtd["geometry"] = vtd["geometry"].simplify(
    tolerance=250, preserve_topology=True
)
vtd = vtd.to_crs(epsg=4326)

counties = gpd.read_parquet(COUNTY_PARQUET)
counties["geometry"] = counties["geometry"].simplify(
    tolerance=250, preserve_topology=True
)
counties = counties.to_crs(epsg=4326)

# Flag whether each polygon uses true precinct data vs. countywide fallback
vtd["data_source_g"] = vtd["sen26_g_tot"].fillna(0).gt(0).map(
    {True: "Precinct", False: "County Fallback"}
)
vtd["data_source_p"] = (
    (vtd["sen26_p_rep_tot"].fillna(0) + vtd["sen26_p_dem_tot"].fillna(0))
    .gt(0)
    .map({True: "Precinct", False: "County Fallback"})
)
vtd["PrecinctNa"] = vtd["PrecinctNa"].fillna("").astype(str)
vtd["PrecinctCo"] = vtd["PrecinctCo"].fillna("").astype(str)
vtd["CountyName"] = vtd["CountyName"].fillna("").astype(str)

keep_cols = [
    "PrecinctID",
    "CountyName",
    "County_Upper",
    "PrecinctCo",
    "PrecinctNa",
    "data_source_g",
    "data_source_p",
    "sen26_g_dem",
    "sen26_g_rep",
    "sen26_g_tot",
    "sen26_g_margin_filled",
    "house26_g_dem",
    "house26_g_rep",
    "house26_g_tot",
    "house26_g_margin_filled",
    "sen26_p_barr",
    "sen26_p_cameron",
    "sen26_p_rep_tot",
    "sen26_p_barr_margin_filled",
    "sen26_p_booker",
    "sen26_p_mcgrath",
    "sen26_p_dem_tot",
    "sen26_p_booker_margin_filled",
    "geometry",
]
vtd_slim = vtd[keep_cols].copy()

# 2. Initialize Leaflet canvas
m = folium.Map(
    location=[37.75, -85.75],
    zoom_start=7,
    tiles=None,
    width="100%",
    height="66%",
    prefer_canvas=True,
    attribution_control=False,
)


for _name, _cols in [
    ("blue_gold_red", ["#1e3a8a", "#2563eb", "#facc15", "#dc2626", "#7f1d1d"]),
    ("purple_gold_orange", ["#4c1d95", "#7c3aed", "#fde047", "#ea580c", "#7c2d12"]),
    ("brown_gold_teal", ["#78350f", "#d97706", "#fef08a", "#0d9488", "#115e59"]),
]:
  matplotlib.colormaps.register(
      mcolors.LinearSegmentedColormap.from_list(_name, _cols, N=256),
      force=True,
  )
cmap_gen_tricolor = "blue_gold_red"
cmap_prim_rep = "purple_gold_orange"
cmap_prim_dem = "brown_gold_teal"

layers = [
    (
        "2026 General U.S. Senate (Barr - Booker)",
        "sen26_g_margin_filled",
        cmap_gen_tricolor,
        True,
    ),
    (
        "2026 General U.S. House (Rep - Dem)",
        "house26_g_margin_filled",
        cmap_gen_tricolor,
        False,
    ),
    (
        "2026 REP Primary Senate (Barr - Cameron)",
        "sen26_p_barr_margin_filled",
        cmap_prim_rep,
        False,
    ),
    (
        "2026 DEM Primary Senate (Booker - McGrath)",
        "sen26_p_booker_margin_filled",
        cmap_prim_dem,
        False,
    ),
]

for layer_name, col, cmap, show_default in layers:
  vtd_slim[[col, "geometry"]].explore(
      m=m,
      column=col,
      name=layer_name,
      cmap=cmap,
      vmin=-55,
      vmax=55,
      overlay=False,
      tooltip=False,
      popup=False,
      style_kwds={"color": "#475569", "weight": 0.25, "fillOpacity": 0.85},
      show=show_default,
  )

# Subtle county boundary overlay for geographic orientation
county_borders = folium.GeoJson(
    counties[["geometry"]],
    name="County Borders",
    overlay=True,
    control=True,
    interactive=False,
    style_function=lambda _: {
        "fillColor": "transparent",
        "color": "#1e293b",
        "weight": 0.9,
        "fillOpacity": 0,
    },
)
county_borders.add_to(m)

# Transparent precinct interaction layer
interaction_layer = folium.GeoJson(
    vtd_slim,
    name="Precinct Selector",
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

# 3. Custom UI: County quick-zoom, exclusive legend sync, and 3-precinct comparison table
map_var = m.get_name()
layer_var = interaction_layer.get_name()
layer_names_js = (
    "[" + ", ".join(f'"{name}"' for name, _, _, _ in layers) + "]"
)
county_options_html = "\n".join(
    f'<option value="{c.title()}">'
    for c in sorted(vtd_slim["CountyName"].dropna().unique())
    if c.strip()
)

panel_html = f"""
<style>
  .leaflet-container {{ background: #cbd5e1 !important; }}
  html, body {{
    height: 100%;
    margin: 0;
    padding: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #f8f9fa;
    overflow: hidden;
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
    gap: 10px;
  }}
  #precinct-hint {{
    font-size: 12.5px;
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


<div style="position:fixed; top:12px; left:54px; z-index:1000; background:#ffffff; padding:6px 12px; border-radius:5px; box-shadow:0 1px 5px rgba(0,0,0,0.35); font-size:13px; font-weight:600;">
  <a href="index.html" style="color:#2563eb; text-decoration:none; margin-right:10px;">← County View (120 Counties)</a>
  <span style="color:#64748b;">|</span>
  <span style="color:#0f172a; margin-left:10px;">Precinct View (3,194 VTDs)</span>
</div>

<div id="county-zoom-box" class="leaflet-control">
  <label for="county-zoom-input">Zoom to County:</label>
  <input id="county-zoom-input" list="ky-county-zoom-list" placeholder="Type county (e.g. Jefferson, Daviess)..." autocomplete="off" />
  <datalist id="ky-county-zoom-list">
    {county_options_html}
  </datalist>
</div>

<div id="precinct-dashboard">
  <div id="precinct-header">
    <h2 id="precinct-title">2026 Precinct Comparison Table (0 of 3 Pinned)</h2>
    <div id="precinct-controls">
      <span id="precinct-hint">Hover any VTD to preview • Click to pin up to 3 precincts</span>
      <button id="reset-zoom-btn" class="ui-btn" type="button">Reset Statewide Zoom</button>
      <button id="clear-pins-btn" class="ui-btn" type="button">Clear Pinned</button>
    </div>
  </div>
  <table class="ky-prec-stats">
    <thead>
      <tr>
        <th>County &amp; Precinct</th>
        <th>Source (G / P)</th>
        <th>2026 Sen Margin</th>
        <th>Barr (R)</th>
        <th>Booker (D)</th>
        <th>2026 House Margin</th>
        <th>REP Primary (Barr−Cam)</th>
        <th>Barr / Cameron</th>
        <th>DEM Primary (Booker−McG)</th>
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

  L.control.attribution({{ position: "bottomright", prefix: false }})
    .addAttribution('Data: <a href="' + "https://elect.ky.gov/results/Pages/default.aspx" + '" target="_blank" rel="noopener">Kentucky State Board of Elections</a>')
    .addTo({map_var});

  const topRightCorner = document.querySelector(".leaflet-top.leaflet-right");
  const bottomLeftCorner = document.querySelector(".leaflet-bottom.leaflet-left");
  const zoomBox = document.getElementById("county-zoom-box");

  const layerNames = {layer_names_js};
  const legendControl = document.querySelector("#legend.leaflet-control") || document.querySelector(".legend.leaflet-control");
  if (legendControl && bottomLeftCorner) {{
    bottomLeftCorner.appendChild(legendControl);
  }}

  const svgLegends = legendControl
    ? Array.from(legendControl.querySelectorAll("svg"))
    : Array.from(document.querySelectorAll(".leaflet-control svg"));

  if (topRightCorner && zoomBox) {{
    topRightCorner.appendChild(zoomBox);
    L.DomEvent.disableClickPropagation(zoomBox);
    L.DomEvent.disableScrollPropagation(zoomBox);
  }}

  function showOnlyLegend(activeIdx) {{
    svgLegends.forEach((svgEl, idx) => {{
      svgEl.style.display = (idx === activeIdx) ? "block" : "none";
    }});
  }}
  showOnlyLegend(0);

  {map_var}.on("baselayerchange", function(e) {{
    const idx = layerNames.indexOf(e.name);
    if (idx !== -1) showOnlyLegend(idx);
    {layer_var}.bringToFront();
    pinnedLayers.forEach(lyr => lyr.bringToFront());
  }});

  const pinColors = ["#000000", "#059669", "#7c3aed"];
  let pinnedLayers = [];
  let hoverLayer = null;
  const layerById = {{}};
  const boundsByCounty = {{}};

  const defaultStyle = {{
    fillColor: "transparent",
    color: "transparent",
    weight: 0,
    fillOpacity: 0
  }};
  const hoverStyle = {{
    color: "#0f172a",
    weight: 2,
    fillOpacity: 0.14
  }};
  function getPinnedStyle(slotIdx) {{
    return {{
      color: pinColors[slotIdx],
      weight: 3.5,
      fillOpacity: 0.08
    }};
  }}

  function fmtSigned(val) {{
    if (val === null || val === undefined || isNaN(val)) return "—";
    const num = Number(val).toFixed(2);
    return (Number(val) > 0 ? "+" : "") + num + "%";
  }}

  function buildRowHtml(p, slotIdx, isPreview) {{
    const badge = isPreview
      ? `<span style="color:#64748b;">(Hover) </span>`
      : `<span class="pin-badge" style="background:${{pinColors[slotIdx]}};"></span>`;
    const removeBtn = isPreview
      ? ""
      : `<button class="unpin-btn" onclick="window.unpinPrecinct('${{p.PrecinctID}}')" title="Remove">✕</button>`;
    const precLabel = p.PrecinctNa
      ? `${{p.CountyName}} — ${{p.PrecinctCo}} (${{p.PrecinctNa}})`
      : `${{p.CountyName}} — ${{p.PrecinctCo}}`;
    const srcLabel = `${{p.data_source_g === "Precinct" ? "Prec" : "Co"}} / ${{p.data_source_p === "Precinct" ? "Prec" : "Co"}}`;

    return `
      <tr class="${{isPreview ? "hover-preview" : ""}}">
        <td>${{badge}}<strong>${{precLabel}}</strong>${{removeBtn}}</td>
        <td>${{srcLabel}}</td>
        <td><strong>${{fmtSigned(p.sen26_g_margin_filled)}}</strong></td>
        <td>${{p.data_source_g === "Precinct" ? Number(p.sen26_g_rep || 0).toLocaleString() : "— (Co.)"}}</td>
        <td>${{p.data_source_g === "Precinct" ? Number(p.sen26_g_dem || 0).toLocaleString() : "— (Co.)"}}</td>
        <td>${{fmtSigned(p.house26_g_margin_filled)}}</td>
        <td><strong>${{fmtSigned(p.sen26_p_barr_margin_filled)}}</strong></td>
        <td>${{p.data_source_p === "Precinct" ? `${{Number(p.sen26_p_barr || 0).toLocaleString()}} / ${{Number(p.sen26_p_cameron || 0).toLocaleString()}}` : "— (Co.)"}}</td>
        <td><strong>${{fmtSigned(p.sen26_p_booker_margin_filled)}}</strong></td>
        <td>${{p.data_source_p === "Precinct" ? `${{Number(p.sen26_p_booker || 0).toLocaleString()}} / ${{Number(p.sen26_p_mcgrath || 0).toLocaleString()}}` : "— (Co.)"}}</td>
      </tr>
    `;
  }}

  function refreshTable() {{
    pinnedLayers.forEach((lyr, idx) => {{
      lyr.setStyle(getPinnedStyle(idx));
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
      target.setStyle(target === hoverLayer ? hoverStyle : defaultStyle);
    }} else {{
      if (pinnedLayers.length >= 3) {{
        const oldest = pinnedLayers.shift();
        oldest.setStyle(defaultStyle);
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
        target.setStyle(defaultStyle);
        refreshTable();
      }}
    }}
  }};

  document.getElementById("clear-pins-btn").addEventListener("click", function() {{
    pinnedLayers.forEach(lyr => lyr.setStyle(defaultStyle));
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
        hoverLayer.setStyle(hoverStyle);
        hoverLayer.bringToFront();
        pinnedLayers.forEach(lyr => lyr.bringToFront());
      }}
      refreshTable();
    }});

    layer.on("mouseout", function(e) {{
      if (hoverLayer === e.target) hoverLayer = null;
      if (!pinnedLayers.includes(e.target)) e.target.setStyle(defaultStyle);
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
print(f"Saved interactive precinct explorer -> {OUT_HTML}")
