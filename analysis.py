"""Shared, reproducible World Cup preparation and research calculations.

The notebook and Dash application use this module. No network requests are made.
"""

from __future__ import annotations

from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "fifa_world_cup_all_matches_1930_2026.csv"
SOURCE_URL = "https://www.kaggle.com/datasets/laxmikantaroy/fifa-world-cup-all-matches-19302026"
RANDOM_SEED = 2026
PERMUTATIONS = 49_999
BOOTSTRAPS = 19_999
EXTRA_TIME_METHODS = {"Extra Time", "Draw (after Extra Time)", "Penalties"}
STAGE_ALIASES = {
    "Third Place Play-off": "Third-place match",
    "Third-place play-off": "Third-place match",
}
REQUIRED = {
    "match_id", "world_cup_year", "host_country", "team1", "team2", "stage",
    "fulltime_score_team1", "fulltime_score_team2", "extra_time_score_team1",
    "extra_time_score_team2", "result_method", "date",
}


def normalize_country(value: str) -> str:
    """Unify spelling aliases, preserving distinct historical national teams."""
    cleaned = " ".join(str(value).strip().split())
    return {"usa": "United States", "united states": "United States"}.get(
        cleaned.casefold(), cleaned
    )


def prepare_matches(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    missing = REQUIRED - set(raw.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing))}")
    frame = raw.copy()
    frame["world_cup_year"] = pd.to_numeric(frame["world_cup_year"], errors="raise")
    frame = frame.loc[frame["world_cup_year"].between(1930, 2022)].copy()
    if frame["match_id"].isna().any() or frame["match_id"].duplicated().any():
        raise ValueError("Match IDs must be present and unique within the study period.")
    in_scope = len(frame)
    not_played = frame["result_method"].eq("Walkover")
    no_score = frame[["fulltime_score_team1", "fulltime_score_team2"]].isna().any(axis=1)
    excluded = not_played | no_score
    frame = frame.loc[~excluded].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    if frame["date"].isna().any():
        raise ValueError("Played matches must have a valid date.")
    for column in ("team1", "team2", "host_country", "stage", "result_method"):
        if frame[column].isna().any():
            raise ValueError(f"Missing value in {column}.")
        frame[column] = frame[column].str.strip()
    for column in ("team1", "team2"):
        frame[column] = frame[column].map(normalize_country)
    frame["stage_original"] = frame["stage"]
    frame["stage"] = frame["stage"].replace(STAGE_ALIASES)
    extra = frame["result_method"].isin(EXTRA_TIME_METHODS)
    for side in (1, 2):
        full = pd.to_numeric(frame[f"fulltime_score_team{side}"], errors="raise")
        end = pd.to_numeric(frame[f"extra_time_score_team{side}"], errors="raise")
        if (full.isna() | (full < 0) | (full % 1 != 0)).any():
            raise ValueError("Full-time scores must be non-negative integers.")
        if (end.loc[extra].isna() | (end.loc[extra] < full.loc[extra]) |
                (end.loc[extra] % 1 != 0)).any():
            raise ValueError("Extra-time matches need valid cumulative scores, at least their 90-minute scores.")
        frame[f"regulation_goals_team{side}"] = full.astype(int)
        # These fields already contain the cumulative end-of-extra-time score.
        # Replacing full-time scores avoids counting the first 90 minutes twice.
        frame[f"goals_team{side}"] = full.where(~extra, end).astype(int)
    frame["total_goals"] = frame["goals_team1"] + frame["goals_team2"]
    frame["goal_difference"] = frame["goals_team1"] - frame["goals_team2"]
    frame["absolute_goal_difference"] = frame["goal_difference"].abs()
    frame["regulation_total_goals"] = frame["regulation_goals_team1"] + frame["regulation_goals_team2"]
    frame["regulation_absolute_goal_difference"] = (
        frame["regulation_goals_team1"] - frame["regulation_goals_team2"]
    ).abs()
    host_sets = frame["host_country"].map(
        lambda value: {normalize_country(country).casefold() for country in value.split("/")}
    )
    for side in (1, 2):
        frame[f"host_is_team{side}"] = [
            team.casefold() in hosts for team, hosts in zip(frame[f"team{side}"], host_sets)
        ]
    frame["host_playing"] = frame["host_is_team1"] | frame["host_is_team2"]
    frame["era"] = pd.cut(
        frame["world_cup_year"], bins=[1929, 1950, 1970, 1990, 2010, 2022],
        labels=["1930–1950", "1954–1970", "1974–1990", "1994–2010", "2014–2022"],
    ).astype(str)
    raw_mismatches = {}
    for side in (1, 2):
        column = f"total_goals_team{side}"
        if column in frame:
            raw_mismatches[column] = int(frame[column].ne(frame[f"goals_team{side}"]).sum())
    quality = {
        "raw_rows": len(raw), "in_scope_rows": in_scope,
        "out_of_scope_rows": len(raw) - in_scope,
        "excluded_unplayed_or_unscored": int(excluded.sum()),
        "played_matches": len(frame), "tournaments": int(frame["world_cup_year"].nunique()),
        "extra_time_matches": int(extra.sum()),
        "host_matches": int(frame["host_playing"].sum()),
        "regulation_goals": int(frame["regulation_total_goals"].sum()),
        "final_goals": int(frame["total_goals"].sum()),
        "raw_total_column_mismatches": raw_mismatches,
    }
    return frame.sort_values(["world_cup_year", "date", "match_id"]).reset_index(drop=True), quality


def load_matches(path: str | Path | None = None) -> tuple[pd.DataFrame, dict]:
    selected = Path(path or DATA_PATH)
    if not selected.is_file():
        raise FileNotFoundError(f"Dataset not found: {selected}. See README.md for setup.")
    if path is None:
        provenance = json.loads((ROOT / "data" / "provenance.json").read_text())
        if hashlib.sha256(selected.read_bytes()).hexdigest() != provenance["sha256"]:
            raise ValueError("The bundled dataset checksum differs from its recorded version. Restore the source CSV or review the provenance before starting.")
    return prepare_matches(pd.read_csv(selected))


def tournament_summary(matches: pd.DataFrame) -> pd.DataFrame:
    return matches.groupby("world_cup_year", as_index=False).agg(
        matches=("match_id", "size"), total_goals=("total_goals", "sum"),
        average_goals=("total_goals", "mean"),
        average_absolute_goal_difference=("absolute_goal_difference", "mean"),
        regulation_average_goals=("regulation_total_goals", "mean"),
        regulation_average_margin=("regulation_absolute_goal_difference", "mean"),
    )


def team_appearances(matches: pd.DataFrame) -> pd.DataFrame:
    """Two observations per match; shootout matches are draws on the pitch."""
    appearances = []
    for side, opponent in ((1, 2), (2, 1)):
        part = matches[["match_id", "world_cup_year", "stage"]].copy()
        part["team"] = matches[f"team{side}"]
        part["is_host"] = matches[f"host_is_team{side}"]
        difference = matches[f"goals_team{side}"] - matches[f"goals_team{opponent}"]
        part["result"] = np.select([difference > 0, difference < 0], ["Win", "Loss"], default="Draw")
        part["outcome_score"] = np.select([difference > 0, difference < 0], [1.0, 0.0], default=0.5)
        appearances.append(part)
    return pd.concat(appearances, ignore_index=True)


def host_comparison(matches: pd.DataFrame) -> pd.DataFrame:
    appearances = team_appearances(matches)
    result = appearances.groupby(["world_cup_year", "is_host"])["outcome_score"].mean().unstack()
    result = result.reindex(columns=[False, True]).rename(columns={False: "non_host", True: "host"})
    result["difference"] = result["host"] - result["non_host"]
    return result.reset_index()


def trend_test(summary: pd.DataFrame, metric: str) -> dict:
    x = summary["world_cup_year"].to_numpy(dtype=float)
    y = summary[metric].to_numpy(dtype=float)
    if len(x) < 3 or np.ptp(x) == 0 or not np.isfinite(y).all() or np.ptp(y) == 0:
        raise ValueError("Trend testing requires at least three tournaments and varying, finite values.")
    fit = stats.linregress(x, y)
    # Tournament averages are skewed (particularly 1954). Permutation inference
    # tests association without assuming normally distributed regression errors.
    centered_x = x - x.mean()

    def correlation(permuted_y, axis=-1):
        centered_y = permuted_y - np.mean(permuted_y, axis=axis, keepdims=True)
        return np.sum(centered_x * centered_y, axis=axis) / np.sqrt(
            np.sum(centered_x ** 2) * np.sum(centered_y ** 2, axis=axis)
        )

    permutation = stats.permutation_test(
        (y,), correlation, permutation_type="pairings", vectorized=True,
        n_resamples=PERMUTATIONS, batch=2000, alternative="two-sided",
        rng=np.random.default_rng(RANDOM_SEED),
    )

    def slope(sample_x, sample_y, axis=-1):
        dx = sample_x - np.mean(sample_x, axis=axis, keepdims=True)
        dy = sample_y - np.mean(sample_y, axis=axis, keepdims=True)
        return np.sum(dx * dy, axis=axis) / np.sum(dx ** 2, axis=axis) * 10

    interval = stats.bootstrap(
        (x, y), slope, paired=True, vectorized=True, method="BCa",
        n_resamples=BOOTSTRAPS, batch=2000,
        rng=np.random.default_rng(RANDOM_SEED),
    ).confidence_interval
    rank = stats.spearmanr(x, y)
    residuals = y - (fit.intercept + fit.slope * x)
    return {
        "n": len(x), "r": float(fit.rvalue), "p": float(permutation.pvalue),
        "parametric_p": float(fit.pvalue),
        "slope": float(fit.slope), "intercept": float(fit.intercept),
        "change_per_decade": float(fit.slope * 10),
        "ci_low": float(interval.low), "ci_high": float(interval.high),
        "ci_method": "95% BCa bootstrap of tournament pairs, unadjusted",
        "residual_normality_p": float(stats.shapiro(residuals).pvalue),
        "spearman_r": float(rank.statistic), "spearman_p": float(rank.pvalue),
        "permutations": PERMUTATIONS, "bootstrap_resamples": BOOTSTRAPS, "seed": RANDOM_SEED,
        "method": "Two-sided permutation test of Pearson correlation on tournament averages",
    }


def holm_adjust(pvalues: list[float]) -> list[float]:
    """Holm family-wise correction over the three pre-specified hypotheses."""
    values = np.asarray(pvalues, dtype=float)
    order = np.argsort(values)
    adjusted = np.empty(len(values))
    ordered = np.maximum.accumulate(values[order] * np.arange(len(values), 0, -1))
    adjusted[order] = np.minimum(ordered, 1.0)
    return adjusted.tolist()


def research_results(matches: pd.DataFrame) -> dict:
    summary = tournament_summary(matches)
    scoring = trend_test(summary, "average_goals")
    balance = trend_test(summary, "average_absolute_goal_difference")
    comparisons = host_comparison(matches).dropna(subset=["host", "non_host"])
    differences = comparisons["difference"].to_numpy()
    if len(differences) < 3 or np.std(differences, ddof=1) == 0:
        raise ValueError("Host testing requires at least three tournaments with varying host differences.")
    # Tournament-level paired comparison avoids treating both sides of a game
    # as independent observations, and gives each tournament equal weight.
    test = stats.ttest_1samp(differences, popmean=0, alternative="greater")
    uncertainty = stats.sem(differences) * stats.t.ppf(0.975, len(differences) - 1)
    host = {
        "n": len(differences), "p": float(test.pvalue), "t": float(test.statistic),
        "difference_pp": float(differences.mean() * 100),
        "ci_low": float((differences.mean() - uncertainty) * 100),
        "ci_high": float((differences.mean() + uncertainty) * 100),
        "host_score": float(comparisons["host"].mean() * 100),
        "non_host_score": float(comparisons["non_host"].mean() * 100),
        "positive_tournaments": int((differences > 0).sum()),
        "difference_normality_p": float(stats.shapiro(differences).pvalue),
        "ci_method": "95% paired-difference t interval, unadjusted",
        "method": "One-sided paired t-test of tournament outcome scores",
    }
    for result, adjusted in zip((scoring, host, balance), holm_adjust([scoring["p"], host["p"], balance["p"]])):
        result["adjusted_p"] = adjusted
        result["significant"] = adjusted < 0.05
    return {"scoring": scoring, "home": host, "balance": balance}


def filter_matches(matches: pd.DataFrame, years=None, team=None, stage=None) -> pd.DataFrame:
    selected = matches
    if years:
        selected = selected.loc[selected["world_cup_year"].between(*years)]
    if team and team != "All teams":
        selected = selected.loc[selected["team1"].eq(team) | selected["team2"].eq(team)]
    if stage and stage != "All stages":
        selected = selected.loc[selected["stage"].eq(stage)]
    return selected.copy()
