#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 15:33:56 2026

@author: linuxlaptop
"""

from dash import Dash, dcc, html, Input, Output
import plotly.graph_objects as go
from turnout_data_loader import load_turnout_and_geo

DF, GDF, GEOJSON = load_turnout_and_geo()
APP = Dash(__name__)

def build_map_figure(selected_county: str) -> go.Figure:
    fig = go.Figure(go.Choropleth(
        geojson=GEOJSON,
        locations=GDF["COUNTY_KEY"],
        featureidkey="properties.COUNTY_KEY",
        z=GDF["Avg_Gen_Turnout_Pct"],
        text=GDF["NAME"],
        colorscale="Blues",
        colorbar=dict(title="Avg General<br>Turnout %", thickness=14, len=0.75),
        hovertemplate="<b>%{text} County</b><br>Avg General Turnout (2006–2026): %{z:.1f}%<extra></extra>",
        marker_line_color="#444444",
        marker_line_width=0.7,
    ))
    # Highlight selected county border
    sel_gdf = GDF[GDF["COUNTY_KEY"] == selected_county]
    if not sel_gdf.empty:
        sel_geo = sel_gdf.__geo_interface__
        fig.add_trace(go.Choropleth(
            geojson=sel_geo,
            locations=sel_gdf["COUNTY_KEY"],
            featureidkey="properties.COUNTY_KEY",
            z=[1],
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False,
            hoverinfo="skip",
            marker_line_color="#d62728",
            marker_line_width=3.0,
        ))
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(
        title=f"Kentucky Voter Turnout Explorer — Selected: {selected_county.title()} County (Click any county)",
        margin=dict(l=10, r=10, t=42, b=5),
        height=340,
        clickmode="event+select",
    )
    return fig

def build_timeseries_figure(county: str, view_mode: str, elec_type: str, min_year: int) -> go.Figure:
    sub = DF[DF["Year"] >= min_year].copy()
    sw_all = sub[sub["Geography_Type"] == "Statewide"]
    ct_all = sub[(sub["Geography_Type"] == "County") & (sub["Geography_Name"] == county)]
    fig = go.Figure()

    if view_mode == "overall":
        for etype, color in [("General", "#1f77b4"), ("Primary", "#ff7f0e")]:
            sw_s = sw_all[(sw_all["Election_Type"] == etype) & (sw_all["Age_Group"] == "Total") & (sw_all["Sex"] == "All")]
            ct_s = ct_all[(ct_all["Election_Type"] == etype) & (ct_all["Age_Group"] == "Total") & (ct_all["Sex"] == "All")]
            fig.add_trace(go.Scatter(
                x=sw_s["Election_Code"], y=sw_s["Total_Pct"], mode="lines+markers",
                name=f"Statewide {etype} (Thick)", line=dict(width=4.5, color=color), marker=dict(size=7),
            ))
            fig.add_trace(go.Scatter(
                x=ct_s["Election_Code"], y=ct_s["Total_Pct"], mode="lines+markers",
                name=f"{county.title()} {etype}", line=dict(width=2.0, dash="dash", color=color), marker=dict(size=6),
            ))
        title_txt = f"{county.title()} County vs. Statewide Turnout — General & Primary ({min_year}–2026)"

    elif view_mode == "sex":
        sw_e = sw_all[sw_all["Election_Type"] == elec_type]
        ct_e = ct_all[ct_all["Election_Type"] == elec_type]
        for sex, color in [("Females", "#e377c2"), ("Males", "#17becf")]:
            sw_s = sw_e[(sw_e["Age_Group"] == "Total") & (sw_e["Sex"] == sex)]
            ct_s = ct_e[(ct_e["Age_Group"] == "Total") & (ct_e["Sex"] == sex)]
            fig.add_trace(go.Scatter(
                x=sw_s["Election_Code"], y=sw_s["Total_Pct"], mode="lines+markers",
                name=f"Statewide {sex} (Thick)", line=dict(width=4.5, color=color),
            ))
            fig.add_trace(go.Scatter(
                x=ct_s["Election_Code"], y=ct_s["Total_Pct"], mode="lines+markers",
                name=f"{county.title()} {sex}", line=dict(width=2.0, dash="dash", color=color),
            ))
        title_txt = f"{county.title()} vs. Statewide {elec_type} Turnout by Sex ({min_year}–2026)"

    elif view_mode == "age":
        sw_e = sw_all[(sw_all["Election_Type"] == elec_type) & (sw_all["Sex"] == "All") & (sw_all["Age_Group"] != "Total")]
        ct_e = ct_all[(ct_all["Election_Type"] == elec_type) & (ct_all["Sex"] == "All") & (ct_all["Age_Group"] != "Total")]
        palette = ["#2ca02c", "#1f77b4", "#9467bd", "#ff7f0e", "#d62728"]
        for idx, ag in enumerate(sorted(sw_e["Age_Group"].unique())):
            c = palette[idx % len(palette)]
            sw_a = sw_e[sw_e["Age_Group"] == ag]
            ct_a = ct_e[ct_e["Age_Group"] == ag]
            fig.add_trace(go.Scatter(
                x=sw_a["Election_Code"], y=sw_a["Total_Pct"], mode="lines+markers",
                name=f"Statewide {ag} (Thick)", line=dict(width=4.0, color=c),
            ))
            fig.add_trace(go.Scatter(
                x=ct_a["Election_Code"], y=ct_a["Total_Pct"], mode="lines+markers",
                name=f"{county.title()} {ag}", line=dict(width=1.8, dash="dot", color=c),
            ))
        title_txt = f"{county.title()} vs. Statewide {elec_type} Turnout by Age Group ({min_year}–2026)"

    elif view_mode == "party":
        sw_p = sw_all[(sw_all["Election_Type"] == elec_type) & (sw_all["Age_Group"] == "Total") & (sw_all["Sex"] == "All")]
        ct_p = ct_all[(ct_all["Election_Type"] == elec_type) & (ct_all["Age_Group"] == "Total") & (ct_all["Sex"] == "All")]
        for col, label, color in [("Dem_Pct", "Democrat", "#1f77b4"), ("Rep_Pct", "Republican", "#d62728"), ("Other_Pct", "Other", "#7f7f7f")]:
            fig.add_trace(go.Scatter(
                x=sw_p["Election_Code"], y=sw_p[col], mode="lines+markers",
                name=f"Statewide {label} (Thick)", line=dict(width=4.5, color=color),
            ))
            fig.add_trace(go.Scatter(
                x=ct_p["Election_Code"], y=ct_p[col], mode="lines+markers",
                name=f"{county.title()} {label}", line=dict(width=2.0, dash="dash", color=color),
            ))
        title_txt = f"{county.title()} vs. Statewide {elec_type} Turnout by Party ({min_year}–2026)"

    fig.update_layout(
        title=title_txt,
        yaxis=dict(title="Turnout (%)", range=[0, 100]),
        xaxis=dict(title="Election", tickangle=-45),
        hovermode="x unified",
        legend=dict(orientation="v", x=1.01, y=1.0),
        margin=dict(l=55, r=20, t=48, b=65),
        height=430,
    )
    return fig

APP.layout = html.Div([
    dcc.Store(id="selected-county", data="DAVIESS"),
    dcc.Graph(id="ky-map", figure=build_map_figure("DAVIESS"), config={"displayModeBar": False}),
    html.Div([
        html.Label("Breakdown:", style={"fontWeight": "bold", "marginRight": "8px"}),
        dcc.RadioItems(
            id="view-mode",
            options=[
                {"label": " Overall (G & P)", "value": "overall"},
                {"label": " By Sex", "value": "sex"},
                {"label": " By Age Group", "value": "age"},
                {"label": " By Party", "value": "party"},
            ],
            value="overall", inline=True, style={"marginRight": "24px"},
        ),
        html.Label("Election (Sex/Age/Party):", style={"fontWeight": "bold", "marginRight": "8px"}),
        dcc.RadioItems(
            id="elec-type",
            options=[{"label": " General", "value": "General"}, {"label": " Primary", "value": "Primary"}],
            value="General", inline=True, style={"marginRight": "24px"},
        ),
        html.Label("Start Year:", style={"fontWeight": "bold", "marginRight": "8px"}),
        dcc.RadioItems(
            id="min-year",
            options=[{"label": " 2006–2026 (Exact)", "value": 2006}, {"label": " 1998–2026 (All)", "value": 1998}],
            value=2006, inline=True,
        ),
    ], style={"padding": "8px 20px", "backgroundColor": "#f4f6f9", "borderTop": "1px solid #ddd", "borderBottom": "1px solid #ddd"}),
    dcc.Graph(id="turnout-chart"),
], style={"fontFamily": "sans-serif", "maxWidth": "1400px", "margin": "0 auto"})

@APP.callback(Output("selected-county", "data"), Input("ky-map", "clickData"), prevent_initial_call=True)
def update_selected_county(click_data):
    if click_data and "points" in click_data:
        return click_data["points"][0]["location"]
    return "DAVIESS"

@APP.callback(
    Output("ky-map", "figure"),
    Output("turnout-chart", "figure"),
    Input("selected-county", "data"),
    Input("view-mode", "value"),
    Input("elec-type", "value"),
    Input("min-year", "value"),
)
def update_charts(county, view_mode, elec_type, min_year):
    return build_map_figure(county), build_timeseries_figure(county, view_mode, elec_type, min_year)

if __name__ == "__main__":
    print("Starting dashboard -> Open http://127.0.0.1:8050 in your browser!")
    APP.run(debug=False, port=8050)
