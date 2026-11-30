"""Exercise the actual Dash HTTP callbacks without a network listener."""

import json

import pytest
from plotly.utils import PlotlyJSONEncoder

from app import app, download_matches, update_dashboard, RESULTS
from dash.exceptions import PreventUpdate


@pytest.fixture(scope="module")
def client():
    return app.server.test_client()


def encoded(component):
    return json.dumps(component, cls=PlotlyJSONEncoder)


@pytest.mark.parametrize("path", ["/", "/_dash-layout", "/_dash-dependencies", "/assets/10-dashboard.css", "/assets/pitch.svg"])
def test_app_and_assets_serve(client, path):
    assert client.get(path).status_code == 200


@pytest.mark.parametrize("section", ["scoring", "home", "balance", "methods"])
def test_each_research_view(section):
    study, charts, scope, style, disabled = update_dashboard(section, [0, 21], "All teams", "All stages")
    assert study
    assert "964 matches" in scope
    assert style == ({"display": "none"} if section == "methods" else {})
    assert disabled == False
    assert '"className": "hypothesis"' not in encoded(study)
    assert "Hypothesis tests" not in encoded(study)
    if section != "methods":
        assert "finding" not in encoded(study).lower()
        content = encoded(charts)
        assert '"id": "main-chart"' in content
        assert '"id": "secondary-chart"' in content


def test_empty_selection_has_recovery_instructions():
    _, charts, scope, _, disabled = update_dashboard("scoring", [0, 0], "Qatar", "Final")
    assert "0 matches" in scope
    assert "Reset filters" in encoded(charts)
    assert disabled == True


def test_filters_preserve_research_question():
    full = update_dashboard("scoring", [0, 21], "All teams", "All stages")
    filtered = update_dashboard("scoring", [21, 21], "Argentina", "Final")
    assert encoded(full[0]) == encoded(filtered[0])
    assert filtered[2] == "1 match across 1 tournament"
    assert "Linear trend in selection" not in encoded(filtered[1])


def test_host_selection_without_hosts_is_explained():
    _, charts, _, _, _ = update_dashboard("home", [21, 21], "Argentina", "Final")
    assert "Choose matches with host and non-host teams" in encoded(charts)
    # Missing host observations must be JSON null (a chart gap), never NaN.
    json.dumps(charts, cls=PlotlyJSONEncoder, allow_nan=False)


def test_filtered_csv_uses_final_score():
    download = download_matches(1, [21, 21], "Argentina", "Final")
    assert download["filename"] == "world_cup_selected_matches.csv"
    lines = download["content"].splitlines()
    assert len(lines) == 2
    assert ",3,3,6,0," in lines[1]
    assert "France" in lines[1]


def test_dash_update_http_endpoint(client):
    key = next(key for key in app.callback_map if "study-panel.children" in key)
    response = client.post("/_dash-update-component", json={
        "output": key,
        "outputs": [{"id": name, "property": prop} for name, prop in [
            ("study-panel", "children"), ("charts-panel", "children"),
            ("scope-label", "children"), ("filters-panel", "style"),
            ("download-button", "disabled"),
        ]],
        "inputs": [{"id": name, "property": "value", "value": value} for name, value in [
            ("section", "home"), ("year-range", [16, 16]),
            ("team-filter", "South Korea"), ("stage-filter", "All stages"),
        ]],
        "state": [], "changedPropIds": ["section.value"],
    })
    assert response.status_code == 200
    payload = response.get_json()["response"]
    assert payload["scope-label"]["children"] == "7 matches across 1 tournament"
    assert "Do hosts have better match outcomes than non-hosts?" in json.dumps(payload["study-panel"])
    assert "finding" not in json.dumps(payload["study-panel"]).lower()


def test_production_health_and_headers(client):
    response = client.get('/healthz')
    assert response.get_json() == {"status": "ok", "matches": 964, "tournaments": 22, "dataset_version": 2}
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Content-Security-Policy'] == "frame-ancestors 'self'"
    assert not app.server.debug


def test_downloadable_research_evidence_agrees_with_dashboard(client):
    response = client.get('/research-summary.json')
    evidence = response.get_json()
    assert response.status_code == 200
    assert 'attachment' in response.headers['Content-Disposition']
    assert evidence['scope']['matches'] == 964
    for section, result in RESULTS.items():
        assert evidence['questions'][section]['result'] == result
    assert evidence['source']['version'] == 2


@pytest.mark.parametrize('years,team,stage', [
    (None,'All teams','All stages'),([21,0],'All teams','All stages'),
    ([True,21],'All teams','All stages'),([0,21],'unknown','All stages'),
    ([0,21],'All teams','unknown'),
])
def test_invalid_callback_inputs_are_rejected(years,team,stage):
    with pytest.raises(PreventUpdate):
        update_dashboard('scoring',years,team,stage)


def test_empty_download_does_not_export_misleading_data():
    with pytest.raises(PreventUpdate):
        download_matches(1,[0,0],'Qatar','Final')
