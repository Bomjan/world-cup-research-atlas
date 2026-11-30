const { spawnSync } = require('node:child_process');
const path = require('node:path');
const checks = process.argv.includes('--netlify') ? ['check-netlify.cjs'] : ['check-dashboard.cjs', 'check-netlify.cjs'];
for (const check of checks) {
  const result = spawnSync(process.execPath, [path.join(__dirname, check)], { stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status || 1);
}
