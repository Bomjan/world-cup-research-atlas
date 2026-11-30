"""Plotly figures for the research dashboard. Every figure accepts filtered data."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from analysis import host_comparison, team_appearances, tournament_summary

BLUE = "#2456a6"
TEAL = "#087f8c"
GOLD = "#bc7b12"
INK = "#172b46"
MUTED = "#52647b"
GRID = "#e9eef5"
FONT = "Trebuchet MS, Segoe UI, sans-serif"


def finish(fig, y_title=None, height=340):
    fig.update_layout(
        template="plotly_white", height=height,
        margin=dict(l=48, r=24, t=24, b=48),
        font=dict(family=FONT, size=13, color=MUTED),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor=INK, font_color="white", font_size=13),
        legend=dict(orientation="h", y=1.15, x=0, font_size=12),
        hovermode="closest", dragmode=False,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, title=None, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title=y_title, automargin=True)
    return fig


def trend_chart(matches, metric, color=BLUE):
    summary = tournament_summary(matches)
    y = summary[metric]
    label = "Goals per match" if metric == "average_goals" else "Absolute goal difference"
    fig = go.Figure()
    if len(summary) >= 3:
        x = summary["world_cup_year"].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        fig.add_trace(go.Scatter(
            x=x, y=slope * x + intercept, mode="lines", name="Linear trend in selection",
            line=dict(color=MUTED, width=1.5, dash="dot"), hoverinfo="skip",
        ))
    fig.add_trace(go.Scatter(
        x=summary["world_cup_year"].tolist(), y=y.tolist(), mode="lines+markers",
        name=label, line=dict(color=color, width=2.5),
        marker=dict(color="white", line=dict(color=color, width=2.5), size=8),
        customdata=summary[["matches", "total_goals"]].to_numpy().tolist(),
        hovertemplate="<b>%{x} World Cup</b><br>" + label + ": %{y:.2f}<br>%{customdata[0]} matches<extra></extra>",
    ))
    finish(fig, label)
    years = summary["world_cup_year"].tolist()
    ticks = list(dict.fromkeys(years[::3] + years[-1:])) if len(years) > 10 else years
    fig.update_xaxes(tickmode="array", tickvals=ticks, tickangle=-45)
    fig.update_yaxes(rangemode="tozero")
    return fig


def goal_distribution(matches):
    counts = matches["total_goals"].value_counts().sort_index()
    fig = go.Figure(go.Bar(
        x=counts.index.tolist(), y=counts.tolist(), marker_color=BLUE, marker_cornerradius=3,
        hovertemplate="%{x} goals<br>%{y} matches<extra></extra>",
    ))
    finish(fig, "Matches", height=280)
    fig.update_xaxes(title="Goals in a match", dtick=1)
    return fig


def host_outcomes(matches):
    appearances = team_appearances(matches)
    fig = go.Figure()
    groups = [False, True]
    sizes = [int((appearances["is_host"] == group).sum()) for group in groups]
    for outcome, color in (("Win", TEAL), ("Draw", "#a8b8cb"), ("Loss", "#d69c51")):
        counts = [int(((appearances["is_host"] == group) & appearances["result"].eq(outcome)).sum()) for group in groups]
        rates = [count / size * 100 if size else None for count, size in zip(counts, sizes)]
        fig.add_trace(go.Bar(
            y=["Non-host teams", "Host teams"], x=rates, name=outcome, orientation="h",
            marker_color=color, text=[f"{value:.1f}%" if value is not None and value >= 7 else "" for value in rates],
            textposition="inside", insidetextfont=dict(color="white" if outcome == "Win" else INK, size=14),
            customdata=counts,
            hovertemplate=outcome + ": %{x:.1f}%<br>%{customdata} team appearances<extra></extra>",
        ))
    finish(fig, height=300)
    fig.update_layout(barmode="stack", bargap=0.48, margin=dict(l=110, r=24, t=40, b=50))
    fig.update_xaxes(range=[0, 100], ticksuffix="%", title="Share of team appearances", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False)
    return fig


def host_by_year(matches):
    comparison = host_comparison(matches)
    fig = go.Figure()
    for column, name, color in (("non_host", "Non-host teams", "#8498b3"), ("host", "Host teams", TEAL)):
        fig.add_trace(go.Scatter(
            x=comparison["world_cup_year"].tolist(),
            y=[float(value * 100) if pd.notna(value) else None for value in comparison[column]],
            mode="lines+markers", name=name, line=dict(color=color, width=2), marker_size=7,
            hovertemplate="%{x}<br>Outcome score: %{y:.1f}%<extra>" + name + "</extra>",
        ))
    finish(fig, "Outcome score (%)", height=320)
    fig.update_yaxes(range=[0, 105])
    years = comparison["world_cup_year"].tolist()
    ticks = list(dict.fromkeys(years[::3] + years[-1:])) if len(years) > 10 else years
    fig.update_xaxes(tickmode="array", tickvals=ticks, tickangle=-45)
    return fig


def margin_distribution(matches):
    local = matches.assign(margin_band=np.select(
        [matches["absolute_goal_difference"].eq(0), matches["absolute_goal_difference"].eq(1)],
        ["Draw", "One-goal margin"], default="Two or more goals",
    ))
    counts = pd.crosstab(local["world_cup_year"], local["margin_band"])
    shares = counts.div(counts.sum(axis=1), axis=0) * 100
    fig = go.Figure()
    for label, color in (("Draw", "#a8b8cb"), ("One-goal margin", GOLD), ("Two or more goals", "#e5d5b6")):
        values = shares[label] if label in shares else pd.Series(0, index=shares.index)
        fig.add_trace(go.Bar(
            x=shares.index.tolist(), y=values.tolist(), name=label, marker_color=color,
            hovertemplate="%{x}<br>" + label + ": %{y:.1f}%<extra></extra>",
        ))
    finish(fig, "Share of matches (%)", height=300)
    fig.update_layout(barmode="stack", bargap=0.25)
    fig.update_yaxes(range=[0, 100])
    years = shares.index.tolist()
    ticks = list(dict.fromkeys(years[::3] + years[-1:])) if len(years) > 10 else years
    fig.update_xaxes(type="category", tickmode="array", tickvals=ticks, tickangle=-45)
    return fig
