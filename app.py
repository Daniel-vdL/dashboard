"""
Criminaliteit Nederland Dashboard  —  2012–2022
Draait lokaal: python app.py  →  open http://127.0.0.1:8050
Vereist: pip install dash plotly duckdb pandas
"""

import os
import duckdb
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output, State, callback

# ── Paden ──────────────────────────────────────────────────────────────────
BASE    = os.path.dirname(os.path.abspath(__file__))
DATA    = os.path.abspath(os.path.join(BASE, "..", "Datasets"))
NL_CSV  = os.path.join(DATA, "netherlands_clean.csv")
MUN_CSV = os.path.join(DATA, "municipality_clean.csv")

# ── Data eenmalig laden in pandas (thread-safe) ────────────────────────────
print("Data laden...")
DF_NL  = pd.read_csv(NL_CSV)
DF_MUN = pd.read_csv(MUN_CSV)
print(f"  nl  : {len(DF_NL):,} rijen")
print(f"  mun : {len(DF_MUN):,} rijen")

def get_con():
    con = duckdb.connect()
    con.register("nl",  DF_NL)
    con.register("mun", DF_MUN)
    return con

# ── Filter-opties ──────────────────────────────────────────────────────────
_gemeenten   = sorted(DF_MUN["region"].dropna().unique().tolist())
_crime_types = (
    DF_NL[DF_NL["registered_crimes"].notna()]
    .groupby("crime")["registered_crimes"].sum()
    .sort_values(ascending=False)
    .index.tolist()
)
YEAR_MIN = int(DF_NL["year"].min())
YEAR_MAX = int(DF_NL["year"].max())

# ── Design tokens ──────────────────────────────────────────────────────────
C_PRIMARY    = "#6370ff"
C_SECONDARY  = "#f59e0b"
C_TERTIARY   = "#10b981"
C_QUATERNARY = "#f43f5e"
BG           = "#f4f5f7"
CARD_BG      = "#ffffff"
SIDEBAR_BG   = "#1a1a2e"
PALETTE      = [C_PRIMARY, C_SECONDARY, C_TERTIARY, C_QUATERNARY, "#8b5cf6", "#06b6d4"]

# ── Hulpfuncties ───────────────────────────────────────────────────────────
def apply_layout(fig, ytitle="Aantal misdrijven"):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#374151"),
        margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False, linecolor="#e5e7eb"),
        yaxis=dict(gridcolor="#f3f4f6", linecolor="#e5e7eb", title=ytitle),
        hovermode="x unified",
    )
    return fig

def card(children, extra_style=None):
    style = {"background": CARD_BG, "borderRadius": "12px",
             "border": "1px solid #e8eaef", "padding": "20px"}
    if extra_style:
        style.update(extra_style)
    return html.Div(children, style=style)

def metric_card(icon, value_id, label, delta_id=None):
    return card([
        html.Div(icon, style={"fontSize": "22px", "marginBottom": "10px"}),
        html.Div(id=value_id, style={"fontSize": "28px", "fontWeight": "700",
                                      "color": "#1a1a2e", "lineHeight": "1"}),
        html.Div(label, style={"fontSize": "12px", "color": "#6b7280", "marginTop": "4px"}),
        html.Div(id=delta_id, style={"fontSize": "12px", "marginTop": "6px"}) if delta_id else None,
    ])

def nav_header(text, extra=None):
    style = {"fontSize": "10px", "fontWeight": "600", "letterSpacing": "0.08em",
             "textTransform": "uppercase", "color": "#4e5272",
             "padding": "0 20px", "marginBottom": "6px"}
    if extra:
        style.update(extra)
    return html.Div(text, style=style)

def nav_item(text, active=False, href=None):
    return html.A(text, href=href or "#top", style={
        "display": "block",
        "padding": "9px 20px", "fontSize": "13px", "cursor": "pointer",
        "color": "#fff" if active else "#9094ab",
        "background": "rgba(99,112,255,0.15)" if active else "transparent",
        "borderLeft": f"3px solid {C_PRIMARY}" if active else "3px solid transparent",
        "textDecoration": "none",
    })

def filter_group(label, control, extra_style=None):
    style = extra_style or {}
    return html.Div([
        html.Label(label, style={
            "fontSize": "11px", "fontWeight": "600", "color": "#9ca3af",
            "textTransform": "uppercase", "letterSpacing": "0.05em",
            "display": "block", "marginBottom": "4px",
        }),
        control,
    ], style=style)

def _esc(val):
    return val.replace("'", "''") if val else val

# ── App layout ─────────────────────────────────────────────────────────────
app = Dash(__name__, title="Criminaliteit NL")

app.layout = html.Div(
    style={"display": "flex", "minHeight": "100vh",
           "fontFamily": "Segoe UI, Arial, sans-serif", "background": BG},
    children=[

    # Sidebar
    html.Nav(style={
        "width": "220px", "flexShrink": "0", "background": SIDEBAR_BG,
        "padding": "24px 0", "display": "flex", "flexDirection": "column",
    }, children=[
        html.Div([
            html.Div("🛡 CrimeStats NL", style={"fontSize": "15px", "fontWeight": "600", "color": "#fff"}),
            html.Div("2012–2022 · Politiedata", style={"fontSize": "11px", "color": "#7b7f94", "marginTop": "2px"}),
        ], style={"padding": "0 20px 24px", "borderBottom": "1px solid rgba(255,255,255,0.08)", "marginBottom": "16px"}),
        nav_header("Analyse"),
        nav_item("📊  Dashboard",   active=True, href="#sec-metrics"),
        nav_item("📈  Trends",                   href="#sec-trend"),
        nav_item("🗺  Gemeenten",               href="#sec-top5"),
        nav_item("⚖  Vergelijking",             href="#sec-compare"),
        nav_header("Data", extra={"marginTop": "auto"}),
        nav_item("🗄  Datasets",                 href="#sec-datasets"),
    ]),

    # Main
    html.Div(style={"flex": "1", "overflow": "auto", "display": "flex", "flexDirection": "column"}, children=[

        # Topbar
        html.Header(style={
            "background": "#fff", "borderBottom": "1px solid #e8eaef",
            "padding": "0 28px", "height": "56px",
            "display": "flex", "alignItems": "center", "justifyContent": "space-between",
            "position": "sticky", "top": "0", "zIndex": "10",
        }, children=[
            html.Div("Dashboard overzicht", style={"fontSize": "16px", "fontWeight": "600", "color": "#1a1a2e"}),
            html.Div("📅 jan 2012 – sep 2022", style={
                "fontSize": "12px", "color": "#6b7280", "background": "#f3f4f6",
                "padding": "5px 14px", "borderRadius": "20px", "border": "1px solid #e5e7eb",
            }),
        ]),

        # Filter bar
        html.Div(style={
            "background": "#fff", "borderBottom": "1px solid #e8eaef",
            "padding": "12px 28px", "display": "flex",
            "alignItems": "flex-end", "gap": "20px", "flexWrap": "wrap",
        }, children=[
            filter_group("Gemeente", dcc.Dropdown(
                id="filter-gemeente",
                options=[{"label": g, "value": g} for g in _gemeenten],
                placeholder="Alle gemeenten", clearable=True,
                style={"width": "200px", "fontSize": "13px"},
            )),
            filter_group("Misdrijftype", dcc.Dropdown(
                id="filter-crime",
                options=[{"label": c, "value": c} for c in _crime_types],
                placeholder="Alle typen", clearable=True,
                style={"width": "220px", "fontSize": "13px"},
            )),
            filter_group("Periode", dcc.RangeSlider(
                id="filter-jaar",
                min=YEAR_MIN, max=YEAR_MAX,
                value=[YEAR_MIN, YEAR_MAX],
                marks={y: str(y) for y in range(YEAR_MIN, YEAR_MAX + 1, 2)},
                step=1,
                tooltip={"placement": "bottom", "always_visible": False},
            ), extra_style={"minWidth": "280px"}),
            filter_group("Weergave", dcc.RadioItems(
                id="filter-view",
                options=[{"label": " Absoluut", "value": "abs"},
                         {"label": " Per 1.000 inw.", "value": "cap"}],
                value="abs", inline=True,
                inputStyle={"marginRight": "4px"},
                labelStyle={"marginRight": "12px", "fontSize": "13px", "color": "#374151"},
            )),
            html.Button(
                "Filters toepassen",
                id="apply-filters",
                n_clicks=0,
                className="filter-apply-btn",
            ),
        ]),

        # Content
        dcc.Loading(
            type="circle",
            color=C_PRIMARY,
            children=html.Main(style={"padding": "24px 28px", "flex": "1"}, children=[

            # Metric cards
            html.Div(id="sec-metrics", style={
                "display": "grid", "gridTemplateColumns": "repeat(4,1fr)",
                "gap": "16px", "marginBottom": "24px",
            }, children=[
                metric_card("📊", "m-totaal",  "Geregistreerde misdrijven", "m-delta"),
                metric_card("🏙", "m-gemeente", "Geselecteerde gemeente"),
                metric_card("🔢", "m-types",   "Misdrijfcategorieën"),
                metric_card("📍", "m-gems",    "Gemeenten in selectie"),
            ]),

            # Trendlijn
            html.Div(id="sec-trend"),
            html.Div([
                html.Div("Geregistreerde misdrijven over tijd",
                         style={"fontSize": "13px", "fontWeight": "600", "color": "#374151"}),
                html.Div("Nationale totalen · netherlands_clean.csv",
                         style={"fontSize": "12px", "color": "#9ca3af", "marginTop": "2px"}),
            ], style={"marginBottom": "8px"}),
            card([
                dcc.Graph(id="chart-trend", config={"displayModeBar": False}, style={"height": "250px"}),
            ], extra_style={"marginBottom": "16px"}),

            # Top 5 + Vergelijking
            html.Div(id="sec-top5"),
            html.Div(id="sec-compare"),
            html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr",
                            "gap": "16px", "marginBottom": "16px"}, children=[
                card([
                    html.Div("Top 5 misdrijven", style={"fontSize": "14px", "fontWeight": "600", "color": "#1a1a2e"}),
                    html.Div(id="top5-sub", style={"fontSize": "12px", "color": "#9ca3af",
                                                    "marginTop": "2px", "marginBottom": "14px"}),
                    dcc.Graph(id="chart-top5", config={"displayModeBar": False}, style={"height": "260px"}),
                ]),
                card([
                    html.Div("Gemeentenvergelijking", style={"fontSize": "14px", "fontWeight": "600", "color": "#1a1a2e"}),
                    html.Div("Selecteer 2–4 gemeenten", style={"fontSize": "12px", "color": "#9ca3af",
                                                                "marginTop": "2px", "marginBottom": "10px"}),
                    html.Div(style={"display": "flex", "gap": "8px", "alignItems": "center", "marginBottom": "8px"}, children=[
                        dcc.Dropdown(
                            id="compare-gems",
                            options=[{"label": g, "value": g} for g in _gemeenten],
                            value=["Amsterdam", "Rotterdam"],
                            multi=True,
                            style={"fontSize": "13px", "flex": "1"},
                        ),
                        html.Button(
                            "Vergelijk",
                            id="apply-compare",
                            n_clicks=0,
                            className="filter-apply-btn",
                        ),
                    ]),
                    html.Div("Maximaal 4 gemeenten", style={"fontSize": "11px", "color": "#9ca3af", "marginBottom": "8px"}),
                    dcc.Graph(id="chart-compare", config={"displayModeBar": False}, style={"height": "220px"}),
                ]),
            ]),

            # Disclaimer
            html.Div([
                html.Strong("⚠ Let op"),
                " — Geregistreerde misdrijven zijn afhankelijk van aangiftebereidheid en "
                "politiecapaciteit. Ze geven geen volledig beeld van daadwerkelijke criminaliteit.",
            ], style={
                "background": "#fffbeb", "border": "1px solid #fde68a",
                "borderRadius": "10px", "padding": "12px 16px",
                "fontSize": "12px", "color": "#92400e",
                "marginBottom": "24px",
            }),

            # Datasets info
            html.Div(id="sec-datasets"),
            card([
                html.Div("Datasets", style={"fontSize": "14px", "fontWeight": "600", "color": "#1a1a2e", "marginBottom": "14px"}),
                html.Div(style={"display": "grid", "gridTemplateColumns": "1fr 1fr 1fr", "gap": "12px"}, children=[
                    html.Div([
                        html.Div("netherlands_clean.csv", style={"fontWeight": "600", "fontSize": "13px", "color": "#1a1a2e"}),
                        html.Div("Nationale maandtotalen", style={"fontSize": "12px", "color": "#6b7280", "marginTop": "2px"}),
                        html.Div(f"{len(DF_NL):,} rijen · 58 misdrijftypen".replace(",", "."),
                                 style={"fontSize": "11px", "color": "#9ca3af", "marginTop": "6px"}),
                    ], style={"background": "#f9fafb", "borderRadius": "8px", "padding": "12px", "border": "1px solid #e8eaef"}),
                    html.Div([
                        html.Div("municipality_clean.csv", style={"fontWeight": "600", "fontSize": "13px", "color": "#1a1a2e"}),
                        html.Div("Per gemeente per maand", style={"fontSize": "12px", "color": "#6b7280", "marginTop": "2px"}),
                        html.Div(f"{len(DF_MUN):,} rijen · 345 gemeenten".replace(",", "."),
                                 style={"fontSize": "11px", "color": "#9ca3af", "marginTop": "6px"}),
                    ], style={"background": "#f9fafb", "borderRadius": "8px", "padding": "12px", "border": "1px solid #e8eaef"}),
                    html.Div([
                        html.Div("Periode", style={"fontWeight": "600", "fontSize": "13px", "color": "#1a1a2e"}),
                        html.Div("jan 2012 – sep 2022", style={"fontSize": "12px", "color": "#6b7280", "marginTop": "2px"}),
                        html.Div([html.Span("Bron: "), html.A("kaggle.com/datasets/maxscheijen/dutch-crimes", href='https://www.kaggle.com/datasets/maxscheijen/dutch-crimes', target="_blank", style={"color": "#9ca3af", "textDecoration": "none"})], style={"fontSize": "11px", "color": "#9ca3af", "marginTop": "6px"}),
                    ], style={"background": "#f9fafb", "borderRadius": "8px", "padding": "12px", "border": "1px solid #e8eaef"}),
                ]),
            ]),
            ]),
        ),
    ]),
])

# ── Callbacks ──────────────────────────────────────────────────────────────

@callback(
    Output("m-totaal",   "children"),
    Output("m-delta",    "children"),
    Output("m-gemeente", "children"),
    Output("m-types",    "children"),
    Output("m-gems",     "children"),
    Input("apply-filters",   "n_clicks"),
    State("filter-gemeente", "value"),
    State("filter-crime",    "value"),
    State("filter-jaar",     "value"),
    State("filter-view",     "value"),
)
def update_metrics(n_clicks, gemeente, crime, jaar_range, view):
    jmin, jmax = jaar_range
    con = get_con()

    gem_filter   = f"AND region = '{_esc(gemeente)}'" if gemeente else ""
    crime_filter = f"AND crime  = '{_esc(crime)}'"   if crime    else ""
    tabel        = "mun" if gemeente else "nl"

    totaal = con.execute(f"""
        SELECT COALESCE(SUM(registered_crimes), 0)
        FROM {tabel}
        WHERE year BETWEEN {jmin} AND {jmax}
          {gem_filter} {crime_filter}
          AND registered_crimes IS NOT NULL
    """).fetchone()[0]

    t_first = con.execute(f"""
        SELECT COALESCE(SUM(registered_crimes), 1)
        FROM {tabel}
        WHERE year = {jmin} {gem_filter} {crime_filter} AND registered_crimes IS NOT NULL
    """).fetchone()[0] or 1

    t_last = con.execute(f"""
        SELECT COALESCE(SUM(registered_crimes), 0)
        FROM {tabel}
        WHERE year = {jmax} {gem_filter} {crime_filter} AND registered_crimes IS NOT NULL
    """).fetchone()[0]

    pct = ((t_last - t_first) / t_first) * 100
    delta = html.Span(
        f"{'↓' if pct < 0 else '↑'} {abs(pct):.0f}% t.o.v. {jmin}",
        style={"color": "#059669" if pct < 0 else "#dc2626"},
    )

    n_types = con.execute(f"""
        SELECT COUNT(DISTINCT crime) FROM nl
        WHERE year BETWEEN {jmin} AND {jmax} {crime_filter}
    """).fetchone()[0]

    n_gems = con.execute(f"""
        SELECT COUNT(DISTINCT region) FROM mun
        WHERE year BETWEEN {jmin} AND {jmax} {gem_filter}
    """).fetchone()[0]

    totaal_str = f"{int(totaal):,}".replace(",", ".")
    return totaal_str, delta, gemeente or "Nationaal", str(n_types), str(n_gems)


@callback(
    Output("chart-trend", "figure"),
    Input("apply-filters",   "n_clicks"),
    State("filter-gemeente", "value"),
    State("filter-crime",    "value"),
    State("filter-jaar",     "value"),
    State("filter-view",     "value"),
)
def update_trend(n_clicks, gemeente, crime, jaar_range, view):
    jmin, jmax = jaar_range
    con = get_con()

    gem_filter   = f"AND region = '{_esc(gemeente)}'" if gemeente else ""
    crime_filter = f"AND crime  = '{_esc(crime)}'"   if crime    else ""
    tabel        = "mun" if gemeente else "nl"

    df = con.execute(f"""
        SELECT year, SUM(registered_crimes) AS total
        FROM {tabel}
        WHERE year BETWEEN {jmin} AND {jmax}
          {gem_filter} {crime_filter}
          AND registered_crimes IS NOT NULL
        GROUP BY year ORDER BY year
    """).df()

    if df is None or df.empty:
        return go.Figure()

    fig = go.Figure(go.Scatter(
        x=df["year"], y=df["total"],
        mode="lines+markers",
        line=dict(color=C_PRIMARY, width=2.5),
        marker=dict(size=5, color=C_PRIMARY),
        fill="tozeroy", fillcolor="rgba(99,112,255,0.07)",
        hovertemplate="<b>%{x}</b>: %{y:,.0f}<extra></extra>",
    ))
    return apply_layout(fig)


@callback(
    Output("chart-top5", "figure"),
    Output("top5-sub",   "children"),
    Input("apply-filters",   "n_clicks"),
    State("filter-gemeente", "value"),
    State("filter-jaar",     "value"),
    State("filter-view",     "value"),
)
def update_top5(n_clicks, gemeente, jaar_range, view):
    jmin, jmax = jaar_range
    con = get_con()

    gem_filter = f"AND region = '{_esc(gemeente)}'" if gemeente else ""
    tabel      = "mun" if gemeente else "nl"

    df = con.execute(f"""
        SELECT crime, SUM(registered_crimes) AS total
        FROM {tabel}
        WHERE year BETWEEN {jmin} AND {jmax}
          {gem_filter} AND registered_crimes IS NOT NULL
        GROUP BY crime ORDER BY total DESC LIMIT 5
    """).df()

    if df is None or df.empty:
        return go.Figure(), ""

    df = df.sort_values("total", ascending=True)
    max_total = float(df["total"].max()) if len(df) else 1.0
    fig = go.Figure(go.Bar(
        x=df["total"], y=df["crime"],
        orientation="h",
        marker_color=PALETTE[:len(df)],
        text=df["total"].apply(lambda v: f"{int(v):,}".replace(",", ".")),
        textposition="outside",
        hovertemplate="<b>%{y}</b>: %{x:,.0f}<extra></extra>",
        cliponaxis=False,
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", size=11, color="#374151"),
        margin=dict(l=10, r=110, t=10, b=10),
        xaxis=dict(
            showgrid=True,
            gridcolor="#f3f4f6",
            zeroline=False,
            title="",
            range=[0, max_total * 1.18],
        ),
        yaxis=dict(showgrid=False, title=""),
    )
    sub = f"{gemeente or 'Heel Nederland'} · {jmin}–{jmax}"
    return fig, sub


@callback(
    Output("compare-gems", "value"),
    Input("compare-gems",  "value"),
)
def limit_compare_gemeenten(gemeenten):
    if not gemeenten:
        return gemeenten
    return gemeenten[:4]


@callback(
    Output("chart-compare", "figure"),
    Input("apply-filters", "n_clicks"),
    Input("apply-compare", "n_clicks"),
    State("compare-gems",  "value"),
    State("filter-crime",  "value"),
    State("filter-jaar",   "value"),
)
def update_compare(n_apply_filters, n_apply_compare, gemeenten, crime, jaar_range):
    if not gemeenten:
        return go.Figure()

    jmin, jmax = jaar_range
    con = get_con()

    crime_filter = f"AND crime = '{_esc(crime)}'" if crime else ""
    gem_list     = ", ".join(f"'{_esc(g)}'" for g in gemeenten)

    df = con.execute(f"""
        SELECT region, year, SUM(registered_crimes) AS total
        FROM mun
        WHERE region IN ({gem_list})
          AND year BETWEEN {jmin} AND {jmax}
          {crime_filter}
          AND registered_crimes IS NOT NULL
        GROUP BY region, year ORDER BY region, year
    """).df()

    if df is None or df.empty:
        return go.Figure()

    fig = go.Figure()
    for i, gem in enumerate(gemeenten):
        d = df[df["region"] == gem]
        fig.add_trace(go.Scatter(
            x=d["year"], y=d["total"],
            mode="lines+markers", name=gem,
            line=dict(color=PALETTE[i % len(PALETTE)], width=2),
            marker=dict(size=5),
            hovertemplate=f"<b>{gem}</b> %{{x}}: %{{y:,.0f}}<extra></extra>",
        ))
    return apply_layout(fig)


# ── Start ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\nDashboard draait op http://127.0.0.1:8050\n")
    app.run(debug=True)
