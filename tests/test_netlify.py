"""Check browser calculations against the shared Python analysis."""

import json
from pathlib import Path
import subprocess
import tomllib

import numpy as np

from analysis import filter_matches, host_comparison, load_matches, tournament_summary

ROOT = Path(__file__).resolve().parents[1]


def test_static_data_matches_verified_source():
    payload = json.loads((ROOT / 'web/data.json').read_text())
    matches, quality = load_matches()
    assert payload['quality'] == quality
    expected = json.loads(matches[payload['columns']].assign(date=matches.date.dt.strftime('%Y-%m-%d')).to_json(orient='records'))
    assert payload['matches'] == expected
    assert 'Hypothesis tests' not in payload['methods']
    assert 'Study Finding' not in payload['methods']


def test_browser_calculations_agree_with_python():
    matches, _ = load_matches()
    cases = [{'years': [1930, 2022], 'team': 'All teams', 'stage': 'All stages'}]
    cases += [{'years': [int(year), int(year)], 'team': 'All teams', 'stage': 'All stages'} for year in matches.world_cup_year.unique()]
    cases += [
        {'years': [2022, 2022], 'team': 'Argentina', 'stage': 'Final'},
        {'years': [1930, 1930], 'team': 'Qatar', 'stage': 'Final'},
        {'years': [1930, 2022], 'team': 'United States', 'stage': 'All stages'},
        {'years': [1930, 2022], 'team': 'South Korea', 'stage': 'All stages'},
        {'years': [1974, 2022], 'team': 'Brazil', 'stage': 'Quarter-finals'},
        {'years': [1930, 2022], 'team': 'All teams', 'stage': 'Final'},
    ]
    script = """
import fs from 'node:fs';
import assert from 'node:assert/strict';
import { selectMatches, summarize, hostComparisons, csv, linearTrend } from './web/model.mjs';
const payload = JSON.parse(fs.readFileSync('web/data.json', 'utf8'));
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
assert.equal(csv([{v: '=1'}], ['v']).split('\\n')[1], "'=1");
assert.equal(csv([{v: 'a,b'}], ['v']).split('\\n')[1], '"a,b"');
console.log(JSON.stringify(cases.map(c => {
 const selected = selectMatches(payload.matches, c.years, c.team, c.stage);
 const summary = summarize(selected);
 return {ids: selected.map(m => m.match_id), summary, hosts: hostComparisons(selected),
   trend: linearTrend(summary, 'average_goals'), csv: csv(selected, payload.columns)};
})));
"""
    result = subprocess.run(['node', '--input-type=module', '-e', script], input=json.dumps(cases),
                            text=True, capture_output=True, check=True, cwd=ROOT)
    for case, actual in zip(cases, json.loads(result.stdout), strict=True):
        selected = filter_matches(matches, case['years'], case['team'], case['stage'])
        assert actual['ids'] == selected.match_id.tolist()
        summary = tournament_summary(selected)
        for column in ['matches', 'total_goals', 'average_goals', 'average_absolute_goal_difference']:
            np.testing.assert_allclose([r[column] for r in actual['summary']], summary[column], rtol=1e-12)
        if not selected.empty:
            hosts = host_comparison(selected)
            for column in ['host', 'non_host']:
                np.testing.assert_allclose([np.nan if r[column] is None else r[column] for r in actual['hosts']], hosts[column], rtol=1e-12, equal_nan=True)
        if len(summary) >= 3:
            fit = np.polyfit(summary.world_cup_year, summary.average_goals, 1)
            np.testing.assert_allclose(actual['trend'], np.polyval(fit, summary.world_cup_year), atol=1e-12)
        else:
            assert actual['trend'] is None
        assert len(actual['csv'].splitlines()) == len(selected) + 1


def test_netlify_publishes_only_browser_files():
    config = tomllib.loads((ROOT / 'netlify.toml').read_text())
    assert config['build']['base'] == 'web'
    assert config['build']['publish'] == '.'
    for path in ['index.html', 'dashboard.mjs', 'model.mjs', 'data.json', 'research-summary.json', '_headers', 'assets/plotly.min.js']:
        assert (ROOT / 'web' / path).is_file()
    assert not list((ROOT / 'web').rglob('*.py'))
    assert json.loads((ROOT / 'web/healthz').read_text())['matches'] == 964
