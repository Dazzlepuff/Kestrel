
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

/* Load dashboard data from Lacen's API endpoints. */
async function fetchDashboardData() {
  const status = document.getElementById('dashboard-status');

  const results = await Promise.allSettled([
    fetchJSON(endpointWithRange('/api/summary')),
    fetchJSON(endpointWithRange('/api/top-domains')),
    fetchJSON(endpointWithRange('/api/traffic-over-time')),
    fetchJSON(endpointWithRange('/api/alerts')),
    fetchJSON(endpointWithRange('/api/client-activity'))
  ]);

  const names = [
    'summary',
    'domains',
    'traffic',
    'alerts',
    'clients'
  ];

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
    } else if (name === 'clients') {
      dashboardData.clients = arrayFrom(data, [
        'clients', 'results', 'items'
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

/* Convert API category counts into chart values. */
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

/* Category donut chart based on live API data. */
function donut(data = categories) {
  const total = data.reduce(
    (sum, item) => sum + Number(item[1] || 0),
    0
  );

  const top = [...data].sort(
    (a, b) => b[1] - a[1]
  )[0];

  const percent = total
    ? Math.round((Number(top?.[1] || 0) / total) * 100)
    : 0;

  const colorMap = {
    streaming: '#2878ff',
    work: '#17aeb6',
    social: '#8660df',
    gaming: '#ff964d',
    cyan: '#17aeb6',
    purple: '#8660df',
    blue: '#2878ff',
    other: '#9fb0c4'
  };

  let position = 0;

  const stops = data
    .filter(([, value]) => Number(value) > 0)
    .map(([name, value]) => {
      const start = position;
      position += (Number(value) / total) * 100;

      const color =
        colorMap[categoryColor(name)] || colorMap.other;

      return `${color} ${start}% ${position}%`;
    });

  const background = total
    ? `conic-gradient(${stops.join(', ')})`
    : 'conic-gradient(#dce9f8 0% 100%)';

  const label = data.length
    ? data.map(([name, value]) => `${name}: ${value}`).join(', ')
    : 'No classified traffic available';

  return `
    <div class="donut"
      role="img"
      aria-label="${escapeHTML(label)}"
      style="background:${background};">
      <strong>${percent}%</strong>
    </div>
  `;
}

/* Update dashboard cards and charts. */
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
      ? `${Math.round(topCategory[1] / classifiedTotal * 100)}% of category counts`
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

/* Draw traffic over time from API data. */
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

  const values = rows.map(row => Number(
    row.dns_requests ??
    row.count ??
    row.total ??
    row.requests ??
    row.value ??
    0
  ));

  const max = Math.max(...values, 1);

  const points = values.map((value, index) => {
    const x = 40 + index * (385 / Math.max(values.length - 1, 1));
    const y = 138 - (value / max) * 110;
    return `${x},${y}`;
  });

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
    <polygon points="40,138 ${points.join(' ')} 425,138"
      fill="url(#chart-fill)"/>
    <polyline points="${points.join(' ')}"
      fill="none" stroke="#2476ff" stroke-width="2.3"
      stroke-linejoin="round" stroke-linecap="round"/>`;
}

/* Draw top domains. */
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
    '#2878ff', '#5598ff', '#78b4ff', '#8b9dff', '#b0a7ff'
  ];

  container.innerHTML = `
    <div style="display:flex;flex-direction:column;gap:16px;padding:12px 0;">
      ${rows.map((row, index) => {
        const domain = row.domain || row.requested_domain || 'Unknown';
        const count = getCount(row);
        const width = Math.max(0, Math.min(100, count / max * 100));

        return `
          <div style="display:grid;grid-template-columns:minmax(90px,1fr) 3fr auto;gap:12px;align-items:center;">
            <span title="${escapeHTML(domain)}"
              style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;">
              ${escapeHTML(domain)}
            </span>
            <div style="height:14px;background:#edf4ff;border-radius:20px;overflow:hidden;">
              <div style="height:100%;width:${width}%;background:${barColors[index]};border-radius:20px;"></div>
            </div>
            <strong style="font-size:13px;min-width:35px;text-align:right;">
              ${formatNumber(count)}
            </strong>
          </div>`;
      }).join('')}
    </div>`;
}

/* Update activity card. */
function renderAlerts() {
  const card = document.querySelector('.activity-card');
  if (!card) return;

  const alerts = dashboardData.alerts;
  const paragraph = card.querySelector('p');
  const stats = card.querySelector('.activity-stats');

  if (paragraph) {
    paragraph.textContent = alerts.length
      ? `${alerts.length} alert(s) returned by the backend. Review the details.`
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

/* Alert details dialog. */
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

/* Sidebar navigation, including real client activity. */
document.querySelectorAll('[data-view]').forEach(button => {
  button.addEventListener('click', () => {
    const view = button.dataset.view;
    if (view === 'Dashboard') return;

    let content = '';

    if (view === 'Devices') {
      const activeClients =
        dashboardData.summary?.active_clients ??
        dashboardData.summary?.active_devices ?? 0;

      const clients = dashboardData.clients;

      const rows = clients.map(client => `
        <tr>
          <td>${escapeHTML(client.client_ip || client.ip || 'Unknown')}</td>
          <td>${formatNumber(
            client.dns_requests ??
            client.request_count ??
            client.count ??
            0
          )}</td>
        </tr>
      `).join('');

      content = `
        <p>Active clients in the selected period:
          <strong>${formatNumber(activeClients)}</strong>
        </p>
        <h3>Client Activity</h3>
        ${clients.length ? `
          <div style="overflow-x:auto;">
            <table>
              <thead><tr><th>Client IP</th><th>DNS Requests</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        ` : '<p>No client activity is available for this time range.</p>'}
      `;
    } else if (view === 'Domains') {
      content = domainTable();
    } else if (view === 'Alerts') {
      content = dashboardData.alerts.length
        ? dashboardData.alerts.map(alert =>
            `<p><strong>${escapeHTML(
              alert.title || alert.type || 'Activity alert'
            )}</strong><br>${escapeHTML(
              alert.message || alert.description || alert.reason ||
              'Review this activity.'
            )}</p>`
          ).join('')
        : '<p>No alerts are available for the selected period.</p>';
    } else if (view === 'Settings') {
      content = `
        <p>Dashboard time range: ${
          selectedRange === '7d' ? 'Last 7 days' : 'Last 24 hours'
        }.</p>
        <p>Backend configuration and data retention settings are not controlled by this dashboard.</p>
      `;
    }

    showDialog(view, content);
  });
});

/* Time-range filter. */
document.getElementById('time-range')?.addEventListener('change', event => {
  selectedRange = event.target.value === '7d' ? '7d' : '24h';

  const status = document.getElementById('dashboard-status');
  if (status) status.textContent = 'Refreshing dashboard data…';

  fetchDashboardData().catch(showDashboardError);
});

/* Keep the vision board static. */
if (!boardPage) {
  fetchDashboardData().catch(showDashboardError);
}
