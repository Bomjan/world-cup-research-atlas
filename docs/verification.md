# Presentation and deployment verification

Reviewed on 30 November 2026.

## Verified

- **37 Python tests passed**, covering preparation, host matching, score semantics,
  hypothesis inference, notebook consistency, filters, downloads, HTTP callbacks,
  health checks, and production configuration.
- **All four views passed automated WCAG A/AA scans** using axe-core. This is an
  automated check, not a claim of complete accessibility certification.
- **Real browser checks passed** against Gunicorn using the production configuration
  and its default two workers. The checks covered:
  - All four research sections and chart dimensions.
  - WCAG A/AA automated accessibility scans pass for all four views.
  - Year/team/stage filtering, match inspection, and real CSV download.
  - Empty selection, disabled download, and reset recovery.
  - Keyboard operation of the tournament-year slider.
  - All four views fit laptop (1366px); Plotly SVGs resize within their containers.
  - All four views fit tablet (1024px); Plotly SVGs resize within their containers.
  - All four views fit mobile (390px); Plotly SVGs resize within their containers.
  - Production Gunicorn server, health check, and downloadable research summary.
  - No browser JavaScript errors or failed HTTP responses.
- Desktop screenshots were inspected. Responsive checks covered 1366px laptops,
  1024px tablets, and 390px mobile screens, including Plotly SVG dimensions.
- All **36 pinned production releases** were confirmed available on PyPI.
- The complete lock installed into a fresh Python virtual environment; dependency
  validation and Gunicorn configuration validation passed there.
- An **OSV query for the 36 Python production package versions returned no known
  vulnerability records** on the review date. This does not cover every possible
  vulnerability or independently audit bundled JavaScript.
- The notebook was re-executed: **47 code cells and 9 charts**, with no execution
  errors. Its stored statistical results match the dashboard's shared analysis.
- The original dataset checksum is checked at startup; no raw CSV values changed.

## Corrections made during review

- Fixed navigation inputs overlapping other navigation items.
- Gave charts explicit container heights and checked resizing inside the visible
  containers, rather than relying on document overflow checks alone.
- Replaced problematic controls with native Bootstrap form controls, improved
  contrast, and added a persistent active-section indication.
- Changed the year slider to step through valid tournament editions. Its visible
  tooltips and accessible value text still show actual years. Keyboard checks
  cover the historical gap from 1938 to 1950.
- Used permutation inference for the two trend questions and BCa bootstrap
  intervals after residual diagnostics showed skew. The notebook, methods view,
  research-summary export, and documentation now use the same definitions.
- Added production dependency locking, port/concurrency configuration, a health
  endpoint, request limits, response headers, a non-root Docker configuration,
  a Procfile, and GitLab verification CI.

## Remaining deployment limitation

The Docker build was attempted but the local executor could not access the Docker
Desktop daemon socket. **The Docker image has not been build-verified.** The
Gunicorn deployment path was exercised successfully in the browser and validated
in a fresh Python environment. No online deployment was performed.

Restart an already-running local instance to load the updated Python code. Use
the README's production command for deployment, and check the hosted `/healthz`
endpoint after release. The original proposal's FastAPI/Streamlit technology
references should be reconciled in the final report with the implemented Dash
stack.

## Reproduce

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
.venv/bin/python -m gunicorn --config gunicorn.conf.py --check-config app:server
npm ci
npx playwright install chromium
npm run test:browser
```

Browser reports and screenshots are generated in the ignored `test-results/`
directory. The tutor walkthrough is in [presentation.md](presentation.md).

## Plain-language review

Dashboard findings were shortened by 24–30%; Methods text by 39%. Research
questions, numerical results, hypotheses, confidence intervals, p-values, and
test assumptions are preserved. Longer method notes are expandable. All 37
Python tests, browser flows, and automated accessibility scans passed again.

## Chart-first layout

Removed the Study Finding panel from all three research views. Shortened the
questions, labels, and chart notes. Statistical results remain in Methods & data
and the research-summary download. All 37 Python tests, browser flows, and
automated accessibility scans passed after this change.

## Dashboard test sections removed

Removed hypothesis statements and statistical test panels from the dashboard.
Methods & data now covers the dataset, definitions, and limitations. The
notebook and research-summary download retain the statistical analysis.
All 37 Python tests, browser flows, and automated accessibility scans passed.

## Render preparation

Added `render.yaml` and `docs/render-deployment.md` for a free Python service
in Singapore. The Blueprint passed validation against Render's published JSON
schema. The production-only environment satisfies the lock and passes
`pip check`; Gunicorn accepts the Render settings with `PORT=10000`, one worker,
two request threads, and one thread per numerical library. A local startup and
chart-generation check peaked at 175.6 MiB; this is not a hosted load test.
All 37 Python tests and the standard production browser/accessibility checks
passed. The browser run with prefixed Render environment variables was blocked
by local socket permissions; the standard browser command passed. No Render
service has been created and no hosted URL has been checked yet.

## Netlify browser version

Added a self-contained HTML/CSS/JavaScript dashboard in `web/`, the root
`netlify.toml`, an upload ZIP, and `docs/netlify-deployment.md`. It serves only
static files; Plotly, prepared data, and Methods text are bundled locally. The
Python exporter uses the same checked CSV and Dash definitions. Browser summary,
host comparisons, and trend calculations agree with Python for all 22 individual
tournaments, the full study, and six filtered selections. Shootout matches remain
draws on the pitch, and team filters retain both match participants.

All 40 Python tests passed. Browser tests passed for all four views, CSV and
summary downloads, no-host and empty selections, reset, keyboard year controls,
and desktop/laptop/tablet/mobile sizing. All four views passed automated WCAG
A/AA checks, with no browser or HTTP errors. Runtime requests stayed on the same
origin, with no Dash API requests or external CDN calls. ZIP integrity and every
packaged byte were checked against `web/`. No Netlify deployment has been made;
the assigned hosted URL still needs a release check.
