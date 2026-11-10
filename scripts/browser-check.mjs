// Real Edge browser smoke test. See docs/pipeline-demo.md for optional setup.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { chromium } from '../instance/browser-check/node_modules/playwright-core/index.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const python = path.join(root, '.venv', 'Scripts', 'python.exe');
const server = spawn(python, ['scripts/demo_pipeline.py', '--port', '0', '--require-ml'],
  { cwd: root, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
let browser;
let output = '';
try {
  const base = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`Demo startup timed out: ${output}`)), 180_000);
    const read = chunk => {
      output += chunk.toString();
      const match = output.match(/3\. Open (http:\/\/127\.0\.0\.1:\d+)/);
      if (match) { clearTimeout(timer); resolve(match[1]); }
    };
    server.stdout.on('data', read);
    server.stderr.on('data', read);
    server.once('error', error => { clearTimeout(timer); reject(error); });
    server.once('exit', code => { clearTimeout(timer); reject(new Error(`Demo exited ${code}: ${output}`)); });
  });
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(base);
  async function count(expected) {
    await page.waitForFunction(value => {
      const cards = [...document.querySelectorAll('.metric')];
      return document.getElementById('dashboard-status')?.textContent.startsWith('Updated')
        && cards.some(card => card.querySelector('.metric-label')?.textContent === 'DNS Requests'
        && card.querySelector('.metric-value')?.textContent === String(value));
    }, expected);
  }
  await count(100);
  assert.equal(await page.getByRole('button', { name: /Settings/ }).count(), 0);
  const now = Math.floor(Date.now() / 1000) + 1;
  const knownSummary = await (await page.request.get(`${base}/api/summary?start=${now - 86400}&end=${now}&exclude_unknown=true`)).json();
  const unknownFilter = page.getByRole('checkbox', { name: 'Hide Unknown' });
  await unknownFilter.check();
  await count(knownSummary.total_dns_requests);
  await page.reload();
  assert.ok(await unknownFilter.isChecked());
  await count(knownSummary.total_dns_requests);
  await unknownFilter.uncheck();
  await count(100);
  async function chartCount(expected) {
    await page.waitForFunction(total => [...document.querySelectorAll('.traffic-chart circle title')]
      .reduce((sum, title) => sum + Number(title.textContent.split(' ')[0].replaceAll(',', '')), 0) === total, expected);
  }
  await chartCount(100);
  assert.equal(await page.getByRole('heading', { name: 'Test a website' }).count(), 0);
  server.stdin.write('casinogambling.com\n');
  await count(101);
  await chartCount(101);
  assert.match(await page.locator('.recent-classifications').innerText(), /casinogambling.com/);
  assert.match(output, /casinogambling.com \| gambling \| ml \| prediction_accepted/);
  server.stdin.write('https://GITHUB.com/openai\n');
  await count(102);
  assert.match(await page.locator('.recent-classifications').innerText(), /github.com/);
  server.stdin.write('not a website\n');
  await page.waitForTimeout(3500);
  assert.match(output, /Could not test website:/);
  await count(102);
  server.stdin.write('https://GITHUB.com/openai\n');
  await count(103);
  await page.getByRole('button', { name: 'Domains', exact: true }).click();
  await page.getByRole('dialog').waitFor();
  await page.keyboard.press('Escape');
  await page.locator('.sidebar-nav [data-view="Alerts"]').click();
  assert.match(await page.getByRole('dialog').innerText(), /No items met/);
  await page.keyboard.press('Escape');
  await page.getByRole('combobox', { name: 'Select time range' }).selectOption('7d');
  await count(103);
  await page.reload();
  await count(103);
  assert.match(await page.locator('.recent-classifications').innerText(), /casinogambling.com/);
  await page.screenshot({ path: path.join(root, 'instance', 'dashboard-desktop.png'), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: path.join(root, 'instance', 'dashboard-mobile.png'), fullPage: true });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Mobile page overflows');
  assert.deepEqual(errors, [], 'Browser JavaScript errors');
  console.log('PASS: 100-site file, terminal URLs, real ML, invalid input, repeated submissions, automatic refresh, dialogs, reload, and mobile layout.');
} finally {
  await browser?.close();
  if (server.exitCode === null) {
    const exited = once(server, 'exit');
    server.kill();
    await exited;
  }
}
