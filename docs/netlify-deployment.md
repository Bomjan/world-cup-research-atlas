# Deploy on Netlify

Use the browser dashboard in `web/`. It includes the data and Plotly locally;
filters, charts, and CSV downloads work without a Python server or API.
The Python notebook and Dash app remain available for local research.

## From GitHub

1. In Netlify, select **Add new project → Import an existing project**.
2. Choose GitHub and select **Bomjan/world-cup-research-atlas**, branch **main**.
3. Use the settings from the root `netlify.toml`:

| Setting | Value |
| --- | --- |
| Framework | Other / no framework |
| Base directory | `web` |
| Build command | `node --check dashboard.mjs && node --check model.mjs` |
| Publish directory | `.` (relative to `web`) |
| Environment variables / secrets | None needed; Node version is set in the config |

4. Deploy, then open the assigned `https://…netlify.app` address.

Do not use a Gunicorn start command or point Netlify at the project root as
the publish directory. Only the contents of `web/` belong in the deployed site.

## Direct upload

Extract `netlify-dashboard.zip`, then drag its extracted folder to
[Netlify Drop](https://app.netlify.com/drop). `index.html` must be directly
inside the folder you upload. This upload needs no build command.

The ZIP contains the same files as `web/`, including `_headers`. It does not
contain the notebook, proposal, local environment, or Python server.

## Check the site

Open all four views. Try years, team, and stage filters; download a CSV; then
reset. The full selection should show **964 matches across 22 tournaments**.
The 2022 Argentina final should show **3–3** and download as one match.
Check the layout on a phone and download the research summary.

Run the static browser checks against a hosted site with:

```bash
NETLIFY_URL=https://YOUR-PROJECT.netlify.app npm run test:browser -- --netlify
```

## Update the data

The browser data and Methods text are generated from the verified Python code.
After changing the analysis, source data, or shared dashboard styles, run:

```bash
.venv/bin/python scripts/build-netlify.py
.venv/bin/python -m pytest -q
npm run test:browser -- --netlify
```

Commit the regenerated `web/` files for GitHub-based deployment, or upload the
new ZIP. Netlify does not run the Python exporter during deployment. The
`/healthz` file is a static data summary, rather than a backend health check.

See Netlify's [configuration guide](https://docs.netlify.com/build/configure-builds/file-based-configuration/)
and [base-directory guide](https://docs.netlify.com/build/configure-builds/monorepos/).
