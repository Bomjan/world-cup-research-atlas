/* Exercise the deployable static folder with no Dash or Python server. */
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const AxeBuilder = require('@axe-core/playwright').default;
const root = path.resolve(__dirname, '../web');
const results = path.resolve(__dirname, '../test-results/netlify');
fs.mkdirSync(results, { recursive: true });
let server, browser;

(async () => {
  let origin = process.env.NETLIFY_URL;
  if (!origin) {
    server = http.createServer((req, res) => {
      const relative = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
      const file = path.resolve(root, '.' + (relative === '/' ? '/index.html' : relative));
      if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) { res.writeHead(404).end(); return; }
      const mime = { '.html': 'text/html', '.mjs': 'text/javascript', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json' };
      res.setHeader('Content-Type', mime[path.extname(file)] || 'application/octet-stream');
      fs.createReadStream(file).pipe(res);
    });
    await new Promise((resolve, reject) => { server.once('error', reject); server.listen(8062, '127.0.0.1', resolve); });
    origin = 'http://127.0.0.1:8062';
  }
  browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  const errors = [], requests = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400) errors.push(`${r.status()} ${r.url()}`); });
  page.on('request', r => requests.push(r.url()));
  page.setDefaultTimeout(15000);
  const settle = async () => page.waitForFunction(() => document.querySelector('#charts-panel').getAttribute('aria-busy') === 'false');
  const section = async value => {
    await page.locator(`#nav-${value}`).check(); await settle();
    await page.getByRole('heading', { name: { scoring: 'Scoring trends', home: 'Home advantage', balance: 'Competitive balance', methods: 'Methods & data' }[value], exact: true }).waitFor();
  };
  const scope = text => page.getByText(text, { exact: true }).waitFor();
  const range = async (id, value) => {
    await page.locator(`#${id}`).fill(String(value));
    await page.locator(`#${id}`).dispatchEvent('input'); await settle();
  };
  await page.goto(origin, { waitUntil: 'networkidle' }); await settle();
  await scope('964 matches across 22 tournaments');
  for (const value of ['scoring', 'home', 'balance', 'methods']) {
    await section(value);
    assert.equal(/Study Finding|Hypothesis tests|p-value|paired t-test|H[₀₁]/i.test(await page.locator('body').innerText()), false);
    const violations = (await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze()).violations;
    fs.writeFileSync(path.join(results, `${value}-accessibility.json`), JSON.stringify(violations, null, 2));
    assert.deepEqual(violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), [], `${value}: accessibility`);
    await page.screenshot({ path: path.join(results, `${value}-desktop.png`), fullPage: true });
  }
  await section('scoring');
  const trace = await page.locator('#main-chart').evaluate(p => p.data.find(t => t.name === 'Goals per match'));
  assert.equal(trace.x.length, 22);
  assert.ok(Math.abs(trace.y[trace.x.indexOf(1954)] - 140 / 26) < 1e-12);
  await range('year-min', 21); await scope('64 matches across 1 tournament');
  await page.locator('#team-filter').selectOption('Argentina'); await scope('7 matches across 1 tournament');
  await page.locator('#stage-filter').selectOption('Final'); await scope('1 match across 1 tournament'); await settle();
  assert.equal(await page.locator('#main-chart').evaluate(p => p.data.some(t => t.name === 'Linear trend in selection')), false);
  await page.getByText('Selected matches', { exact: true }).click();
  await page.getByRole('cell', { name: '3 – 3', exact: true }).waitFor();
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download CSV' }).click();
  const download = await downloadPromise;
  const csv = fs.readFileSync(await download.path(), 'utf8');
  assert.equal(csv.trim().split('\n').length, 2); assert.ok(csv.includes(',3,3,6,0,'));
  await section('home');
  await page.getByText('Choose matches with host and non-host teams.', { exact: true }).waitFor();
  assert.equal(await page.locator('#secondary-chart').evaluate(p => p.data.find(t => t.name === 'Host teams').y[0]), null);
  await page.getByRole('button', { name: 'Reset filters' }).click(); await scope('964 matches across 22 tournaments'); await settle();
  assert.equal(await page.locator('#main-chart').evaluate(p => p.data.reduce((sum, t) => sum + t.customdata[1], 0)), 121);
  await section('scoring'); await range('year-max', 0);
  await page.locator('#team-filter').selectOption('Qatar'); await scope('0 matches across 0 tournaments'); await settle();
  await page.getByText('No matches found', { exact: true }).waitFor();
  assert.ok(await page.getByRole('button', { name: 'Download CSV' }).isDisabled());
  await page.getByRole('button', { name: 'Reset filters' }).click(); await scope('964 matches across 22 tournaments');
  await page.locator('#year-min').press('ArrowRight'); await scope('946 matches across 21 tournaments');
  await page.locator('#year-min').press('ArrowRight'); await page.locator('#year-min').press('ArrowRight');
  assert.equal(await page.locator('#year-min').getAttribute('aria-valuetext'), '1950');
  await page.getByRole('button', { name: 'Reset filters' }).click(); await scope('964 matches across 22 tournaments');
  for (const width of [1366, 1024, 390]) {
    await page.setViewportSize({ width, height: 900 });
    for (const value of ['scoring', 'home', 'balance', 'methods']) {
      await section(value);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, `${value}: horizontal overflow at ${width}`);
      if (value !== 'methods') await page.waitForFunction(() => [...document.querySelectorAll('.plot')].every(p => p.querySelector('.main-svg')?.getBoundingClientRect().width <= p.getBoundingClientRect().width + 2));
      await page.screenshot({ path: path.join(results, `${value}-${width}.png`), fullPage: true });
    }
  }
  const evidence = await (await page.request.get(`${origin}/research-summary.json`)).json();
  assert.equal(evidence.scope.matches, 964);
  assert.ok(requests.every(url => new URL(url).origin === new URL(origin).origin || url.startsWith('blob:')), 'External runtime request');
  assert.ok(requests.every(url => !url.includes('_dash')), 'Dash backend request');
  assert.deepEqual(errors, []);
  const report = { status: 'passed', checks: ['Static hosting without a Python backend or external CDN', 'Four views and WCAG A/AA accessibility', 'Python-equivalent scores, trends, host outcomes, filters, and CSV downloads', 'Empty selection, reset, and keyboard year selection', 'Desktop, laptop, tablet, and mobile chart sizing', 'Research-summary download; no browser or HTTP errors'] };
  fs.writeFileSync(path.join(results, 'browser-checks.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
})().catch(async error => {
  if (browser) await browser.contexts()[0]?.pages()[0]?.screenshot({ path: path.join(results, 'failure.png'), fullPage: true }).catch(() => {});
  console.error(error); process.exitCode = 1;
}).finally(async () => {
  if (browser) await browser.close();
  if (server) await new Promise(resolve => server.close(resolve));
});
