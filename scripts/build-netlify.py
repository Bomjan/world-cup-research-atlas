"""Export the verified Python data and local assets for the browser dashboard."""

from pathlib import Path
import html
import json
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import plotly
from app import MATCHES, QUALITY, YEARS, TEAMS, STAGES, methods_panel, server

WEB = ROOT / "web"


def render(component):
    if component is None:
        return ""
    if isinstance(component, (list, tuple)):
        return "".join(map(render, component))
    if not hasattr(component, "to_plotly_json"):
        return html.escape(str(component))
    node = component.to_plotly_json()
    props = node["props"]
    attrs = "".join(
        f' {"class" if key == "className" else key}="{html.escape(str(props[key]), quote=True)}"'
        for key in ("className", "href", "target", "rel") if key in props
    )
    return f'<{node["type"].lower()}{attrs}>{render(props.get("children"))}</{node["type"].lower()}>'


def build():
    (WEB / "assets").mkdir(parents=True, exist_ok=True)
    for name in ("00-bootstrap.min.css", "10-dashboard.css", "pitch.svg"):
        shutil.copyfile(ROOT / "assets" / name, WEB / "assets" / name)
    shutil.copyfile(Path(plotly.__file__).parent / "package_data" / "plotly.min.js",
                    WEB / "assets" / "plotly.min.js")
    columns = ["match_id", "world_cup_year", "date", "team1", "team2", "stage", "host_country",
               "goals_team1", "goals_team2", "total_goals", "absolute_goal_difference",
               "host_is_team1", "host_is_team2", "result_method"]
    records = json.loads(MATCHES[columns].assign(date=MATCHES.date.dt.strftime("%Y-%m-%d")).to_json(orient="records"))
    payload = {"matches": records, "quality": QUALITY, "years": YEARS, "teams": TEAMS,
               "stages": STAGES, "columns": columns, "methods": render(methods_panel())}
    (WEB / "data.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with server.test_client() as client:
        (WEB / "research-summary.json").write_bytes(client.get("/research-summary.json").data)
        (WEB / "healthz").write_bytes(client.get("/healthz").data)
    bundle = ROOT / "netlify-dashboard.zip"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(WEB.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(WEB))
    print(f"Exported {len(records)} matches and {len(YEARS)} tournaments to web/ and {bundle.name}")


if __name__ == "__main__":
    build()
