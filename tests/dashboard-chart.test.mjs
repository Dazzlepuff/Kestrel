import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const context = vm.createContext({ document: { addEventListener() {} } });
vm.runInContext(readFileSync(new URL('../src/kestrel/web/static/js/kestrel.js', import.meta.url), 'utf8'), context);

test('hourly chart preserves elapsed time and fills empty hours with zero', () => {
  const markup = vm.runInContext('renderTrafficChart([{time_window: 0, dns_requests: 2}, {time_window: 10800, dns_requests: 5}])', context);
  assert.equal((markup.match(/<circle /g) || []).length, 4);
  assert.equal((markup.match(/<title>0 DNS requests<\/title>/g) || []).length, 2);
  assert.match(markup, /<title>2 DNS requests<\/title>/);
  assert.match(markup, /<title>5 DNS requests<\/title>/);
});

test('empty and single-hour data render without invalid coordinates', () => {
  assert.match(vm.runInContext('renderTrafficChart([])', context), /No traffic data/);
  const markup = vm.runInContext('renderTrafficChart([{time_window: 3600, dns_requests: 3}])', context);
  assert.equal((markup.match(/<circle /g) || []).length, 1);
  assert.doesNotMatch(markup, /NaN|Infinity/);
});

test('selected chart window fills quiet hours and excludes the end boundary', () => {
  const markup = vm.runInContext('renderTrafficChart([{time_window: 3600, dns_requests: 3}], {start: 0, end: 10800})', context);
  assert.equal((markup.match(/<circle /g) || []).length, 3);
  assert.equal((markup.match(/<title>0 DNS requests<\/title>/g) || []).length, 2);
});

function dashboardContext({savedFilter, storageUnavailable = false, waitForUnfiltered} = {}) {
  const app = { innerHTML: '' };
  const status = { textContent: '' };
  const requests = [];
  const listeners = [];
  const timers = [];
  const storage = new Map(savedFilter === undefined ? [] : [['kestrel.hideUnknown', savedFilter]]);
  const unknownFilter = {handlers: {}, addEventListener(name, callback) { this.handlers[name] = callback; }, focus() {}};
  let failure = false;
  const bodies = {
    '/api/summary': {total_dns_requests: 7, active_clients: 2, category_counts: []},
    '/api/top-domains': {domains: [{domain: 'example.com', dns_requests: 7}]},
    '/api/traffic-over-time': {traffic: [{time_window: Math.floor(Date.now() / 3600000) * 3600, dns_requests: 7}]},
    '/api/alerts': {alerts: []},
    '/api/recent-classifications': {events: [{domain: '<script>example.com</script>', client_ip: '192.0.2.10', category_id: 'unknown'}]}
  };
  const dashboard = vm.createContext({
    URLSearchParams,
    localStorage: {
      getItem(key) { if (storageUnavailable) throw new Error('Storage blocked'); return storage.get(key) ?? null; },
      setItem(key, value) { if (storageUnavailable) throw new Error('Storage blocked'); storage.set(key, value); }
    },
    document: {
      addEventListener: (name, callback) => listeners.push([name, callback]),
      getElementById: id => id === 'app' ? app : id === 'dashboard-status' ? status : id === 'hide-unknown' ? unknownFilter : null,
      querySelectorAll: () => [],
      querySelector: () => null,
      body: { dataset: {page: 'dashboard'} }
    },
    setInterval: (callback, delay) => timers.push([callback, delay]),
    fetch: async url => {
      requests.push(url);
      const hidden = new URLSearchParams(url.split('?')[1]).get('exclude_unknown') === 'true';
      if (!hidden && waitForUnfiltered) await waitForUnfiltered;
      const filtered = {
        ...bodies,
        '/api/summary': {total_dns_requests: 2, active_clients: 1, excluded_dns_requests: 5,
          category_counts: [{category_id: 'technology', label: 'Technology', dns_requests: 2}]},
        '/api/recent-classifications': {events: [{domain: 'known.example', client_ip: '192.0.2.10', category_id: 'technology'}]}
      };
      return {ok: !failure, status: failure ? 503 : 200,
        json: async () => failure ? {error: 'Offline'} : (hidden ? filtered : bodies)[url.split('?')[0]]};
    }
  });
  vm.runInContext(readFileSync(new URL('../src/kestrel/web/static/js/kestrel.js', import.meta.url), 'utf8'), dashboard);
  return {dashboard, app, status, requests, listeners, timers, storage, unknownFilter, fail: value => {failure = value;}};
}

test('dashboard loads analytics and escaped recent classifications with one time window', async () => {
  const page = dashboardContext();
  await vm.runInContext('loadDashboard()', page.dashboard);
  assert.equal(page.requests.length, 5);
  assert.equal(new Set(page.requests.map(url => url.split('?')[1])).size, 1);
  assert.equal(vm.runInContext('state.summary.total_dns_requests', page.dashboard), 7);
  assert.match(page.app.innerHTML, /Recent classifications/);
  assert.match(page.app.innerHTML, /&lt;script&gt;example.com&lt;\/script&gt;/);
  assert.doesNotMatch(page.app.innerHTML, /<script>example.com/);
  assert.match(page.status.textContent, /^Updated /);
  assert.doesNotMatch(page.app.innerHTML, /Settings/);
});

test('API errors are visible and clear after a successful retry', async () => {
  const page = dashboardContext();
  page.fail(true);
  await vm.runInContext('loadDashboard()', page.dashboard);
  assert.match(page.app.innerHTML, /HTTP 503: Offline/);
  assert.match(page.status.textContent, /could not load/);
  page.fail(false);
  await vm.runInContext('loadDashboard()', page.dashboard);
  assert.doesNotMatch(page.app.innerHTML, /HTTP 503/);
  assert.match(page.status.textContent, /^Updated /);
});

test('startup registers once and schedules automatic refresh', async () => {
  const page = dashboardContext();
  assert.equal(page.listeners.length, 1);
  assert.equal(page.listeners[0][0], 'DOMContentLoaded');
  await page.listeners[0][1]();
  assert.equal(page.timers.length, 1);
  assert.equal(page.timers[0][1], 3000);
});

test('Hide Unknown filters every dashboard request and can restore all categories', async () => {
  const page = dashboardContext();
  await vm.runInContext('loadDashboard()', page.dashboard);
  await page.unknownFilter.handlers.change({target: {checked: true}});
  assert.ok(page.requests.slice(-5).every(url => url.includes('exclude_unknown=true')));
  assert.equal(vm.runInContext('state.summary.total_dns_requests', page.dashboard), 2);
  assert.equal(page.storage.get('kestrel.hideUnknown'), 'true');
  assert.match(page.app.innerHTML, /id="hide-unknown" type="checkbox" checked/);
  assert.match(page.app.innerHTML, /5 in this time range/);
  assert.match(page.app.innerHTML, /known.example/);
  assert.doesNotMatch(page.app.innerHTML, /&lt;script&gt;example.com/);
  await page.unknownFilter.handlers.change({target: {checked: false}});
  assert.ok(page.requests.slice(-5).every(url => !url.includes('exclude_unknown')));
  assert.equal(vm.runInContext('state.summary.total_dns_requests', page.dashboard), 7);
  assert.equal(page.storage.get('kestrel.hideUnknown'), 'false');
});

test('Unknown filter preference survives reload and works when storage is blocked', async () => {
  const remembered = dashboardContext({savedFilter: 'true'});
  await vm.runInContext('loadDashboard()', remembered.dashboard);
  assert.ok(remembered.requests.every(url => url.includes('exclude_unknown=true')));
  const blocked = dashboardContext({storageUnavailable: true});
  await vm.runInContext('loadDashboard()', blocked.dashboard);
  await blocked.unknownFilter.handlers.change({target: {checked: true}});
  assert.equal(vm.runInContext('state.summary.total_dns_requests', blocked.dashboard), 2);
});

test('late unfiltered responses cannot overwrite a newer filtered dashboard', async () => {
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  const page = dashboardContext({waitForUnfiltered: pending});
  const old = vm.runInContext('loadDashboard()', page.dashboard);
  vm.runInContext('state.excludeUnknown = true', page.dashboard);
  await vm.runInContext('loadDashboard()', page.dashboard);
  release();
  await old;
  assert.equal(vm.runInContext('state.summary.total_dns_requests', page.dashboard), 2);
  assert.match(page.app.innerHTML, /known.example/);
});
