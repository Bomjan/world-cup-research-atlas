"""Run with `.venv/bin/python app.py`, then open http://127.0.0.1:8050."""

from __future__ import annotations

import os
from functools import lru_cache
import json
from pathlib import Path

from dash import Dash, Input, Output, State, dcc, html
from dash.exceptions import PreventUpdate
import dash_bootstrap_components as dbc

from analysis import (
    SOURCE_URL, filter_matches, load_matches,
    research_results, team_appearances, tournament_summary,
)
from charts import (
    BLUE, GOLD, TEAL, goal_distribution, host_by_year, host_outcomes,
    margin_distribution, trend_chart,
)

MATCHES, QUALITY = load_matches()
RESULTS = research_results(MATCHES)
YEARS = sorted(MATCHES["world_cup_year"].unique().tolist())
TEAMS = sorted(set(MATCHES["team1"]) | set(MATCHES["team2"]))
STAGES = sorted(MATCHES["stage"].unique().tolist())
CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False}
SECTIONS = {
    "scoring": {
        "label": "Scoring trends", "title": "Scoring trends", "color": BLUE,
        "question": "How have average goals per match changed across World Cup tournaments from 1930 to 2022?",
        "prompt": "How have average goals per match changed over time?",
        "hypothesis": "H₀: No relationship between year and average goals per match.",
    },
    "home": {
        "label": "Home advantage", "title": "Home advantage", "color": TEAL,
        "question": "Do World Cup host nations achieve more favourable match outcomes than non-host teams?",
        "prompt": "Do hosts have better match outcomes than non-hosts?",
        "hypothesis": "H₁: Hosts have better match outcomes than non-host teams.",
    },
    "balance": {
        "label": "Competitive balance", "title": "Competitive balance", "color": GOLD,
        "question": "How has competitive balance, measured using goal difference, changed across World Cup tournaments from 1930 to 2022?",
        "prompt": "How has average absolute goal difference changed over time?",
        "hypothesis": "H₀: No relationship between year and average absolute goal difference.",
    },
}


def metric(value, label, note=None):
    return html.Div([
        html.Div(value, className="metric-value"), html.Div(label, className="metric-label"),
        html.Div(note, className="metric-note") if note else None,
    ], className="metric")


def study_panel(section):
    if section == "methods":
        return methods_panel()
    info = SECTIONS[section]
    return [
        html.Div([
            html.Div([html.H1(info["title"]), html.P(info["prompt"], className="research-question")]),
        ], className="page-intro"),
    ]


def chart_panel(title, subtitle, figure, graph_id):
    return html.Section([
        html.Div([html.H3(title), html.P(subtitle)], className="chart-heading"),
        dcc.Graph(id=graph_id, figure=figure, config=CONFIG, responsive=True,
                  style={"height": f"{figure.layout.height}px", "minHeight": "260px"}),
    ], className="chart-panel")


def table(headers, rows, class_name="data-table"):
    return html.Div(html.Table([
        html.Thead(html.Tr([html.Th(header, scope="col") for header in headers])),
        html.Tbody([html.Tr([html.Td(value) for value in row]) for row in rows]),
    ]), className=class_name)


def match_preview(selected):
    sample = selected.head(10)
    rows = [
        [row.world_cup_year, row.team1, f"{row.goals_team1} – {row.goals_team2}", row.team2, row.stage]
        for row in sample.itertuples()
    ]
    return html.Details([
        html.Summary("Selected matches"),
        html.P(f"Showing {len(sample)} of {len(selected):,}. Download CSV for all matches."),
        table(["Year", "Team", "Score", "Opponent", "Stage"], rows),
    ], className="match-preview")


def charts_panel(section, selected):
    if section == "methods":
        return []
    if selected.empty:
        return html.Div([
            html.Div("No matches found", className="empty-title"),
            html.P("Change filters or select Reset filters."),
        ], className="empty-state", role="status")
    summary = tournament_summary(selected)
    if section == "scoring":
        high = summary.loc[summary["average_goals"].idxmax()]
        low = summary.loc[summary["average_goals"].idxmin()]
        content = [
            chart_panel("Goals per match", "Tournament averages.",
                        trend_chart(selected, "average_goals"), "main-chart"),
            html.Div([
                chart_panel("Goal distribution", "Matches by total goals.", goal_distribution(selected), "secondary-chart"),
                html.Section([
                    html.H3("Selection summary"),
                    metric(f"{selected['total_goals'].mean():.2f}", "Average goals per match"),
                    html.Div([
                        html.Div([html.Span("Highest average"), html.Strong(f"{int(high['world_cup_year'])}"),
                                  html.P(f"{high['average_goals']:.2f} goals per match ({int(high['matches'])} matches)")]),
                        html.Div([html.Span("Lowest average"), html.Strong(f"{int(low['world_cup_year'])}"),
                                  html.P(f"{low['average_goals']:.2f} goals per match ({int(low['matches'])} matches)")]),
                    ], className="selection-extremes"),
                ], className="selection-notes"),
            ], className="chart-split"),
        ]
    elif section == "home":
        appearances = team_appearances(selected)
        host_count = int(appearances["is_host"].sum())
        non_count = len(appearances) - host_count
        content = [
            chart_panel("Host vs non-host outcomes", f"{host_count:,} host and {non_count:,} non-host team appearances.",
                        host_outcomes(selected), "main-chart"),
            chart_panel("Host outcomes by tournament", "Outcome score: win = 1, draw = ½, loss = 0. Shootouts count as draws.",
                        host_by_year(selected), "secondary-chart"),
            html.P("Team filters keep both sides of each match.", className="chart-note"),
        ]
        if not host_count or not non_count:
            content.insert(0, html.Div("Choose matches with host and non-host teams.", className="selection-warning", role="status"))
    else:
        close = (selected["absolute_goal_difference"] <= 1).mean() * 100
        content = [
            chart_panel("Average absolute goal difference", "Lower values mean closer scorelines.",
                        trend_chart(selected, "average_absolute_goal_difference", GOLD), "main-chart"),
            chart_panel("Match margins", f"{close:.1f}% were draws or one-goal wins.",
                        margin_distribution(selected), "secondary-chart"),
            html.P("Score margins do not measure overall team strength.", className="chart-note"),
        ]
    return content + [match_preview(selected)]


@lru_cache(maxsize=1)
def methods_panel():
    return [
        html.Div([html.Div([
            html.H1("Methods & data"),
            html.P("Data, definitions, and limits.", className="research-question"),
        ])], className="page-intro"),
        html.Section([
            html.H2("Dataset"),
            html.Div([
                metric(f"{QUALITY['raw_rows']:,}", "Source records"),
                metric(str(QUALITY["out_of_scope_rows"]), "2026 records excluded"),
                metric(str(QUALITY["excluded_unplayed_or_unscored"]), "Unplayed match excluded"),
                metric(f"{QUALITY['played_matches']:,}", "Matches analysed", "22 tournaments, 1930–2022"),
            ], className="metrics-row"),
            html.P(["Source: ", html.A("FIFA World Cup All Matches (1930–2026), Laxmikanta Roy, Kaggle", href=SOURCE_URL, target="_blank", rel="noopener noreferrer"),
                    ", version 2. The source CSV is unchanged."]),
            html.P("Exclude the unplayed 1938 Sweden–Austria walkover. Keep high-scoring matches."),
        ], className="methods-section"),
        html.Section([
            html.H2("Definitions"),
            table(["Measure", "Definition"], [
                ["Goals", "Full-time score, or cumulative score after extra time. Shootout kicks excluded."],
                ["Score source", f"Full-time and extra-time fields: {QUALITY['final_goals']:,} goals ({QUALITY['regulation_goals']:,} at 90 minutes). Raw total_goals_team1/2 fields are inconsistent."],
                ["Hosts", "Both joint hosts count. USA = United States. Historical teams stay separate."],
                ["Match outcome", "Win, draw, or loss from the final on-pitch score. Shootout games count as draws."],
                ["Outcome score", "Win = 1, draw = 0.5, loss = 0; shown as a percentage."],
                ["Competitive balance", "Average absolute goal difference. Lower values mean closer scorelines."],
                ["Team appearance", "One team in one match. Each match has two team appearances."],
                ["Stage labels", "Merge third-place labels. Keep preliminary rounds, replays, and the 1950 final round separate."],
            ]),
        ], className="methods-section"),
        html.Section([
            html.H2("Limitations"),
            html.Ul([
                html.Li("Association does not prove causation. Host selection, team strength, and opponents are uncontrolled."),
                html.Li("Team strength and tournament formats change over time."),
                html.Li("Extra-time matches allow more time to score."),
                html.Li("Only 22 tournaments. A linear trend need not apply in every era."),
                html.Li("Secondary data: not every historical match has been independently verified."),
            ]),
        ], className="methods-section"),
    ]


app = Dash(__name__, title="World Cup Research Atlas", update_title="Updating selection…",
           description="Research on scoring trends, home advantage, and competitive balance across 22 men's World Cup tournaments, 1930–2022.",
           meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}])
app.index_string = app.index_string.replace("<html>", '<html lang="en">')
server = app.server
server.config.update(MAX_CONTENT_LENGTH=1_048_576)


@server.get("/healthz")
def health():
    return {"status": "ok", "matches": len(MATCHES), "tournaments": len(YEARS), "dataset_version": 2}


@server.get("/research-summary.json")
def research_summary():
    provenance = json.loads((Path(__file__).resolve().parent / "data" / "provenance.json").read_text())
    response = server.json.response({
        "study": "FIFA World Cup Analytics (1930–2022)",
        "scope": {"years": [1930, 2022], "tournaments": len(YEARS), "matches": len(MATCHES)},
        "source": provenance, "quality": QUALITY,
        "definitions": {"scores": "After extra time when played; shootout kicks excluded",
                        "outcome_score": "Win 1, draw 0.5, loss 0; shootout games are draws",
                        "inference_unit": "Tournament, equally weighted",
                        "multiplicity": "Holm adjustment across three primary tests, alpha 0.05"},
        "questions": {key: {"question": SECTIONS[key]["question"], "hypothesis": SECTIONS[key]["hypothesis"],
                            "result": RESULTS[key]} for key in SECTIONS},
        "limitations": ["Observational associations, not causal effects", "Tournament units may not be independent or exchangeable",
                        "Host selection, team strength, and opponent quality are uncontrolled"],
    })
    response.headers["Content-Disposition"] = 'attachment; filename="world_cup_research_summary.json"'
    return response


@server.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
    return response

app.layout = html.Div([
    html.A("Skip to research", href="#research-content", className="skip-link"),
    html.Aside([
        html.Div([
            html.Img(src="/assets/pitch.svg", className="brand-mark", alt=""),
            html.Div([html.Strong("World Cup"), html.Span("Research atlas")]),
        ], className="brand"),
        html.Div([html.Strong("964"), html.Span("played matches"), html.Strong("2,720"), html.Span("goals on the pitch")], className="study-context"),
        html.Nav(dbc.RadioItems(
            id="section", value="scoring",
            options=[{"label": html.Span([html.Span(symbol, className="nav-symbol", **{"aria-hidden": "true"}), label]), "value": value}
                     for value, label, symbol in [("scoring", "Scoring trends", "◴"), ("home", "Home advantage", "⌂"),
                                                   ("balance", "Competitive balance", "≋"), ("methods", "Methods & data", "≡")]],
            className="research-nav", inputClassName="nav-radio", labelClassName="nav-item",
        ), **{"aria-label": "Research sections"}),
        html.Div([
            html.Div("1930–2022", className="sidebar-years"),
            html.P("22 tournaments"),
            html.Div("CSA202 research project", className="sidebar-credit"),
        ], className="sidebar-bottom"),
    ], className="sidebar"),
    html.Main([
        html.Header([
            html.Div("FIFA World Cup analytics", className="project-name"),
            dbc.Badge("Men’s tournaments 1930–2022", className="study-badge"),
        ], className="topbar"),
        html.Div(study_panel("scoring"), id="study-panel"),
        html.Section([
            html.Div([
                html.Div(html.H2("Filters")),
                html.Div([
                    dbc.Button("Reset filters", id="reset-filters", className="reset-button", n_clicks=0),
                    dbc.Button("Download CSV", id="download-button", className="download-button", n_clicks=0, disabled=False),
                ], className="filter-actions"),
            ], className="explore-heading"),
            html.Div([
                html.Div([
                    html.Label("Years", htmlFor="year-range"),
                    dcc.RangeSlider(id="year-range", min=0, max=len(YEARS)-1, value=[0, len(YEARS)-1], step=1,
                                    allow_direct_input=False,
                                    marks={index: str(year) if year in [1930, 1950, 1970, 1990, 2010, 2022] else "" for index, year in enumerate(YEARS)},
                                    allowCross=False, tooltip={"placement": "bottom", "always_visible": False, "transform": "tournamentYear"}),
                ], className="year-filter", id="year-filter-container", **{"data-tournament-years": json.dumps(YEARS)}),
                html.Div([html.Label("Team", htmlFor="team-filter"),
                          dbc.Select(id="team-filter", options=[{"label": value, "value": value} for value in ["All teams"] + TEAMS], value="All teams")], className="select-filter"),
                html.Div([html.Label("Stage", htmlFor="stage-filter"),
                          dbc.Select(id="stage-filter", options=[{"label": value, "value": value} for value in ["All stages"] + STAGES], value="All stages")], className="select-filter"),
            ], className="filter-grid"),
            html.Div([
                html.Strong(f"{len(MATCHES):,} matches across 22 tournaments", id="scope-label"),
                html.Span("Charts and CSV follow filters."),
            ], className="scope-bar", role="status", **{"aria-live": "polite"}),
        ], id="filters-panel", className="filters-panel"),
        dcc.Loading(html.Div(charts_panel("scoring", MATCHES), id="charts-panel"), type="circle", color=BLUE, delay_show=300),
        html.Footer([html.Span("Extra-time goals included; shootout kicks excluded."),
                     html.Div([html.A("Research summary", href="/research-summary.json"),
                               html.A("Dataset on Kaggle", href=SOURCE_URL, target="_blank", rel="noopener noreferrer")], className="footer-links")], className="page-footer"),
        dcc.Download(id="download-data"),
        dcc.Store(id="navigation-position"),
    ], className="main-content", id="research-content"),
], className="app-shell")


app.clientside_callback(
    "function(section) { window.scrollTo(0, 0); return section; }",
    Output("navigation-position", "data"), Input("section", "value"),
)


@app.callback(
    Output("study-panel", "children"), Output("charts-panel", "children"),
    Output("scope-label", "children"), Output("filters-panel", "style"), Output("download-button", "disabled"),
    Input("section", "value"), Input("year-range", "value"),
    Input("team-filter", "value"), Input("stage-filter", "value"),
)
def update_dashboard(section, years, team, stage):
    if not isinstance(section, str) or section not in {*SECTIONS, "methods"}:
        raise PreventUpdate
    selected = validated_selection(years, team, stage)
    count = selected["world_cup_year"].nunique()
    scope = f"{len(selected):,} {'match' if len(selected) == 1 else 'matches'} across {count} {'tournament' if count == 1 else 'tournaments'}"
    return study_panel(section), charts_panel(section, selected), scope, {"display": "none"} if section == "methods" else {}, selected.empty


def validated_selection(years, team, stage):
    if (not isinstance(years, list) or len(years) != 2
            or any(type(year) not in (int, float) or year not in range(len(YEARS)) for year in years)
            or years[0] > years[1] or team not in ["All teams", *TEAMS]
            or stage not in ["All stages", *STAGES]):
        raise PreventUpdate
    return filter_matches(MATCHES, [YEARS[int(index)] for index in years], team, stage)


@app.callback(
    Output("year-range", "value"), Output("team-filter", "value"), Output("stage-filter", "value"),
    Input("reset-filters", "n_clicks"), prevent_initial_call=True,
)
def reset_filters(_):
    return [0, len(YEARS)-1], "All teams", "All stages"


@app.callback(
    Output("download-data", "data"), Input("download-button", "n_clicks"),
    State("year-range", "value"), State("team-filter", "value"), State("stage-filter", "value"),
    prevent_initial_call=True,
)
def download_matches(_, years, team, stage):
    selected = validated_selection(years, team, stage)
    if selected.empty:
        raise PreventUpdate
    columns = ["match_id", "world_cup_year", "date", "team1", "team2", "stage", "host_country",
               "goals_team1", "goals_team2", "total_goals", "absolute_goal_difference",
               "host_is_team1", "host_is_team2", "result_method"]
    return dcc.send_data_frame(selected[columns].to_csv, "world_cup_selected_matches.csv", index=False)


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8050)), debug=False)
