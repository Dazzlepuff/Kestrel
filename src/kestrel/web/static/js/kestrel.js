
/* Kestrel dashboard
   Keeps the existing blue design and vision board.
   Live dashboard data comes from the Flask API.
   Includes category, traffic-over-time, and top-domains charts.
*/

const paths = {
  monitor: '<rect x="3" y="4" width="26" height="18" rx="1"/><path d="M12 23v5m8-5v5M8 28h16"/>',
  database: '<ellipse cx="16" cy="6" rx="11" ry="4"/><path d="M5 6v20c0 5 22 5 22 0V6M5 13c0 5 22 5 22 0M5 20c0 5 22 5 22 0"/>',
  users: '<circle cx="12" cy="8" r="5"/><path d="M2 28v-6c0-9 20-9 20 0v6Zm21-15c9-1 9 8 9 15M23 3c7-1 8 9 2 10"/>',
  globe: '<circle cx="16" cy="16" r="13"/><ellipse cx="16" cy="16" rx="6" ry="13"/><path d="M3 16h26M6 8h20M6 24h20"/>',
  file: '<path d="M7 2h12l7 7v21H7ZM19 2v8h7M11 15h11M11 20h11M11 25h8"/>',
  chart: '<path d="M6 27V19M15 27V12M24 27V5" stroke-width="5"/>',
  alert: '<path d="M16 3 30 28H2Z"/><path d="M16 11v8m0 4v1"/>',
  search: '<circle cx="13" cy="13" r="9"/><path d="m20 20 10 10M9 13a4 4 0 0 1 7-3"/>',
  shield: '<path d="m16 2 12 5v9c0 7-8 12-12 14C12 28 4 23 4 16V7ZM16 5v21"/>',
  bulb: '<path d="M10 23c0-5-6-7-6-13a12 12 0 0 1 24 0c0 6-6 8-6 13ZM11 27h10m-8 4h6"/>',
  cloud: '<path d="M8 26a8 8 0 0 1-1-16 10 10 0 0 1 19 2 7 7 0 0 1-1 14Z"/>',
  server: '<rect x="5" y="3" width="22" height="7" rx="1"/><rect x="5" y="13" width="22" height="7" rx="1"/><rect x="5" y="23" width="22" height="7" rx="1"/><path d="M9 6h2m-2 10h2m-2 10h2"/>',
  brain: '<path d="M15 5c-6-7-12 1-9 6-7 3-5 12 0 13-1 7 7 9 9 3Zm3 0c6-7 12 1 9 6 7 3 5 12 0 13 1 7-7 9-9 3ZM10 9l-2 6 4 4-3 6m13-16 2 6-4 4 3 6"/>',
  gear: '<path d="m13 2 6 0 1 5 4 2 5-1 3 5-4 4v4l2 4-5 4-4-3-4 1-3 4-5-3 1-5-2-4-5-1V12l5-2 2-4Z"/><circle cx="16" cy="16" r="5"/>',
  play: '<rect x="2" y="6" width="28" height="21" rx="5"/><path d="m13 11 9 6-9 6Z"/>',
  check: '<circle cx="16" cy="16" r="14"/><path d="m8 16 6 6L25 10"/>'
};

function icon(name, cls = '') {
  return `<svg class="icon ${cls}" viewBox="0 0 32 32" fill="none"
    stroke="currentColor" stroke-width="2.2" stroke-linecap="round"
    stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.monitor}</svg>`;
}

/* Live data is filled in after the API responds. */
let categories = [];

const dashboardData = {
  summary: null,
  domains: [],
  traffic: [],
  alerts: []
};

let selectedRange = '24h';

const categoryColors = {
  streaming: 'streaming',
  'work/productivity': 'work',
  work: 'work',
  'social media': 'social',
  social: 'social',
  gaming: 'gaming',
  education: 'cyan',
  shopping: 'purple',
  'news/information': 'blue',
  news: 'blue',
  other: 'other'
};

function categoryColor(name) {
  return categoryColors[String(name || 'Other').toLowerCase()] || 'other';
}

function formatNumber(value) {
  return Number(value || 0).toLocaleString();
}

function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[char]);
}

/* Category donut chart */
function donut(data = categories) {
  const total = data.reduce((sum, item) => sum + Number(item[1] || 0), 0);
  const top = [...data].sort((a, b) => b[1] - a[1])[0];
  const percent = total
    ? Math.round((Number(top?.[1] || 0) / total) * 100)
    : 0;

  const label = data.length
    ? data.map(([name, value]) => `${name}: ${value}`).join(', ')
    : 'No classified traffic available';

  return `<div class="donut" role="img" aria-label="${escapeHTML(label)}">
    <strong>${percent}%</strong>
  </div>`;
}

function legend(data = categories) {
  const total = data.reduce((sum, item) => sum + Number(item[1] || 0), 0);

  if (!data.length) {
    return '<p>No category data available yet.</p>';
  }

  return `<ul class="legend">${data.map(([name, value, color]) => {
    const percent = total ? Math.round((value / total) * 100) : 0;

    return `<li>
      <i class="dot ${color || categoryColor(name)}"></i>
      <span>${escapeHTML(name)}</span>
      <span>${percent}%</span>
    </li>`;
  }).join('')}</ul>`;
}

/* Traffic-over-time chart */
function trafficChart() {
  return `<svg class="traffic-chart" viewBox="0 0 440 164"
    role="img" aria-label="DNS traffic over the selected time range">
    <g stroke="#e1edfa" stroke-width="1">
      ${[18, 48, 78, 108, 138].map(y =>
        `<path d="M40 ${y}H425"/>`
      ).join('')}
      ${[40, 136, 232, 328, 425].map(x =>
        `<path d="M${x} 18V138"/>`
      ).join('')}
    </g>
    <g fill="#12487e" font-size="11">
      <text x="23" y="22" text-anchor="end">—</text>
      <text x="23" y="52" text-anchor="end">—</text>
      <text x="23" y="82" text-anchor="end">—</text>
      <text x="23" y="112" text-anchor="end">—</text>
      <text x="23" y="142" text-anchor="end">0</text>
      <text x="28" y="158">Start</text>
      <text x="405" y="158">End</text>
    </g>
    <text class="traffic-empty" x="220" y="80" text-anchor="middle"
      fill="#12487e" font-size="12">Waiting for traffic data…</text>
  </svg>`;
}

/* Top domains table */
function domainTable(rows = dashboardData.domains) {
  return `<table>
    <thead><tr><th>#</th><th>Domain</th><th>Category</th><th>Visits</th></tr></thead>
    <tbody id="domain-table-body">${
      rows.length
        ? rows.slice(0, 5).map((row, index) => {
            const domain = row.domain || row.requested_domain || 'Unknown';
            const category = row.category || row.label || 'Unclassified';
            const count = row.dns_requests ??
              row.request_count ?? row.count ?? row.total ?? row.requests ?? 0;

            return `<tr>
              <td>${index + 1}</td>
              <td>${escapeHTML(domain)}</td>
              <td><i class="dot ${categoryColor(category)}"></i>
                ${escapeHTML(category)}</td>
              <td>${formatNumber(count)}</td>
            </tr>`;
          }).join('')
        : '<tr><td colspan="4">No domain data available yet.</td></tr>'
    }</tbody>
  </table>`;
}

/* Main dashboard */
function dashboard() {
  return `<div class="dashboard-shell">
    <aside class="sidebar">
      <a class="brand" href="dashboard.html" aria-label="Kestrel dashboard">
        <span class="bird-mark"></span><strong>KESTREL</strong>
      </a>
      <nav aria-label="Dashboard navigation">
        ${[['monitor', 'Dashboard'], ['server', 'Devices'],
          ['globe', 'Domains'], ['alert', 'Alerts'],
          ['gear', 'Settings']].map(([i, n], index) =>
            `<button class="nav-item ${index === 0 ? 'active' : ''}"
              data-view="${n}" ${index === 0 ? 'aria-current="page"' : ''}>
              ${icon(i)}<span>${n}</span>
            </button>`
          ).join('')}
      </nav>
    </aside>

    <section class="dashboard-main" aria-label="Network traffic overview">
      <header class="dashboard-heading">
        <h2>Network Traffic Dashboard</h2>
        <label>
          <span class="visually-hidden">Time range</span>
          <select id="time-range" aria-label="Time range">
            <option value="24h">Last 24 hours</option>
            <option value="7d">Last 7 days</option>
          </select>
        </label>
      </header>

      <p id="dashboard-status" role="status" aria-live="polite">
        Loading live dashboard data…
      </p>

      <div class="metrics">
        ${[
          ['users', 'Active Devices', '—', 'Waiting for API data', 'cyan'],
          ['file', 'DNS Requests', '—', 'Waiting for API data', 'blue'],
          ['play', 'Top Category', '—', 'Waiting for API data', 'purple'],
          ['alert', 'Unusual Activity', '—', 'Waiting for API data', 'orange']
        ].map(([i, n, v, s, c]) =>
          `<article class="metric">
            <span class="metric-icon ${c}">${icon(i)}</span>
            <div><h3>${n}</h3><strong>${v}</strong><small>${s}</small></div>
          </article>`
        ).join('')}
      </div>

      <div class="chart-grid">
        <article class="card">
          <h3>Traffic by Category</h3>
          <div class="category-chart">
            ${donut()}${legend()}
          </div>
        </article>

        <article class="card">
          <h3>Traffic Over Time</h3>
          ${trafficChart()}
        </article>
      </div>

      <!-- NEW: Top domains horizontal bar chart -->
      <article class="card top-domains-chart-card">
        <h3>Top Domains at a Glance</h3>
        <p class="chart-subtitle">
          Most requested domains in the selected time range
        </p>
        <div id="top-domains-chart">
          <p>Loading domain statistics…</p>
        </div>
      </article>

      <div class="detail-grid">
        <article class="card">
          <h3>Most Visited Domains</h3>
          ${domainTable()}
        </article>

        <article class="activity-card">
          ${icon('alert')}
          <div>
            <h3>Potentially Unusual Activity</h3>
            <p>Loading alerts from the backend…</p>
            <div class="activity-stats">
              <span>Alert details will appear here.</span>
            </div>
            <button class="primary" data-details>View Details</button>
          </div>
        </article>
      </div>
    </section>
  </div>`;
}

function sectionHeading(n, title, subtitle = '') {
  return `<header class="section-heading">
    <span>${n}</span><div><h2>${title}</h2>
    ${subtitle ? `<p>${subtitle}</p>` : ''}</div>
  </header>`;
}

function workflow() {
  return [
    ['monitor', 'Network Activity', 'Devices on your network<br>make DNS requests.', 'navy'],
    ['database', 'Collect', 'DNS requests + network metadata', 'blue'],
    ['gear', 'Classify', 'Known domain → Database<br>Unknown domain → ML Model', 'purple'],
    ['database', 'Store', 'SQLite Database', 'green'],
    ['chart', 'Analyze', 'Usage + trends + unusual activity', 'cyan'],
    ['monitor', 'Display', 'Kestrel Dashboard', 'navy']
  ].map(([i, t, d, c]) =>
    `<div class="workflow-step ${c}">
      <span class="round-icon">${icon(i)}</span>
      <div><h3>${t}</h3><p>${d}</p></div>
    </div>`
  ).join('');
}

function systemDiagram() {
  return `<div class="system-diagram"
    aria-label="Kestrel system architecture">
    <div class="system-top">
      <div class="network">${icon('globe')}<strong>Test Network</strong>
        <small>(Authorized)</small></div>
      <span class="arrow">→</span>
      <div class="system-node">${icon('server')}<strong>DNS / Metadata<br>Collector</strong></div>
      <span class="arrow">→</span>
      <div class="system-node">${icon('file')}<strong>Domain Classifier</strong></div>
    </div>
    <div class="split-line"></div>
    <div class="system-branches">
      <div><div class="branch-label green">Known Domain<br>(From Database)</div>
        <span class="down-arrow">↓</span>
        <div class="system-node green">${icon('database')}<strong>Domain Database</strong></div>
      </div>
      <div><div class="branch-label purple">Unknown Domain</div>
        <span class="down-arrow">↓</span>
        <div class="system-node purple">${icon('brain')}<strong>ML Model</strong></div>
      </div>
    </div>
    <div class="join-line"></div><span class="center-arrow">↓</span>
    <div class="system-node sqlite">${icon('database')}<strong>SQLite Database</strong></div>
    <div class="split-line bottom-split"></div>
    <div class="system-bottom">
      <div class="system-node">${icon('gear')}<strong>Analysis Engine</strong></div>
      <span class="arrow">→</span>
      <div class="system-node">${icon('cloud')}<strong>Kestrel API</strong></div>
      <span class="arrow">→</span>
      <div class="system-node">${icon('monitor')}<strong>Web Dashboard</strong></div>
    </div>
  </div>`;
}

function mockups() {
  const mockCategories = [
    ['Streaming', 50, 'streaming'],
    ['Social Media', 25, 'social'],
    ['Gaming', 10, 'gaming'],
    ['Work/Productivity', 15, 'work']
  ];

  return `<div class="mockup-grid">
    <div>
      <h3>2. Device Details</h3>
      <div class="device-mockup">
        <aside>‹</aside>
        <div class="device-info">
          <b>Device: Example device</b><br>
          DNS Requests: Example
          <div class="device-charts">
            ${donut(mockCategories)}${legend(mockCategories)}
          </div>
        </div>
        <div class="mini-domains">
          <h4>Most Visited Domains</h4>
          <p>Example domain list</p>
        </div>
      </div>
    </div>
    <div>
      <h3>3. Activity Details (Alert + Unknown Domain)</h3>
      <div class="mini-alert">
        ${icon('alert')}
        <div><b>Potentially Unusual Activity</b><br>
          Example alert details
        </div>
        <button class="primary" data-details>View Details</button>
      </div>
      <div class="unknown-domain">
        ${icon('globe')}
        <div><b>Unknown Domain</b><br>
          Example classification
          <small>Model prediction, not a guarantee.</small>
        </div>
      </div>
    </div>
  </div>`;
}

function visionBoard() {
  const features = [
    ['search', 'DNS Traffic<br>Monitoring', 'Collects DNS requests and basic network metadata.'],
    ['file', 'Domain<br>Classification', 'Turns domains into easy-to-understand categories.'],
    ['brain', 'Machine Learning<br>for Unknown Domains', 'Predicts the category for domains not in the predefined list.'],
    ['chart', 'Network<br>Analytics Dashboard', 'Shows devices, categories, domains, trends, and bandwidth usage.'],
    ['alert', 'Unusual Activity<br>Detection', 'Identifies activity that is noticeably different from normal usage.']
  ];

  const benefits = [
    ['check', 'Simple', 'Easy-to-understand categories and visuals.'],
    ['users', 'Accessible', 'Designed for users without advanced cybersecurity knowledge.'],
    ['shield', 'Privacy-Focused', 'Uses DNS and network metadata, not traffic contents.'],
    ['bulb', 'Actionable', 'Helps users understand usage patterns and notice unusual activity.']
  ];

  return `<div class="vision-board">
    <header class="board-banner">
      <div class="board-brand">
        <span class="bird-mark"></span>
        <div><h1>KESTREL</h1>
          <p>Intelligent Web Traffic Classification and Simple Usage Analytics</p>
        </div>
      </div>
      <div class="target-user">
        ${icon('users')}
        <div><h2>Target User</h2>
          <p>Small business owners and small-business IT staff<br>
          who need an easy way to understand network activity<br>
          without advanced cybersecurity knowledge.</p>
        </div>
      </div>
      <strong class="tagline">Simple insights.<br>Safer networks.<br>Stronger businesses.</strong>
    </header>

    <div class="board-top">
      <section class="board-section final-product">
        ${sectionHeading(1, 'FINAL PRODUCT', 'Main Dashboard')}
        ${dashboard()}
      </section>
      <section class="board-section user-workflow">
        ${sectionHeading(2, 'USER WORKFLOW', 'How Kestrel works')}
        <div class="workflow">${workflow()}</div>
      </section>
      <section class="board-section components">
        ${sectionHeading(3, 'MAJOR SYSTEM COMPONENTS', 'How the pieces fit together')}
        ${systemDiagram()}
      </section>
    </div>

    <div class="board-middle">
      <section class="board-section features">
        ${sectionHeading(4, 'KEY FEATURES')}
        <div class="feature-grid">
          ${features.map(([i, t, d], n) =>
            `<article>${icon(i)}<h3>${n + 1}. ${t}</h3><p>${d}</p></article>`
          ).join('')}
        </div>
      </section>
      <section class="board-section benefits">
        ${sectionHeading(5, 'WHAT MAKES KESTREL DIFFERENT?')}
        <h3 class="benefit-intro">
          Kestrel turns complicated network data<br>
          into information that a small business<br>
          can actually understand.
        </h3>
        <div class="benefit-grid">
          ${benefits.map(([i, t, d]) =>
            `<article>${icon(i)}<h3>${t}</h3><p>${d}</p></article>`
          ).join('')}
        </div>
      </section>
    </div>

    <div class="board-bottom">
      <section class="board-section mockups">
        ${sectionHeading(6, 'ADDITIONAL SCREENS / MOCKUPS')}
        ${mockups()}
      </section>
      <footer class="board-footer">
        <h2>Kestrel gives small businesses<br>the visibility they need.</h2>
        <p>Understand what’s happening on your network,<br>
          spot unusual activity, and make informed decisions<br>
          — without the complexity of enterprise tools.</p>
      </footer>
    </div>
  </div>`;
}

/* Render the existing dashboard or static vision board. */
const boardPage = document.body.dataset.page === 'vision-board';
const app = document.getElementById('app');

app.innerHTML = boardPage
  ? visionBoard()
  : `<div class="standalone">
      <div class="preview-note">
        <span>KESTREL · Loading live dashboard…</span>
        <a href="vision-board.html">View vision board ↗</a>
      </div>
      ${dashboard()}
    </div>`;

/* Dialog setup */
const dialog = document.createElement('dialog');
dialog.className = 'detail-dialog';
dialog.innerHTML = `
  <form method="dialog">
    <button class="dialog-close" aria-label="Close dialog">×</button>
  </form>
  <div id="dialog-content"></div>`;
document.body.append(dialog);

function showDialog(title, content) {
  document.getElementById('dialog-content').innerHTML =
    `<h2>${escapeHTML(title)}</h2>${content}`;

  if (typeof dialog.showModal === 'function') {
    dialog.showModal();
  }
}

dialog.addEventListener('click', event => {
  if (event.target === dialog) dialog.close();
});

/* API helpers */
function getTimeWindow() {
  const end = Math.floor(Date.now() / 1000);
  const seconds = selectedRange === '7d'
    ? 7 * 24 * 60 * 60
    : 24 * 60 * 60;

  return { start: end - seconds, end };
}

async function fetchJSON(url) {
  const response = await fetch(url, {
    headers: { Accept: 'application/json' }
  });

  if (!response.ok) {
    throw new Error(`${url} returned HTTP ${response.status}`);
  }

  return response.json();
}

function endpointWithRange(path) {
  const { start, end } = getTimeWindow();
  return `${path}?start=${start}&end=${end}`;
}

function arrayFrom(data, keys) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key];
  }

  return [];
}

/* Load each endpoint separately so one failure doesn't block the others. */
async function fetchDashboardData() {
  const status = document.getElementById('dashboard-status');

  const results = await Promise.allSettled([
    fetchJSON(endpointWithRange('/api/summary')),
    fetchJSON(endpointWithRange('/api/top-domains')),
    fetchJSON(endpointWithRange('/api/traffic-over-time')),
    fetchJSON(endpointWithRange('/api/alerts'))
  ]);

  const names = ['summary', 'domains', 'traffic', 'alerts'];
  const failures = [];

  results.forEach((result, index) => {
    const name = names[index];

    if (result.status === 'rejected') {
      failures.push(`${name}: ${result.reason.message}`);
      console.error(`Kestrel ${name} API error:`, result.reason);
      return;
    }

    const data = result.value;

    if (name === 'summary') {
      dashboardData.summary = data;
    } else if (name === 'domains') {
      dashboardData.domains = arrayFrom(data, [
        'domains', 'results', 'items'
      ]);
    } else if (name === 'traffic') {
      dashboardData.traffic = arrayFrom(data, [
        'traffic', 'series', 'data', 'results'
      ]);
    } else if (name === 'alerts') {
      dashboardData.alerts = arrayFrom(data, [
        'alerts', 'results', 'items'
      ]);
    }
  });

  renderLiveDashboard();

  if (status) {
    status.textContent = failures.length
      ? `Some dashboard data could not load. ${failures.join('; ')}`
      : 'Dashboard data loaded from the Kestrel API.';
  }

  const note = document.querySelector('.preview-note span');

  if (note) {
    note.textContent = failures.length
      ? 'KESTREL · Live dashboard · Some data unavailable'
      : 'KESTREL · Live dashboard · Connected to API';
  }
}

/* Convert backend category counts into chart-friendly values. */
function normalizeCategories(summary) {
  const counts = summary?.category_counts || {};

  const entries = Array.isArray(counts)
    ? counts.map(item => [
        item.label || item.category || item.name || 'Other',
        Number(
          item.dns_requests ??
          item.count ??
          item.total ??
          item.value ??
          0
        )
      ])
    : Object.entries(counts).map(([name, value]) => [
        name,
        Number(
          typeof value === 'object'
            ? value.dns_requests ??
              value.count ??
              value.total ??
              value.value ??
              0
            : value
        )
      ]);

  return entries
    .filter(([, value]) => Number.isFinite(value) && value >= 0)
    .map(([name, value]) => [name, value, categoryColor(name)]);
}

/* Update the dashboard cards and charts with API results. */
function renderLiveDashboard() {
  const summary = dashboardData.summary || {};
  categories = normalizeCategories(summary);

  const totalRequests = Number(
    summary.total_dns_requests ?? summary.total ?? 0
  );

  const activeClients = Number(
    summary.active_clients ?? summary.active_devices ?? 0
  );

  const classifiedTotal = categories.reduce(
    (sum, item) => sum + item[1], 0
  );

  const topCategory = [...categories].sort(
    (a, b) => b[1] - a[1]
  )[0];

  const alerts = dashboardData.alerts;
  const metrics = document.querySelectorAll('.metric');

  const values = [
    formatNumber(activeClients),
    formatNumber(totalRequests),
    topCategory && classifiedTotal ? topCategory[0] : 'No data',
    formatNumber(alerts.length)
  ];

  const subtitles = [
    'Active clients in selected period',
    'DNS requests in selected period',
    topCategory && classifiedTotal
      ? `${Math.round(topCategory[1] / classifiedTotal * 100)}% of classified traffic`
      : 'No classified traffic yet',
    alerts.length ? 'Requires review' : 'No alerts returned'
  ];

  metrics.forEach((metric, index) => {
    const strong = metric.querySelector('strong');
    const small = metric.querySelector('small');

    if (strong) strong.textContent = values[index];
    if (small) small.textContent = subtitles[index];
  });

  const categoryChart = document.querySelector('.category-chart');

  if (categoryChart) {
    categoryChart.innerHTML = `${donut()}${legend()}`;
  }

  const tableCard = [
    ...document.querySelectorAll('.detail-grid .card')
  ].find(card =>
    card.querySelector('h3')?.textContent.includes('Most Visited')
  );

  if (tableCard) {
    const existingTable = tableCard.querySelector('table');

    if (existingTable) {
      existingTable.outerHTML = domainTable();
    } else {
      tableCard.insertAdjacentHTML('beforeend', domainTable());
    }
  }

  renderTrafficChart();
  renderTopDomainsChart();
  renderAlerts();
}

/* Draw the traffic-over-time line chart using backend data. */
function renderTrafficChart() {
  const chart = document.querySelector('.traffic-chart');
  if (!chart) return;

  const rows = dashboardData.traffic;

  if (!rows.length) {
    chart.innerHTML = `
      <g stroke="#e1edfa" stroke-width="1">
        ${[18, 48, 78, 108, 138].map(y =>
          `<path d="M40 ${y}H425"/>`
        ).join('')}
      </g>
      <text x="220" y="80" text-anchor="middle"
        fill="#12487e" font-size="12">
        No traffic history available yet.
      </text>`;
    return;
  }

  const values = rows.map(row =>
    Number(
      row.dns_requests ??
      row.count ??
      row.total ??
      row.requests ??
      row.value ??
      0
    )
  );

  const max = Math.max(...values, 1);

  const points = values.map((value, index) => {
    const x = 40 + index * (385 / Math.max(values.length - 1, 1));
    const y = 138 - (value / max) * 110;
    return `${x},${y}`;
  });

  const line = points.join(' ');
  const area = `40,138 ${line} 425,138`;

  chart.innerHTML = `
    <defs>
      <linearGradient id="chart-fill" x1="0" y1="0" x2="0" y2="1">
        <stop stop-color="#9bcbff" stop-opacity=".5"/>
        <stop offset="1" stop-color="#d8edff" stop-opacity=".12"/>
      </linearGradient>
    </defs>
    <g stroke="#e1edfa" stroke-width="1">
      ${[18, 48, 78, 108, 138].map(y =>
        `<path d="M40 ${y}H425"/>`
      ).join('')}
    </g>
    <polygon points="${area}" fill="url(#chart-fill)"/>
    <polyline points="${line}" fill="none" stroke="#2476ff"
      stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round"/>`;
}

/* NEW: Draw a horizontal bar chart of the top five domains. */
function renderTopDomainsChart() {
  const container = document.getElementById('top-domains-chart');
  if (!container) return;

  const rows = dashboardData.domains.slice(0, 5);

  if (!rows.length) {
    container.innerHTML =
      '<p>No domain statistics available for this time range.</p>';
    return;
  }

  const getCount = row => Number(
    row.dns_requests ??
    row.request_count ??
    row.count ??
    row.total ??
    row.requests ??
    0
  );

  const max = Math.max(...rows.map(getCount), 1);

  const barColors = [
    '#2878ff',
    '#5598ff',
    '#78b4ff',
    '#8b9dff',
    '#b0a7ff'
  ];

  container.innerHTML = `
    <div style="display:flex; flex-direction:column; gap:16px; padding:12px 0;">
      ${rows.map((row, index) => {
        const domain = row.domain || row.requested_domain || 'Unknown';
        const count = getCount(row);
        const width = Math.max(0, Math.min(100, count / max * 100));

        return `
          <div style="display:grid; grid-template-columns:minmax(90px, 1fr) 3fr auto; gap:12px; align-items:center;">
            <span title="${escapeHTML(domain)}"
              style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:13px;">
              ${escapeHTML(domain)}
            </span>

            <div style="height:14px; background:#edf4ff; border-radius:20px; overflow:hidden;">
              <div style="height:100%; width:${width}%; background:${barColors[index]}; border-radius:20px; transition:width .4s ease;"></div>
            </div>

            <strong style="font-size:13px; min-width:35px; text-align:right;">
              ${formatNumber(count)}
            </strong>
          </div>
        `;
      }).join('')}
    </div>
  `;
}

/* Update the activity card with real backend alerts. */
function renderAlerts() {
  const card = document.querySelector('.activity-card');
  if (!card) return;

  const alerts = dashboardData.alerts;
  const paragraph = card.querySelector('p');
  const stats = card.querySelector('.activity-stats');

  if (paragraph) {
    paragraph.textContent = alerts.length
      ? `${alerts.length} alert(s) were returned by the backend. Review the details to investigate unusual activity.`
      : 'No alerts were returned for this time period.';
  }

  if (stats) {
    stats.innerHTML = alerts.length
      ? `<span>${alerts.slice(0, 5).map(alert =>
          escapeHTML(
            alert.message ||
            alert.description ||
            alert.reason ||
            alert.title ||
            'Activity requires review'
          )
        ).join('<br>')}</span>`
      : '<span>No alert details available.</span>';
  }
}

function showDashboardError(error) {
  console.error('Kestrel dashboard error:', error);

  const status = document.getElementById('dashboard-status');

  if (status) {
    status.textContent =
      'Dashboard data could not load. Check the Flask server and API endpoints.';
  }
}

/* Alert details pop-up */
document.querySelectorAll('[data-details]').forEach(button => {
  button.addEventListener('click', () => {
    const alerts = dashboardData.alerts;

    if (!alerts.length) {
      showDialog(
        'Potentially Unusual Activity',
        '<p>No alert details are currently available from the backend.</p>'
      );
      return;
    }

    const content = alerts.slice(0, 10).map(alert => {
      const title = alert.title || alert.type || 'Activity alert';
      const message = alert.message ||
        alert.description ||
        alert.reason ||
        'Review this activity.';
      const client = alert.client_ip || alert.client || alert.device || '';

      return `<article>
        <h3>${escapeHTML(title)}</h3>
        <p>${escapeHTML(message)}</p>
        ${client ? `<p>Device: ${escapeHTML(client)}</p>` : ''}
      </article><hr>`;
    }).join('');

    showDialog('Potentially Unusual Activity', content);
  });
});

/* Sidebar navigation */
document.querySelectorAll('[data-view]').forEach(button => {
  button.addEventListener('click', () => {
    const view = button.dataset.view;

    if (view === 'Dashboard') return;

    let content = '';

    if (view === 'Devices') {
      const clients = dashboardData.summary?.active_clients ??
        dashboardData.summary?.active_devices ?? 0;

      content = `<p>Active clients in the selected period:
        <strong>${formatNumber(clients)}</strong></p>
        <p>Client-level details depend on the available backend endpoint.</p>`;
    } else if (view === 'Domains') {
      content = domainTable();
    } else if (view === 'Alerts') {
      content = dashboardData.alerts.length
        ? dashboardData.alerts.map(alert =>
            `<p><strong>${escapeHTML(alert.title || alert.type || 'Activity alert')}</strong><br>
              ${escapeHTML(alert.message || alert.description || alert.reason || 'Review this activity.')}</p>`
          ).join('')
        : '<p>No alerts are available for the selected period.</p>';
    } else if (view === 'Settings') {
      content = `<p>Dashboard time range: ${
        selectedRange === '7d' ? 'Last 7 days' : 'Last 24 hours'
      }.</p>
        <p>Backend configuration and data retention settings are not controlled by this dashboard.</p>`;
    }

    showDialog(view, content);
  });
});

/* Time-range filter */
document.getElementById('time-range')?.addEventListener('change', event => {
  selectedRange = event.target.value === '7d' ? '7d' : '24h';

  const status = document.getElementById('dashboard-status');

  if (status) {
    status.textContent = 'Refreshing dashboard data…';
  }

  fetchDashboardData().catch(showDashboardError);
});

/* The vision board stays static. Only the main dashboard loads live data. */
if (!boardPage) {
  fetchDashboardData().catch(showDashboardError);
}
