/* Isolated presentation checks. Runtime stays Python; Node is only a QA tool. */
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const AxeBuilder = require('@axe-core/playwright').default;

const root = path.resolve(__dirname, '..');
const results = path.join(root, 'test-results');
fs.mkdirSync(results, { recursive: true });

(async () => {
  const origin = process.env.DASHBOARD_URL || 'http://127.0.0.1:8061';
  const port = new URL(origin).port || '80';
  const checks = [];
  let server;
  let browser;
  let logs = '';
  if (!process.env.DASHBOARD_URL) {
    server = spawn(path.join(root, '.venv/bin/gunicorn'), ['--config', 'gunicorn.conf.py', 'app:server', '--bind', `127.0.0.1:${port}`], { cwd: root });
    server.stdout.on('data', data => { logs += data; });
    server.stderr.on('data', data => { logs += data; });
  }
  try {
    for (let attempt = 0; attempt < 100; attempt++) {
      try { if ((await fetch(origin)).ok) break; } catch {}
      if (server && server.exitCode !== null) throw new Error(logs);
      if (attempt === 99) throw new Error(`Server did not become ready. ${logs}`);
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    const page = await context.newPage();
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('response', response => { if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`); });
    await page.goto(origin, { waitUntil: 'networkidle' });
    const selectSection = async section => {
      await page.locator(`#section input[value="${section}"]`).check();
      await page.waitForFunction(value => {
        const input = document.querySelector(`#section input[value="${value}"]`);
        return input?.checked;
      }, section);
      await page.getByRole('heading', { name: {scoring:'Scoring trends',home:'Home advantage',balance:'Competitive balance',methods:'Methods & data'}[section], exact:true }).waitFor();
      await page.waitForFunction(() => !document.querySelector('[data-dash-is-loading="true"]'));
    };
    const settleCharts = async () => {
      await page.waitForFunction(() => document.querySelectorAll('.dash-graph').length >= 2 && [...document.querySelectorAll('.dash-graph')].every(graph => {
        const svg = graph.querySelector('.main-svg');
        return svg && svg.getBoundingClientRect().width <= graph.getBoundingClientRect().width + 2 && svg.getBoundingClientRect().height >= 200;
      }));
    };
    const choose = async (id, value) => {
      await page.locator(`#${id}`).selectOption({ label: value });
    };
    const dragThumb = async (name, toward) => {
      const source = page.getByRole('slider', { name, exact: true });
      await source.scrollIntoViewIfNeeded();
      const a = await source.boundingBox();
      const b = await page.getByRole('slider', { name: toward, exact: true }).boundingBox();
      await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
      await page.mouse.down();
      await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 18 });
      await page.mouse.up();
    };
    await page.locator('#main-chart .main-svg').first().waitFor();
    for (const [section, title] of [
      ['scoring', 'Scoring trends'], ['home', 'Home advantage'],
      ['balance', 'Competitive balance'], ['methods', 'Methods & data'],
    ]) {
      await selectSection(section);
      await page.getByRole('heading', { name: title, exact: true }).waitFor();
      assert.equal(await page.locator('.finding').count(), 0, 'Study Finding section is still present');
      if (section !== 'methods') {
        await page.locator('#main-chart .main-svg').first().waitFor();
        const graph = await page.locator('#main-chart').boundingBox();
        assert.ok(graph.height >= 300, 'Main chart is clipped');
        await settleCharts();
      }
      await page.screenshot({ path: path.join(results, `${section}-desktop.png`), fullPage: true });
      assert.equal(await page.locator('.hypothesis').count(), 0, 'Hypothesis statement is still present');
      assert.equal(await page.getByRole('heading', { name: 'Hypothesis tests', exact: true }).count(), 0);
      assert.equal(/p-value|permutation test|paired t-test|H[₀₁]/i.test(await page.locator('body').innerText()), false, 'Statistical tests are still shown');
      const accessibility = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
      fs.writeFileSync(path.join(results, `${section}-accessibility.json`), JSON.stringify(accessibility.violations, null, 2));
      assert.deepEqual(accessibility.violations.map(v => ({ id: v.id, impact: v.impact, targets: v.nodes.map(n => n.target) })), [], `${section} accessibility violations`);
    }
    checks.push('All four research sections and chart dimensions');
    checks.push('WCAG A/AA automated accessibility scans pass for all four views');
    checks.push('Hypothesis statements and statistical test panels are absent');
    await selectSection('scoring');
    await page.locator('#main-chart .main-svg').first().waitFor();
    const studyResults = await (await page.request.get(`${origin}/research-summary.json`)).json();
    await dragThumb('Minimum', 'Maximum');
    await page.getByText('64 matches across 1 tournament', { exact: true }).waitFor();
    await choose('team-filter', 'Argentina');
    await page.getByText('7 matches across 1 tournament', { exact: true }).waitFor();
    await choose('stage-filter', 'Final');
    await page.getByText('1 match across 1 tournament', { exact: true }).waitFor();
    const filteredResults = await (await page.request.get(`${origin}/research-summary.json`)).json();
    assert.deepEqual(filteredResults.questions, studyResults.questions, 'Filtering changed the full-study inference');
    await page.waitForFunction(() => {
      const plot = document.querySelector('#main-chart .js-plotly-plot');
      const series = plot?.data?.find(trace => trace.name === 'Goals per match');
      return series?.x?.length === 1 && series.x[0] === 2022;
    });
    await page.getByText('Selected matches', { exact: true }).click();
    await page.getByRole('cell', { name: '3 – 3', exact: true }).waitFor();
    const downloadPending = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Download CSV', exact: true }).click();
    const download = await downloadPending;
    const csv = fs.readFileSync(await download.path(), 'utf8');
    assert.ok(csv.includes(',3,3,6,0,'), 'CSV does not contain the final on-pitch score');
    assert.equal(csv.trim().split('\n').length, 2);
    checks.push('Year/team/stage filtering, match inspection, and real CSV download');
    await page.getByRole('button', { name: 'Reset filters', exact: true }).click();
    await page.getByText('964 matches across 22 tournaments', { exact: true }).waitFor();
    await dragThumb('Maximum', 'Minimum');
    await choose('team-filter', 'Qatar');
    await page.getByText('No matches found', { exact: true }).waitFor();
    assert.ok(await page.getByRole('button', { name: 'Download CSV', exact: true }).isDisabled());
    await page.getByRole('button', { name: 'Reset filters', exact: true }).click();
    await page.getByText('964 matches across 22 tournaments', { exact: true }).waitFor();
    checks.push('Empty selection, disabled download, and reset recovery');
    await page.getByRole('slider', { name: 'Minimum', exact: true }).press('ArrowRight');
    await page.getByText('946 matches across 21 tournaments', {exact:true}).waitFor();
    await page.getByRole('slider', {name:'Minimum',exact:true}).press('ArrowRight');
    await page.waitForFunction(() => document.querySelector('[role="slider"][aria-label="Minimum"]').getAttribute('aria-valuetext') === '1938');
    await page.getByRole('slider', {name:'Minimum',exact:true}).press('ArrowRight');
    await page.waitForFunction(() => document.querySelector('[role="slider"][aria-label="Minimum"]').getAttribute('aria-valuetext') === '1950');
    await page.getByRole('button', {name:'Reset filters',exact:true}).click();
    await page.getByText('964 matches across 22 tournaments', {exact:true}).waitFor();
    checks.push('Keyboard operation of the tournament-year slider');
    fs.writeFileSync(path.join(results, 'controls.html'), await page.locator('#filters-panel').innerHTML());
    for (const [width, height, name] of [[1366, 768, 'laptop'], [1024, 768, 'tablet'], [390, 844, 'mobile']]) {
      await page.setViewportSize({ width, height });
      for (const section of ['scoring', 'home', 'balance', 'methods']) {
        await selectSection(section);
        await page.getByRole('heading', { name: {scoring:'Scoring trends',home:'Home advantage',balance:'Competitive balance',methods:'Methods & data'}[section], exact:true }).waitFor();
        if (section !== 'methods') {
          await page.locator('#main-chart .main-svg').first().waitFor();
          await settleCharts();
        }
        await page.screenshot({ path: path.join(results, `${section}-${name}.png`), fullPage: true });
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
        assert.equal(overflow, false, `${section} overflows horizontally at ${width}px`);
      }
      checks.push(`All four views fit ${name} (${width}px); Plotly SVGs resize within their containers`);
    }
    await page.setViewportSize({ width: 1440, height: 1000 });
    await selectSection('scoring');
    await settleCharts();
    fs.writeFileSync(path.join(results, 'navigation.html'), await page.locator('#section').innerHTML());
    const health = await page.request.get(`${origin}/healthz`);
    assert.equal(health.status(), 200);
    assert.equal((await health.json()).matches, 964);
    const summary = await page.request.get(`${origin}/research-summary.json`);
    assert.equal((await summary.json()).questions.scoring.result.n, 22);
    checks.push('Production Gunicorn server, health check, and downloadable research summary');
    assert.deepEqual(errors, [], 'Browser console or HTTP errors');
    checks.push('No browser JavaScript errors or failed HTTP responses');
    fs.writeFileSync(path.join(results, 'browser-checks.json'), JSON.stringify({ status: 'passed', checks }, null, 2));
    console.log(JSON.stringify({ status: 'passed', checks }, null, 2));
  } catch (error) {
    if (browser) {
      const page = browser.contexts()[0]?.pages()[0];
      if (page) {
        await page.screenshot({ path: path.join(results, 'failure.png'), fullPage: true }).catch(() => {});
        fs.writeFileSync(path.join(results, 'failure.html'), await page.content());
      }
    }
    throw error;
  } finally {
    if (browser) await browser.close();
    if (server) server.kill('SIGTERM');
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
