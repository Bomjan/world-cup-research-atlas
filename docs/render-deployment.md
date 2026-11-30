# Deploy on Render

The root `render.yaml` sets up one free Python web service in Singapore.
It installs the production lock, checks dependencies and app startup, then
runs Gunicorn. `.python-version` selects Python 3.12. No database, disk,
Kaggle account, or secrets are needed.

## Deploy

1. Push this project to your GitHub or GitLab repository. Include
   `render.yaml`, `.python-version`, `requirements-lock.txt`,
   `gunicorn.conf.py`, the Python source files, `assets/`, and `data/`.
   Keep `.venv/`, `.env`, `node_modules/`, and `test-results/` out of Git.
2. Sign in at [Render](https://dashboard.render.com/). Select **New → Blueprint**
   and connect your repository.
3. Select the branch containing `render.yaml`. Review the service and confirm
   that its plan is **Free**, then deploy.
4. Wait for **Live** and open the assigned `https://…onrender.com` address.
   Later commits to the selected branch deploy automatically.

The folder must be a Git repository hosted on GitHub or GitLab before Render
can connect it. The service name may receive a suffix in its public URL.

## Manual setup

If using **New → Web Service**, select **Python 3**, even though the project
also includes a Dockerfile. Use these values:

| Setting | Value |
| --- | --- |
| Name | `world-cup-research-atlas` |
| Region | Singapore |
| Root directory | Leave empty when the project is at the repository root |
| Plan | Free |
| Build command | Copy `buildCommand` from `render.yaml` as one line |
| Start command | `gunicorn --config gunicorn.conf.py app:server` |
| Health check path | `/healthz` |
| Environment variables | Copy the four `envVars` from `render.yaml` |

Leave `PORT` unset: Render supplies it. Keep `.python-version` at the repository
root; if you already set `PYTHON_VERSION` in Render, remove that override so
the file controls the version.

## Check the live app

- Open `/healthz`: expect `status: "ok"`, `matches: 964`, and `tournaments: 22`.
- Visit all four views; try the year, team, and stage filters, then reset.
- Download the match CSV and research summary.
- Check the dashboard on a phone or narrow browser window.

For the full browser checks, run this locally with the live URL:

```bash
DASHBOARD_URL=https://YOUR-SERVICE.onrender.com npm run test:browser
```

Wait for the service to wake up before running the browser checks.

## Before presenting

Free services sleep after 15 minutes without traffic and can take about a
minute to wake. Open the dashboard several minutes before presenting and
check the filters. Keep the local app available as a backup. A paid service
avoids idle sleep; changing the plan is optional.

If deployment fails, read the first error in Render's build or runtime logs.
A missing CSV or checksum error means the `data/` files were omitted or changed.
If a worker runs out of memory, confirm `WEB_CONCURRENCY=1` and both numerical
thread limits are `1` before considering a larger instance.

See Render's [Blueprint reference](https://render.com/docs/blueprint-spec),
[Python version settings](https://render.com/docs/python-version), and
[free-service limits](https://render.com/docs/free).
