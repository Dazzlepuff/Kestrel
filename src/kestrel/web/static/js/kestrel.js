
"use strict";

const API = {
  summary: "/api/summary",
  domains: "/api/top-domains",
  traffic: "/api/traffic-over-time",
  alerts: "/api/alerts",
  recent: "/api/recent-classifications"
};

const state = {
  range: "24h",
  summary: null,
  domains: [],
  traffic: [],
  alerts: [],
  recent: [],
  loading: true,
  error: ""
};

const categoryColors = [
  "#0876ff",
  "#49a5ff",
  "#72c8d8",
  "#8b91ed",
  "#a9c9f2",
  "#f0b66d",
  "#e98ca7",
  "#9aabc0"
];

const paths = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  devices: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  domains: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/>',
  alerts: '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5m0 3h.01"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.6a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.6-1.4-2.4L7 15a8 8 0 0 1 0-2l-1.4-1.1L7 9.5l1.7.6a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.7 1l1.7-.6 1.4 2.4-1.4 1.1a8 8 0 0 1 .2 2Z"/>'
};

function icon(name, className = "") {
  const svg = paths[name] || paths.dashboard;
  return `<svg class="${className}" viewBox="0 0 24 24"
    width="20" height="20" fill="none" stroke="currentColor"
    stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"
    aria-hidden="true">${svg}</svg>`;
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, character => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function number(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed)
    ? new Intl.NumberFormat().format(parsed)
    : "0";
}

function percentage(value, total) {
  if (!Number(total) || !Number.isFinite(Number(value))) return 0;
  return Math.round((Number(value) / Number(total)) * 100);
}

function getWindow() {
  // API windows are end-exclusive; include events submitted this second.
  const end = Math.floor(Date.now() / 1000) + 1;
  const duration = state.range === "7d"
    ? 7 * 24 * 60 * 60
    : 24 * 60 * 60;

  return { start: end - duration, end };
}

function apiURL(path) {
  const { start, end } = getWindow();
  const params = new URLSearchParams({
    start: String(start),
    end: String(end)
  });

  return `${path}?${params.toString()}`;
}

async function fetchJSON(path) {
  const response = await fetch(apiURL(path), {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    let reason = "";
    try {
      const body = await response.json();
      reason = body.error ? `: ${body.error}` : "";
    } catch (_) {
      // The response did not contain JSON.
    }

    throw new Error(`${path} returned HTTP ${response.status}${reason}`);
  }

  return response.json();
}

function getCategories(summary) {
  return Array.isArray(summary?.category_counts)
    ? summary.category_counts
    : [];
}

function getCategoryTotal(categories) {
  return categories.reduce(
    (total, item) => total + (Number(item.dns_requests) || 0),
    0
  );
}

function renderCategoryChart(categories) {
  const total = getCategoryTotal(categories);

  if (!total) {
    return `
      <div class="category-chart">
        <div class="donut" style="background:#eaf3fc">
          <div class="donut-center">
            <strong>0</strong>
            <span>requests</span>
          </div>
        </div>
        <div class="legend">
          <p>No completed category data is available for this time range.</p>
        </div>
      </div>`;
  }

  let current = 0;
  const segments = categories.map((item, index) => {
    const count = Number(item.dns_requests) || 0;
    const start = current;
    current += (count / total) * 100;
    return `${categoryColors[index % categoryColors.length]} ${start}% ${current}%`;
  });

  const gradient = `conic-gradient(${segments.join(", ")})`;

  const legend = categories.map((item, index) => {
    const count = Number(item.dns_requests) || 0;
    const percent = percentage(count, total);

    return `
      <div class="legend-item">
        <span class="legend-dot"
          style="background:${categoryColors[index % categoryColors.length]}"></span>
        <span class="legend-label">${escapeHTML(item.label || item.category_id || "Other")}</span>
        <strong>${percent}%</strong>
        <span class="legend-count">${number(count)}</span>
      </div>`;
  }).join("");

  return `
    <div class="category-chart">
      <div class="donut" style="background:${gradient}">
        <div class="donut-center">
          <strong>${number(total)}</strong>
          <span>classified</span>
        </div>
      </div>
      <div class="legend">${legend}</div>
    </div>`;
}

function renderTrafficChart(rows) {
  if (!rows.length) {
    return `
      <div class="traffic-chart empty-chart">
        <p>No traffic data is available for this time range yet.</p>
      </div>`;
  }

  // Keep elapsed hours on the x-axis, including hours with no stored events.
  const buckets = new Map(rows.map(row => [Number(row.time_window), Number(row.dns_requests) || 0]));
  const firstHour = Math.min(...buckets.keys());
  const lastHour = Math.max(...buckets.keys());
  rows = [];
  for (let hour = firstHour; hour <= lastHour; hour += 3600) {
    rows.push({ time_window: hour, dns_requests: buckets.get(hour) || 0 });
  }
  const values = rows.map(item => item.dns_requests);
  const maxValue = Math.max(...values, 1);
  const width = 640;
  const height = 190;
  const left = 42;
  const right = 12;
  const top = 12;
  const bottom = 34;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;

  const points = values.map((value, index) => {
    const x = rows.length === 1
      ? left + chartWidth / 2
      : left + (index / (rows.length - 1)) * chartWidth;
    const y = top + chartHeight - (value / maxValue) * chartHeight;
    return { x, y, value, row: rows[index] };
  });

  const line = points.map(point => `${point.x},${point.y}`).join(" ");
  const area = [
    `${points[0].x},${top + chartHeight}`,
    ...points.map(point => `${point.x},${point.y}`),
    `${points[points.length - 1].x},${top + chartHeight}`
  ].join(" ");

  const gridLines = [0, 0.5, 1].map(fraction => {
    const y = top + chartHeight * fraction;
    const label = Math.round(maxValue * (1 - fraction));

    return `
      <line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}"
        stroke="#e3effb" stroke-width="1"/>
      <text x="${left - 8}" y="${y + 4}" text-anchor="end"
        fill="#6885a5" font-size="10">${number(label)}</text>`;
  }).join("");

  const labelIndexes = [...new Set([
    0,
    Math.floor((rows.length - 1) / 2),
    rows.length - 1
  ])];

  const labels = labelIndexes.map(index => {
    const point = points[index];
    const timestamp = Number(point.row.time_window);
    const label = Number.isFinite(timestamp)
      ? new Date(timestamp * 1000).toLocaleString([], {
          month: "short",
          day: "numeric",
          hour: "numeric"
        })
      : "";

    return `
      <text x="${point.x}" y="${height - 8}" text-anchor="${index === 0 ? "start" : index === rows.length - 1 ? "end" : "middle"}"
        fill="#6885a5" font-size="10">${escapeHTML(label)}</text>`;
  }).join("");

  const dots = points.map(point => `
    <circle cx="${point.x}" cy="${point.y}" r="3.5"
      fill="#0876ff" stroke="#ffffff" stroke-width="1.5">
      <title>${escapeHTML(number(point.value))} DNS requests</title>
    </circle>`).join("");

  return `
    <div class="traffic-chart">
      <svg viewBox="0 0 ${width} ${height}" role="img"
        aria-label="DNS requests over time">
        ${gridLines}
        <polygon points="${area}" fill="#0876ff" opacity="0.10"/>
        <polyline points="${line}" fill="none" stroke="#0876ff"
          stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
        ${dots}
        ${labels}
      </svg>
    </div>`;
}

function renderDomainTable(domains) {
  if (!domains.length) {
    return `<p class="empty-message">No domain summary data is available yet.</p>`;
  }

  return `
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Domain</th>
            <th>DNS requests</th>
          </tr>
        </thead>
        <tbody>
          ${domains.map(item => `
            <tr>
              <td>${escapeHTML(item.domain)}</td>
              <td>${number(item.dns_requests)}</td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>`;
}

function classificationText(result) {
  const category = (result.category_id || "unknown").replaceAll("_", " ");
  const method = { lookup: "Known-domain lookup", ml: "ML fallback", unknown: "Unknown" };
  const reason = {
    exact_match: "Exact match in the domain database",
    prediction_accepted: "Model prediction accepted",
    low_confidence: "ML fallback abstained: score below the acceptance threshold",
    model_unavailable: "ML model unavailable",
    classification_failed: "Classification failed",
    invalid_hostname: "Unsupported hostname"
  };
  return `${category} · ${method[result.method] || "Pending"} · ${reason[result.reason] || result.status || "Pending"}`;
}

function recentMarkup() {
  return `<article class="card recent-classifications">
    <h2>Recent classifications</h2>
    <p>Latest 20 requests across all time. Manual tests appear here even outside the top domains.</p>
    <div class="recent-table-wrap"><table><thead><tr><th>Domain</th><th>Client</th><th>Classification</th></tr></thead>
    <tbody>${state.recent.map(row => `<tr><td>${escapeHTML(row.domain)}</td><td>${escapeHTML(row.client_ip)}</td>
      <td>${escapeHTML(classificationText(row))}</td></tr>`).join("") || '<tr><td colspan="3">No requests yet. Test a website above.</td></tr>'}</tbody></table></div>
  </article>`;
}

function dashboardMarkup() {
  const summary = state.summary || {};
  const categories = getCategories(summary);
  const categoryTotal = getCategoryTotal(categories);
  const topCategory = categories[0]?.label || "Not available";
  const alerts = state.alerts.length;
  const rangeLabel = state.range === "7d" ? "Last 7 days" : "Last 24 hours";

  return `
    <div class="standalone">
      <div class="preview-note">
        <span>KESTREL · Network analytics</span>
      </div>

      <div class="dashboard-shell">
        <aside class="sidebar">
            <a class="brand" href="/dashboard">
              <span class="bird-mark" aria-hidden="true"></span>
              <span>KESTREL</span>
            </a>
          <nav class="sidebar-nav" aria-label="Main navigation">
            <button class="nav-item active" data-view="Dashboard">
              ${icon("dashboard")}<span>Dashboard</span>
            </button>
            <button class="nav-item" data-view="Devices">
              ${icon("devices")}<span>Devices</span>
            </button>
            <button class="nav-item" data-view="Domains">
              ${icon("domains")}<span>Domains</span>
            </button>
            <button class="nav-item" data-view="Alerts">
              ${icon("alerts")}<span>Alerts</span>
              <span class="nav-count">${number(alerts)}</span>
            </button>
            <button class="nav-item" disabled title="For future use" aria-label="Settings — for future use">
              ${icon("settings")}<span>Settings</span>
            </button>
          </nav>
          <div class="sidebar-footer">
            <span class="status-dot"></span>
            <span>Local analytics</span>
          </div>
        </aside>

        <section class="dashboard-main">
          <header class="dashboard-heading">
            <div>
              <p class="eyebrow">NETWORK OVERVIEW</p>
              <h1>Network Traffic Dashboard</h1>
              <p class="muted">A simple overview of DNS activity and usage patterns.</p>
            </div>
            <div class="heading-actions">
              <label for="range-select">Time range</label>
              <select id="range-select" aria-label="Select time range">
                <option value="24h" ${state.range === "24h" ? "selected" : ""}>Last 24 hours</option>
                <option value="7d" ${state.range === "7d" ? "selected" : ""}>Last 7 days</option>
              </select>
              <button class="refresh-button" id="refresh-button">Refresh</button>
            </div>
          </header>

          <p id="dashboard-status" role="status" aria-live="polite">
            ${state.loading ? "Loading analytics…" : ""}
          </p>

          ${state.error ? `
            <div class="error-state" role="alert">
              <strong>Could not load dashboard data.</strong>
              <p>${escapeHTML(state.error)}</p>
              <p>Make sure Flask is running and try refreshing.</p>
              <button id="retry-button">Try again</button>
            </div>` : ""}

          <div class="metrics">
            <article class="metric card">
              <span class="metric-label">Active Devices</span>
              <span class="metric-value">${number(summary.active_clients)}</span>
              <span class="metric-note">${rangeLabel}</span>
            </article>
            <article class="metric card">
              <span class="metric-label">DNS Requests</span>
              <span class="metric-value">${number(summary.total_dns_requests)}</span>
              <span class="metric-note">${rangeLabel}</span>
            </article>
            <article class="metric card">
              <span class="metric-label">Top Category</span>
              <span class="metric-value metric-category">${escapeHTML(topCategory)}</span>
              <span class="metric-note">${number(categoryTotal)} classified requests</span>
            </article>
            <article class="metric card">
              <span class="metric-label">Unusual Activity</span>
              <span class="metric-value">${number(alerts)}</span>
              <span class="metric-note">Items meeting the current rule</span>
            </article>
          </div>

          <div class="chart-grid">
            <article class="card">
              <div class="card-heading">
                <div>
                  <h2>Usage Categories</h2>
                  <p>DNS requests with completed classifications</p>
                </div>
              </div>
              ${renderCategoryChart(categories)}
            </article>

            <article class="card">
              <div class="card-heading">
                <div>
                  <h2>DNS Traffic Over Time</h2>
                  <p>Requests grouped into hourly intervals</p>
                </div>
              </div>
              ${renderTrafficChart(state.traffic)}
            </article>
          </div>

          <div class="detail-grid">
            <article class="card activity-card">
              <div class="card-heading">
                <div>
                  <h2>Top Domains</h2>
                  <p>Aggregated DNS request counts</p>
                </div>
                <button class="text-button" data-view="Domains">View all available ↗</button>
              </div>
              ${renderDomainTable(state.domains)}
            </article>

            <article class="card activity-card">
              <div class="card-heading">
                <div>
                  <h2>Activity Overview</h2>
                  <p>Current rule-based observations</p>
                </div>
              </div>
              ${renderAlertSummary()}
            </article>
          </div>

          ${recentMarkup()}

          <footer class="dashboard-footer">
            <span>Kestrel · Lightweight DNS usage analytics</span>
            <span>Classification results are estimates, not guarantees.</span>
          </footer>
        </section>
      </div>
    </div>`;
}

function renderAlertSummary() {
  if (!state.alerts.length) {
    return `
      <div class="empty-message">
        <strong>No activity items met the current rule.</strong>
        <p>This does not guarantee that all network activity is safe.</p>
      </div>`;
  }

  return `
    <div class="alert-summary">
      <p><strong>${number(state.alerts.length)}</strong>
        activity item(s) met the current DNS request threshold.</p>
      <p>These are prompts for review, not proof of malicious activity.</p>
      <button class="text-button" data-view="Alerts">Review alert summary ↗</button>
    </div>`;
}

function visionBoardMarkup() {
  return `
    <div class="standalone">
      <div class="preview-note">
        <span>KESTREL · Project vision board</span>
        <a href="/dashboard">Back to dashboard ↗</a>
      </div>
      <section class="dashboard-main vision-board">
        <header class="dashboard-heading">
          <div>
            <p class="eyebrow">TEAM GOOD FRIENDS</p>
            <h1>Kestrel</h1>
            <p class="muted">Intelligent Web Traffic Classification and Simple Usage Analytics</p>
          </div>
        </header>
        <div class="detail-grid">
          <article class="card">
            <h2>Our goal</h2>
            <p>Give small businesses a straightforward way to understand DNS traffic and general network usage without needing a dedicated cybersecurity team.</p>
          </article>
          <article class="card">
            <h2>How it works</h2>
            <p>Network DNS data is captured, processed, classified, stored, and summarized in a dashboard.</p>
          </article>
          <article class="card">
            <h2>What it shows</h2>
            <p>Aggregated request counts, usage categories, common domains, traffic over time, and simple rule-based activity observations.</p>
          </article>
          <article class="card">
            <h2>Privacy and limitations</h2>
            <p>Kestrel is designed for authorized test networks. DNS metadata can still be sensitive. Categories and activity rules provide insights, not definitive security judgments.</p>
          </article>
        </div>
        <div class="card">
          <h2>Data pipeline</h2>
          <p>Network → Capture → Process → Classify → Store → Analyze → Dashboard</p>
          <p><a href="/dashboard">Open the live analytics dashboard ↗</a></p>
        </div>
      </section>
    </div>`;
}

function ensureDialog() {
  let dialog = document.getElementById("detail-dialog");
  if (dialog) return dialog;

  dialog = document.createElement("dialog");
  dialog.id = "detail-dialog";
  dialog.className = "detail-dialog";
  dialog.innerHTML = `
    <form method="dialog">
      <button class="dialog-close" aria-label="Close dialog">×</button>
    </form>
    <div id="dialog-content"></div>`;
  document.body.append(dialog);

  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });

  return dialog;
}

function showDialog(title, content) {
  const dialog = ensureDialog();
  document.getElementById("dialog-content").innerHTML =
    `<h2>${escapeHTML(title)}</h2>${content}`;

  if (typeof dialog.showModal === "function") {
    dialog.showModal();
  } else {
    dialog.setAttribute("open", "");
  }
}

function openView(view) {
  if (view === "Dashboard") return;

  if (view === "Devices") {
    showDialog(
      "Device Overview",
      `<p>This dashboard displays the number of distinct devices in the selected time range.</p>
       <p>Individual device IP addresses are not shown here.</p>`
    );
    return;
  }

  if (view === "Domains") {
    showDialog(
      "Top Domains",
      renderDomainTable(state.domains)
    );
    return;
  }

  if (view === "Alerts") {
    const content = state.alerts.length
      ? `<p>${number(state.alerts.length)} activity item(s) met the configured DNS request threshold.</p>
         <p>Threshold: ${number(state.alerts[0].threshold)} requests in the selected time range.</p>
         <p>Individual device addresses are intentionally hidden in this dashboard.</p>
         <p>High DNS request counts can have legitimate explanations and should be investigated in context.</p>`
      : `<p>No activity items met the current threshold in this time range.</p>
         <p>This does not guarantee that all activity is safe.</p>`;

    showDialog("Activity Review", content);
    return;
  }

}

function attachEvents() {
  const rangeSelect = document.getElementById("range-select");
  const refreshButton = document.getElementById("refresh-button");
  const retryButton = document.getElementById("retry-button");

  if (rangeSelect) {
    rangeSelect.addEventListener("change", async event => {
      state.range = event.target.value === "7d" ? "7d" : "24h";
      await loadDashboard();
    });
  }

  if (refreshButton) {
    refreshButton.addEventListener("click", loadDashboard);
  }

  if (retryButton) {
    retryButton.addEventListener("click", loadDashboard);
  }

  document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => openView(button.dataset.view));
  });
}

async function loadDashboard() {
  state.loading = true;
  state.error = "";

  const app = document.getElementById("app");
  app.innerHTML = dashboardMarkup();
  attachEvents();

  try {
    const [summary, domains, traffic, alerts, recent] = await Promise.all([
      fetchJSON(API.summary),
      fetchJSON(API.domains),
      fetchJSON(API.traffic),
      fetchJSON(API.alerts),
      fetchJSON(API.recent)
    ]);

    state.summary = summary;
    state.domains = Array.isArray(domains.domains) ? domains.domains : [];
    state.traffic = Array.isArray(traffic.traffic) ? traffic.traffic : [];
    state.alerts = Array.isArray(alerts.alerts) ? alerts.alerts : [];
    state.recent = Array.isArray(recent.events) ? recent.events : [];
  } catch (error) {
    state.error = error instanceof Error
      ? error.message
      : "An unknown error occurred.";
  } finally {
    state.loading = false;
    app.innerHTML = dashboardMarkup();
    attachEvents();

    const status = document.getElementById("dashboard-status");
    if (status) {
      status.textContent = state.error
        ? "Dashboard data could not be loaded."
        : `Updated ${new Date().toLocaleTimeString()}`;
    }
  }
}

async function start() {
  const app = document.getElementById("app");

  if (!app) return;

  if (document.body.dataset.page === "vision-board") {
    app.innerHTML = visionBoardMarkup();
    return;
  }

  await loadDashboard();
  setInterval(() => {
    if (!state.loading && !document.querySelector("dialog[open]")) loadDashboard();
  }, 3000);
}

document.addEventListener("DOMContentLoaded", start);
