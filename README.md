# World Cup Research Atlas

An interactive dashboard for the CSA202 project **FIFA World Cup Analytics
(1930–2022): Scoring Trends, Home Advantage, and Competitive Balance**.

Three research views show questions, filters, and charts.
**Methods & data** covers the dataset, definitions, and limitations.
Hypothesis tests remain in the notebook and research-summary download.

**Netlify:** Deploy the self-contained browser dashboard in `web/` using
[netlify.toml](netlify.toml). Follow the [Netlify guide](docs/netlify-deployment.md),
or upload the extracted `netlify-dashboard.zip` folder. No backend is needed for
this version. The Dash app remains available below for local use or Render.

## Run locally

Python 3.12 is the verified interpreter. From this project folder:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python main.py
```

Open **http://127.0.0.1:8050**. The environment in this workspace already has the
dependencies installed, so you can run the final command directly. PyCharm's
existing `main` Run configuration also launches the dashboard using the project's
`.venv` interpreter. Stop the server with Ctrl+C.

`requirements.txt` contains the dashboard dependencies. `requirements-dev.txt`
adds notebook and test tools. `requirements-lock.txt` pins the entire production
dependency tree. The dashboard bundles its CSS, charts, and dataset and
does not request Kaggle data or external CDN assets at runtime.

## Explore

- **Scoring trends:** tournament goal averages, long-term trend, and goal distribution.
- **Home advantage:** host/non-host outcome shares and tournament-level outcome scores.
- **Competitive balance:** average absolute goal margins and the shares of draws,
  one-goal matches, and wider margins.
- **Methods & data:** source, exclusions, definitions, and limitations.

Year range, team, and stage filters change the descriptive charts and selected
match table. **Notebook tests use all 22 tournaments.** A team
filter selects matches involving that team; home-advantage charts retain both
participants in those matches. Reset restores the full selection. Download CSV
exports the selected matches and canonical scores.
The footer also offers a **research summary** download containing all three
questions, test results, definitions, source provenance, and limitations. The
browser's Print command produces a cleaner view with navigation and controls
removed.

## Dataset and preparation

Source: [FIFA World Cup All Matches (1930–2026), Laxmikanta Roy, Kaggle](https://www.kaggle.com/datasets/laxmikantaroy/fifa-world-cup-all-matches-19302026),
**version 2**. The original CSV is included in `data/`. `data/provenance.json`
records its SHA-256 checksum. It has 1,069 rows and 23 columns.

`analysis.prepare_matches`:

1. Keeps 1930–2022, excluding 104 records from 2026.
2. Excludes the unplayed 1938 Sweden–Austria walkover, leaving **964 matches**.
3. Validates IDs, dates, score availability, non-negative integer scores, and
   cumulative extra-time scores.
4. Uses full-time scores for ordinary matches and replaces them with cumulative
   extra-time scores for matches that reached extra time. Shootout kicks are
   excluded. This gives **2,720 goals**, compared with 2,649 at 90 minutes.
5. Ignores the inconsistent raw `total_goals_team1/2` fields. A discrepancy with
   90-minute scores alone is not proof of an error, because extra time can change
   the result.
6. Recognises joint hosts and USA / United States aliases, giving **121 host
   matches**. Historically distinct national teams remain separate.
7. Combines equivalent third-place stage names and retains historical rounds.

High-scoring matches remain in the data. The original CSV is never rewritten.
`load_matches()` returns the prepared data and a quality summary.

## Statistical methods

All primary tests use **tournament units**, with equal weight for each of the 22
tournaments. Match-level observations and the two sides of a match are not
treated as independent units in the hypothesis tests.

| Question | Primary method | Effect |
| --- | --- | --- |
| Scoring | Two-sided permutation test of Pearson correlation between tournament mean goals and year | Estimated linear change in goals per match per decade |
| Hosts | One-sided paired t-test of tournament host minus non-host mean outcome scores | Percentage-point difference |
| Balance | Two-sided permutation test of Pearson correlation between tournament mean absolute goal difference and year | Estimated linear change in goal margin per decade |

For host outcomes, win = 1, draw = 0.5, loss = 0. Shootout matches count as draws
on the pitch. For each tournament, mean host and non-host outcome scores are
calculated before pairing their difference. RQ2's null is a mean difference at
most zero; the alternative is a positive difference.

The significance level is 0.05. Holm correction is applied across the three
primary p-values. Trend intervals use BCa bootstrap of tournament pairs (19,999
resamples). Host intervals use the paired-difference t distribution. All displayed
95% intervals are unadjusted. Correlation tests use 49,999 permutations, with
SciPy's conservative +1 correction. All resampling uses seed 2026.
Spearman correlation, 90-minute scores, and exclusion of 1954 are exploratory
sensitivity checks; their p-values are unadjusted.

The scoring and margin regression residuals are skewed (Shapiro–Wilk p = 0.012
and 0.020), motivating permutation inference and bootstrap uncertainty rather
than relying on normal regression residuals. The permutation and bootstrap
methods assume independent, exchangeable tournament units. The host paired
differences require approximate normality for their t-test. Repeated teams, format changes, team strength, host
selection, and opponent quality limit interpretation. Home advantage is an
association, not a causal estimate. Goal margins measure closeness of scorelines,
not every dimension of competitive balance. Secondary-source records have not
all been independently verified.

Implementation references: [Dash callbacks](https://dash.plotly.com/basic-callbacks),
[Dash Bootstrap Components](https://www.dash-bootstrap-components.com/), and
[SciPy permutation tests](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html),
and [BCa bootstrap](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html).

A source spot-check reconciles the 2022 edition to **172 goals in 64 matches**,
matching [FIFA's 2022 annual report](https://publications.fifa.com/en/annual-report-2022/tournaments-and-events/fifa-world-cup-qatar-2022/fifa-world-cup-qatar-2022-in-numbers).
This spot-check does not independently validate every match in the dataset.

## Notebook and project structure

```text
analysis.py           Shared preparation, filtering, aggregation, and tests
charts.py             Plotly chart builders
app.py                Dash layout, callbacks, methods, and CSV downloads
main.py               Entry point for the existing PyCharm Run configuration
assets/               Local Bootstrap stylesheet, custom CSS, and pitch mark
data/                 Original version-2 CSV and provenance
notebook.ipynb        Executed research notebook using the shared analysis
notebook.html         Original HTML export, retained as the source artifact
proposal.pdf          Original research proposal
tests/                Data integrity and Dash HTTP/callback checks
web/                  Netlify dashboard, prepared data, and local Plotly assets
netlify.toml          Netlify build and publish settings
```

The notebook now imports the shared preparation and hypothesis-test functions.
Open it with the **Python 3 (dashboard-dav)** kernel to reproduce the analysis.

The chosen dashboard stack is **Dash, Plotly, Bootstrap components, Pandas,
NumPy, and SciPy**. The proposal's conflicting FastAPI/Streamlit dashboard
references should be updated to match this implementation; the original PDF is
preserved.

The Netlify version uses **HTML, CSS, JavaScript, and Plotly.js**, with data
exported from the same Python analysis. Browser calculations are checked against
Python for all tournaments and representative filtered selections.

## Verification

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
npm ci
npx playwright install chromium
npm run test:browser
```

Checks cover score reconciliation, cumulative extra time, shootouts, joint hosts,
country aliases, pairing, Holm correction, data validation, filters, all research
views, empty selections, downloads, static assets, and the Dash update endpoint.

Node is only used for development checks; it is not part of the Python deployment.
The browser script launches an isolated Gunicorn instance on port 8061 and stops
it afterwards. It checks the actual controls, downloads, chart sizing, responsive
views, console errors, and automated WCAG A/AA accessibility. Reports and
screenshots are written to the ignored `test-results/` directory. Set
`DASHBOARD_URL` to test an already-running local or deployed instance instead.

The source CSV checksum is verified at startup. A changed or missing dataset
prevents startup instead of serving mismatched findings. Production requests are
size-limited, callback inputs are validated, and response headers prevent MIME
sniffing and unwanted framing.

## Deployment

For Netlify, follow the [Netlify deployment guide](docs/netlify-deployment.md).
Only `web/` is published; the Python app and notebook stay in the repository.

For Render, use the included [render.yaml](render.yaml) and follow the
[Render deployment guide](docs/render-deployment.md). It configures a free
Python service with one worker, health checks, and automatic deploys.

Deploy the project as one Python web service with the `data/` and `assets/`
directories included. Install the complete production lock, then start Gunicorn:

```bash
python -m pip install -r requirements-lock.txt
gunicorn --config gunicorn.conf.py app:server
```

`gunicorn.conf.py` reads the host's `PORT` environment variable (default 8050),
`WEB_CONCURRENCY` (default 2), and `GUNICORN_THREADS` (default 2). It sets a
60-second worker timeout and logs to stdout/stderr. `Procfile` uses the same
command. Choose Python **3.12** and configure the host's health check to
**`/healthz`**. A healthy response reports 964 matches and 22 tournaments.

For container hosting:

```bash
docker build -t world-cup-atlas .
docker run --rm -p 8050:8050 world-cup-atlas
```

The container runs as an unprivileged user and checks `/healthz`. A GitLab CI job
runs the Python tests, dependency validation, and Gunicorn configuration check.
No database or Kaggle credentials are required. Hosting must provide HTTPS.

See [the presentation guide](docs/presentation.md) for the tutor walkthrough and
interpretation notes. No online deployment has been created.
