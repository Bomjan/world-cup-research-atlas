"""Regression checks for score semantics, host detection, and inference units."""

import numpy as np
import pandas as pd
import pytest

from analysis import (
    filter_matches, holm_adjust, host_comparison, load_matches, prepare_matches,
    research_results, team_appearances, tournament_summary,
)


@pytest.fixture(scope="module")
def data():
    return load_matches()


def test_historical_data_reconciliation(data):
    matches, quality = data
    assert len(matches) == 964
    assert matches.world_cup_year.nunique() == 22
    assert matches.world_cup_year.max() == 2022
    assert quality["excluded_unplayed_or_unscored"] == 1
    assert quality["out_of_scope_rows"] == 104
    assert matches.total_goals.sum() == 2720
    assert matches.regulation_total_goals.sum() == 2649
    assert quality["host_matches"] == 121


def test_extra_time_is_cumulative_and_penalty_kicks_excluded(data):
    matches, _ = data
    match = matches.loc[(matches.world_cup_year == 1934) & matches.stage.eq("Final")].iloc[0]
    assert (match.goals_team1, match.goals_team2) == (2, 1)
    final = matches.loc[(matches.world_cup_year == 2022) & matches.stage.eq("Final")].iloc[0]
    assert (final.goals_team1, final.goals_team2) == (3, 3)
    assert final.total_goals == 6
    appearances = team_appearances(matches.loc[[final.name]])
    assert appearances.result.tolist() == ["Draw", "Draw"]
    assert appearances.outcome_score.tolist() == [0.5, 0.5]


def test_joint_hosts_and_country_aliases(data):
    matches, _ = data
    assert matches.loc[matches.world_cup_year.eq(2002), "host_playing"].sum() == 11
    assert matches.loc[matches.world_cup_year.eq(1994), "host_playing"].sum() == 4
    assert not matches.team1.eq("USA").any()
    assert "West Germany" in set(matches.team1)
    assert "Soviet Union" in set(matches.team1)


def test_comparisons_respect_match_pairing(data):
    matches, _ = data
    appearances = team_appearances(matches)
    assert len(appearances) == 2 * len(matches)
    np.testing.assert_allclose(appearances.groupby("match_id").outcome_score.sum(), 1)
    comparison = host_comparison(matches)
    assert len(comparison) == 22
    assert comparison[["host", "non_host"]].notna().all().all()


def test_holm_correction_is_monotone_in_sorted_order():
    np.testing.assert_allclose(holm_adjust([0.04, 0.001, 0.03]), [0.06, 0.003, 0.06])


def test_filters_do_not_mutate_full_study(data):
    matches, _ = data
    before = matches.copy(deep=True)
    selected = filter_matches(matches, [2022, 2022], "Argentina", "Final")
    assert len(selected) == 1
    assert selected.total_goals.iloc[0] == 6
    assert filter_matches(matches, [1930, 1930], "Qatar").empty
    pd.testing.assert_frame_equal(matches, before)
    assert len(tournament_summary(matches)) == 22


def test_research_uses_22_tournaments_and_finite_results(data):
    results = research_results(data[0])
    for result in results.values():
        assert result["n"] == 22
        assert np.isfinite(result["p"])
        assert 0 <= result["p"] <= result["adjusted_p"] <= 1
        assert result["ci_low"] < result["ci_high"]
    assert results["scoring"]["change_per_decade"] < 0
    assert results["balance"]["change_per_decade"] < 0


def test_trend_inference_is_reproducible_and_does_not_report_zero_p(data):
    from analysis import trend_test, PERMUTATIONS, BOOTSTRAPS
    summary = tournament_summary(data[0])
    first = trend_test(summary, 'average_goals')
    second = trend_test(summary, 'average_goals')
    assert first == second
    assert first['p'] >= 1 / (PERMUTATIONS + 1)
    assert first['permutations'] == PERMUTATIONS
    assert first['bootstrap_resamples'] == BOOTSTRAPS
    assert first['ci_method'].startswith('95% BCa')
    assert 'permutation' in first['method']


def test_notebook_evidence_matches_current_analysis(data):
    import json
    from pathlib import Path
    notebook = json.loads((Path(__file__).resolve().parents[1] / 'notebook.ipynb').read_text())
    saved = notebook['metadata']['research_atlas']['results']
    current = research_results(data[0])
    for section in current:
        for field in ['p', 'adjusted_p', 'ci_low', 'ci_high']:
            assert saved[section][field] == pytest.approx(current[section][field], rel=1e-9)
    for cell in notebook['cells']:
        if cell['cell_type'] == 'code':
            assert cell['execution_count'] is not None
            assert not any(output['output_type'] == 'error' for output in cell['outputs'])


def test_corrupt_extra_time_and_duplicate_ids_are_rejected():
    from analysis import DATA_PATH
    raw = pd.read_csv(DATA_PATH)
    extra = raw.result_method.eq("Extra Time") & raw.world_cup_year.le(2022)
    damaged = raw.copy()
    damaged.loc[extra, "extra_time_score_team1"] = np.nan
    with pytest.raises(ValueError, match="Extra-time"):
        prepare_matches(damaged)
    with pytest.raises(ValueError, match="unique"):
        prepare_matches(pd.concat([raw, raw.iloc[[0]]], ignore_index=True))
