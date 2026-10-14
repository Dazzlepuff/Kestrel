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
