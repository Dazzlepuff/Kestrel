
"use strict";

/* KESTREL - Network Traffic Dashboard */

const API = {
  summary: "/api/summary",
  domains: "/api/top-domains",
  traffic: "/api/traffic-over-time",
  alerts: "/api/alerts",
  recent: "/api/recent-classifications"
};

const state = {
  range: "24h",
  excludeUnknown: readUnknownFilter(),
  summary: null,
  domains: [],
  traffic: [],
  alerts: [],
  recent: [],
  loading: true,
  error: ""
};

let dashboardRequest = 0;

function readUnknownFilter() {
  try {
    return localStorage.getItem("kestrel.hideUnknown") === "true";
  } catch {
    return false;
  }
}

const COLORS = [
  "#0876ff",
  "#49a5ff",
  "#72c8d8",
  "#8b91ed",
  "#a9c9f2",
  "#f0b66d",
  "#e98ca7",
  "#9aabc0"
];

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

function formatNumber(value) {
  const n = Number(value);
  return Number.isFinite(n) ? new Intl.NumberFormat().format(n) : "0";
}

function percentage(value, total) {
  if (!Number(total) || !Number.isFinite(Number(value))) return 0;
  return Math.round((Number(value) / Number(total)) * 100);
}

function getWindow() {
  const end = Math.floor(Date.now() / 1000) + 1;
  const duration = state.range === "7d"
    ? 7 * 24 * 60 * 60
    : 24 * 60 * 60;

  return { start: end - duration, end };
}

function makeURL(path, window = getWindow(), excludeUnknown = state.excludeUnknown) {
  const { start, end } = window;
  const params = new URLSearchParams({
    start: String(start),
    end: String(end)
  });
  if (excludeUnknown) params.set("exclude_unknown", "true");

  return `${path}?${params.toString()}`;
}

async function fetchJSON(path, window, excludeUnknown) {
  const response = await fetch(makeURL(path, window, excludeUnknown), {
    headers: { Accept: "application/json" }
  });

  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error(`${path} did not return valid JSON.`);
  }

  if (!response.ok) {
    throw new Error(
      `${path} returned HTTP ${response.status}` +
      (data?.error ? `: ${data.error}` : "")
    );
  }

  if (data?.error) {
    throw new Error(data.error);
  }

  return data;
}

/* SVG icons */

function icon(name) {
  const drawings = {
    dashboard: `
      <rect x="3" y="3" width="7" height="7" rx="1"/>
      <rect x="14" y="3" width="7" height="7" rx="1"/>
      <rect x="3" y="14" width="7" height="7" rx="1"/>
      <rect x="14" y="14" width="7" height="7" rx="1"/>`,
    devices: `
      <rect x="3" y="4" width="18" height="13" rx="2"/>
      <path d="M8 21h8M12 17v4"/>`,
    domains: `
      <circle cx="12" cy="12" r="9"/>
      <path d="M3 12h18M12 3a15 15 0 0 1 0 18
      M12 3a15 15 0 0 0 0 18"/>`,
    alerts: `
      <path d="m12 3 10 18H2L12 3Z"/>
      <path d="M12 9v5m0 3h.01"/>`
  };

  return `
    <svg viewBox="0 0 24 24" width="20" height="20"
      fill="none" stroke="currentColor" stroke-width="1.7"
      stroke-linecap="round" stroke-linejoin="round"
      aria-hidden="true">
      ${drawings[name] || drawings.dashboard}
    </svg>`;
}

/* Category chart */

function getCategories() {
  return Array.isArray(state.summary?.category_counts)
    ? state.summary.category_counts
    : [];
}

function categoryCount(item) {
  return Math.max(0, Number(item.dns_requests) || 0);
}

function renderCategoryChart(categories) {
  const total = categories.reduce(
    (sum, item) => sum + categoryCount(item), 0
  );

  const donutStyle = `
    width:140px;
    height:140px;
    flex:0 0 140px;
    border-radius:50%;
    display:flex;
    align-items:center;
    justify-content:center;
    margin:0 auto;
  `;

  const centerStyle = `
    width:82px;
    height:82px;
    border-radius:50%;
    background:#fff;
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:center;
    text-align:center;
    line-height:1.35;
    color:#07346a;
  `;

  if (!total) {
    return `
      <div style="display:flex;flex-direction:column;
        align-items:center;justify-content:center;
        gap:12px;min-height:190px;padding:12px;text-align:center;">
        <div style="${donutStyle};background:#eaf3fc;">
          <div style="${centerStyle}">
            <strong style="font-size:22px;">0</strong>
            <span style="font-size:11px;">classified</span>
          </div>
        </div>
        <p style="color:#6885a5;font-size:12px;margin:0;">
          No completed category data is available yet.
        </p>
      </div>`;
  }

  let current = 0;

  const slices = categories.map((item, index) => {
    const next = current + categoryCount(item) / total * 100;
    const slice = `${COLORS[index % COLORS.length]} ${current}% ${next}%`;
    current = next;
    return slice;
  });

  const legend = categories.map((item, index) => {
    const count = categoryCount(item);
    const label = item.label || item.category_id || "Other";
    const color = COLORS[index % COLORS.length];
    const pct = Math.round(count / total * 100);

    return `
      <div class="legend-item"
        style="display:grid;grid-template-columns:9px minmax(0,1fr) auto;
        align-items:center;gap:8px;margin:9px 0;font-size:12px;">
        <span style="width:8px;height:8px;border-radius:50%;
          background:${color};"></span>
        <span style="overflow-wrap:anywhere;">
          ${escapeHTML(label)}
        </span>
        <strong>${pct}%</strong>
      </div>`;
  }).join("");

  return `
    <div style="display:flex;align-items:center;justify-content:center;
      gap:22px;min-height:175px;padding:10px 4px;flex-wrap:wrap;">
      <div style="${donutStyle};
        background:conic-gradient(${slices.join(",")});">
        <div style="${centerStyle}">
          <strong style="font-size:22px;">${formatNumber(total)}</strong>
          <span style="font-size:11px;">classified</span>
        </div>
      </div>
      <div style="flex:1;min-width:120px;">
        ${legend}
      </div>
    </div>`;
}

/* DNS traffic chart */

function renderTrafficChart(rows, window = null) {
  if (!Array.isArray(rows) || !rows.length) {
    return `
      <div class="traffic-chart empty-chart">
        <p>No traffic data is available for this time range yet.</p>
      </div>`;
  }

  const width = 640;
  const height = 190;
  const left = 42;
  const right = 12;
  const top = 14;
  const bottom = 34;

  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;

  const interval = 60 * 60;

  /*
   * Create hourly positions across the selected time range.
   * Missing intervals are shown as zero requests, not invented traffic.
   */
  const buckets = new Map();

  for (const row of rows) {
    const timestamp = Number(row.time_window);
    const count = Math.max(0, Number(row.dns_requests) || 0);

    if (!Number.isFinite(timestamp)) continue;

    const bucketTime = Math.floor(timestamp / interval) * interval;
    buckets.set(
      bucketTime,
      (buckets.get(bucketTime) || 0) + count
    );
  }

  if (!buckets.size) return renderTrafficChart([]);
  const firstHour = window
    ? Math.floor(window.start / interval) * interval
    : Math.min(...buckets.keys());
  const lastHour = window
    ? Math.floor((window.end - 1) / interval) * interval
    : Math.max(...buckets.keys());
  const hours = [];

  for (let time = firstHour; time <= lastHour; time += interval) {
    hours.push({
      time,
      count: buckets.get(time) || 0
    });
  }

  const maxValue = Math.max(
    1,
    ...hours.map(hour => hour.count)
  );

  const points = hours.map((hour, index) => {
    const x = hours.length === 1
      ? left + chartWidth / 2
      : left + index / (hours.length - 1) * chartWidth;

    const y = top + chartHeight -
      hour.count / maxValue * chartHeight;

    return { x, y, count: hour.count, time: hour.time };
  });

  const linePoints = points
    .map(point => `${point.x},${point.y}`)
    .join(" ");

  const areaPoints = [
    `${points[0].x},${top + chartHeight}`,
    ...points.map(point => `${point.x},${point.y}`),
    `${points[points.length - 1].x},${top + chartHeight}`
  ].join(" ");

  const grid = [0, 0.5, 1].map(fraction => {
    const y = top + chartHeight * fraction;
    const value = Math.round(maxValue * (1 - fraction));

    return `
      <line x1="${left}" y1="${y}"
        x2="${width - right}" y2="${y}"
        stroke="#e3effb" stroke-width="1"/>
      <text x="${left - 8}" y="${y + 4}"
        text-anchor="end" fill="#6885a5" font-size="10">
        ${value}
      </text>`;
  }).join("");


const labelStep = state.range === "7d" ? 12 : 3;

const labelIndexes = [];

for (let i = 0; i < points.length; i += labelStep) {
  labelIndexes.push(i);
}

// Always show the final time label.
if (
  labelIndexes[labelIndexes.length - 1] !== points.length - 1
) {
  labelIndexes.push(points.length - 1);
}


  const labels = labelIndexes.map(index => {
    const point = points[index];
    const label = new Date(point.time * 1000).toLocaleTimeString([], {
      hour: "numeric"
    });

    return `
      <text x="${point.x}" y="${height - 8}" text-anchor="middle"
        fill="#6885a5" font-size="10">${escapeHTML(label)}</text>`;
  }).join("");

  /*
   * Draw a small bar for every interval as well as the filled area.
   * This keeps quiet hours visible without making up request counts.
   */
  const barWidth = Math.max(
    2,
    Math.min(12, chartWidth / Math.max(points.length, 1) * 0.65)
  );

  const bars = points.map(point => {
    const barHeight = point.count / maxValue * chartHeight;
    const y = top + chartHeight - barHeight;

    return `
      <rect
        x="${point.x - barWidth / 2}"
        y="${y}"
        width="${barWidth}"
        height="${Math.max(point.count > 0 ? 2 : 0, barHeight)}"
        rx="2"
        fill="#0876ff"
        opacity="${point.count > 0 ? 0.65 : 0}">
        <title>${new Date(point.time * 1000).toLocaleString()}:
          ${point.count} DNS requests</title>
      </rect>`;
  }).join("");

  const dots = points.map(point => `
    <circle cx="${point.x}" cy="${point.y}" r="3.5" fill="#0876ff">
      <title>${point.count} DNS requests</title>
    </circle>`).join("");

  return `
    <div class="traffic-chart" style="width:100%;min-width:0;padding-top:14px;margin-top:8px;">
      <svg viewBox="0 0 ${width} ${height}"
        role="img"
        aria-label="DNS requests over time"
        style="display:block;width:100%;height:auto;max-height:190px;">

        <defs>
          <linearGradient id="trafficFill"
            x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#0876ff"
              stop-opacity="0.35"/>
            <stop offset="100%" stop-color="#0876ff"
              stop-opacity="0.02"/>
          </linearGradient>
        </defs>

        ${grid}

        <polygon points="${areaPoints}"
          fill="url(#trafficFill)"/>

        ${bars}
        ${dots}

        <polyline points="${linePoints}"
          fill="none"
          stroke="#0876ff"
          stroke-width="2.5"
          stroke-linejoin="round"
          stroke-linecap="round"/>

        ${labels}
      </svg>
    </div>`;
}

/* Domains table */

function renderDomainTable(domains) {
  if (!domains.length) {
    return `
      <p style="color:#6885a5;font-size:13px;">
        No domain summary data is available yet.
      </p>`;
  }

  return `
    <div style="width:100%;overflow-x:auto;">
      <table style="width:100%;border-collapse:collapse;text-align:left;">
        <thead>
          <tr>
            <th style="padding:10px 8px;border-bottom:1px solid #e3effb;">
              Domain
            </th>
            <th style="padding:10px 8px;border-bottom:1px solid #e3effb;">
              DNS requests
            </th>
          </tr>
        </thead>
        <tbody>
          ${domains.map(item => `
            <tr>
              <td style="padding:10px 8px;border-bottom:1px solid #eef4fb;">
                ${escapeHTML(item.domain || "Unknown")}
              </td>
              <td style="padding:10px 8px;border-bottom:1px solid #eef4fb;">
                ${formatNumber(item.dns_requests)}
              </td>
            </tr>
          `).join("")}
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
    <p>Latest 20 ${state.excludeUnknown ? "requests with known categories" : "requests"} across all time, including manual tests.</p>
    <div class="recent-table-wrap"><table><thead><tr><th>Domain</th><th>Client</th><th>Classification</th></tr></thead>
    <tbody>${state.recent.map(row => `<tr><td>${escapeHTML(row.domain)}</td><td>${escapeHTML(row.client_ip)}</td>
      <td>${escapeHTML(classificationText(row))}</td></tr>`).join("") || `<tr><td colspan="3">${state.excludeUnknown ? "No requests with known categories. Turn off Hide Unknown to show all requests." : "No requests yet."}</td></tr>`}</tbody></table></div>
  </article>`;
}

function dashboardMarkup() {
  const summary = state.summary || {};
  const categories = getCategories();
  const totalClassified = categories.reduce(
    (sum, item) => sum + categoryCount(item), 0
  );

  const topCategory = [...categories].sort(
    (a, b) => categoryCount(b) - categoryCount(a)
  )[0];

  const topCategoryLabel = totalClassified
    ? (topCategory?.label || topCategory?.category_id || "Other")
    : "Not available";

  const rangeLabel = state.range === "7d"
    ? "Last 7 days"
    : "Last 24 hours";

  return `
    <div class="standalone">
      <div class="dashboard-shell">

        <aside class="sidebar">
          <a class="brand" href="/dashboard">
            <span class="brand-mark">K</span>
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
              <span class="nav-count">${formatNumber(state.alerts.length)}</span>
            </button>
          </nav>

          <div class="sidebar-footer">
            <span class="status-dot"></span>
            <span>Local analytics</span>
          </div>
        </aside>

        <main class="dashboard-main">
          <header class="dashboard-heading">
            <div>
              <p class="eyebrow">NETWORK OVERVIEW</p>
              <h1>Network Traffic Dashboard</h1>
              <p class="muted">
                A simple overview of DNS activity and usage patterns.
              </p>
            </div>

            <div class="heading-actions">
              <label class="category-filter" for="hide-unknown">
                <input id="hide-unknown" type="checkbox" ${state.excludeUnknown ? "checked" : ""}
                  aria-describedby="category-filter-status">
                Hide Unknown
              </label>
              <label for="range-select">Time range</label>
              <select id="range-select" aria-label="Select time range">
                <option value="24h" ${state.range === "24h" ? "selected" : ""}>
                  Last 24 hours
                </option>
                <option value="7d" ${state.range === "7d" ? "selected" : ""}>
                  Last 7 days
                </option>
              </select>
              <button id="refresh-button" class="refresh-button">
                Refresh
              </button>
            </div>
          </header>

          <p id="dashboard-status" role="status" aria-live="polite">
            ${state.loading ? "Loading analytics…" : ""}
          </p>
          <p id="category-filter-status" class="filter-note">
            ${state.excludeUnknown
              ? `Unknown and unclassified requests are hidden${state.summary ? ` (${formatNumber(summary.excluded_dns_requests)} in this time range)` : ""}. Counts and percentages reflect shown requests.`
              : "Showing all categories, including Unknown."}
          </p>

          ${state.error ? `
            <div class="error-state" role="alert">
              <strong>Some dashboard data could not load.</strong>
              <ul>
                <li>${escapeHTML(state.error)}</li>
              </ul>
              <button id="retry-button">Try again</button>
            </div>
          ` : ""}

          <section class="metrics">
            <article class="metric card">
              <span class="metric-label">Active Client IPs</span>
              <span class="metric-value">
                ${formatNumber(summary.active_clients)}
              </span>
              <span class="metric-note">${rangeLabel}</span>
            </article>

            <article class="metric card">
              <span class="metric-label">DNS Requests</span>
              <span class="metric-value">
                ${formatNumber(summary.total_dns_requests)}
              </span>
              <span class="metric-note">${rangeLabel}</span>
            </article>

            <article class="metric card">
              <span class="metric-label">Top Category</span>
              <span class="metric-value metric-category">
                ${escapeHTML(topCategoryLabel)}
              </span>
              <span class="metric-note">
                ${formatNumber(totalClassified)} classified requests
              </span>
            </article>

            <article class="metric card">
              <span class="metric-label">Unusual Activity</span>
              <span class="metric-value">
                ${formatNumber(state.alerts.length)}
              </span>
              <span class="metric-note">Items meeting current rules</span>
            </article>
          </section>

          <section class="chart-grid">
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
              ${renderTrafficChart(state.traffic, getWindow())}
            </article>
          </section>

          <section class="detail-grid">
            <article class="card activity-card">
              <div class="card-heading">
                <div>
                  <h2>Top Domains</h2>
                  <p>Aggregated DNS request counts</p>
                </div>
                <button class="text-button" data-view="Domains">
                  View details ↗
                </button>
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

              ${state.alerts.length
                ? `<p><strong>${formatNumber(state.alerts.length)}</strong>
                    item(s) met the current activity rule.</p>
                   <p class="muted">
                    These observations are not proof of malicious activity.
                   </p>`
                : `<p class="muted">
                    No items met the current rule in this time range.
                    This does not guarantee that all activity is safe.
                   </p>`
              }
            </article>
          </section>

          ${recentMarkup()}
          <footer class="dashboard-footer">
            <span>Kestrel · Lightweight DNS usage analytics</span>
            <span>Classification results may be incomplete.</span>
            <span>DNS counts do not measure bandwidth or time spent. NAT may combine clients.</span>
          </footer>
        </main>
      </div>
    </div>`;
}

/* Separate vision-board page */

function visionBoardMarkup() {
  return `
    <div class="standalone">
      <div class="preview-note">
        <span>KESTREL · Project vision board</span>
        <a href="/dashboard">Back to dashboard ↗</a>
      </div>

      <main class="dashboard-main">
        <header class="dashboard-heading">
          <div>
            <p class="eyebrow">TEAM GOOD FRIENDS</p>
            <h1>Kestrel</h1>
            <p class="muted">
              Intelligent Web Traffic Classification and Simple Usage Analytics
            </p>
          </div>
        </header>

        <section class="detail-grid">
          <article class="card">
            <h2>Our goal</h2>
            <p>
              Help small businesses understand general DNS usage without
              needing a dedicated cybersecurity team.
            </p>
          </article>

          <article class="card">
            <h2>How it works</h2>
            <p>
              Capture DNS metadata, process it, classify requests,
              store results, and show usage summaries.
            </p>
          </article>

          <article class="card">
            <h2>What it shows</h2>
            <p>
              Request counts, usage categories, common domains,
              traffic over time, and simple activity observations.
            </p>
          </article>

          <article class="card">
            <h2>Privacy and limitations</h2>
            <p>
              Kestrel is designed for authorized test networks.
              DNS metadata can be sensitive, and classifications
              are estimates rather than security guarantees.
            </p>
          </article>
        </section>

        <article class="card">
          <h2>Data pipeline</h2>
          <p>
            Network → Capture → Process → Classify → Store → Analyze → Dashboard
          </p>
          <a href="/dashboard">Open dashboard ↗</a>
        </article>
      </main>
    </div>`;
}

/* Navigation dialogs */

function showDialog(title, content) {
  let dialog = document.getElementById("detail-dialog");

  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.id = "detail-dialog";
    dialog.className = "detail-dialog";
    dialog.innerHTML = `
      <form method="dialog">
        <button class="dialog-close" aria-label="Close">×</button>
      </form>
      <div id="dialog-content"></div>`;
    document.body.appendChild(dialog);

    dialog.addEventListener("click", event => {
      if (event.target === dialog) dialog.close();
    });
  }

  dialog.querySelector("#dialog-content").innerHTML =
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
    showDialog("Device Overview", `
      <p>
        The dashboard shows the number of distinct client IPs seen
        in the selected time range.
      </p>
      <p>NAT or DNS forwarding can combine devices under one IP address.</p>`);
  }

  if (view === "Domains") {
    showDialog("Top Domains", renderDomainTable(state.domains));
  }

  if (view === "Alerts") {
    showDialog("Activity Review", state.alerts.length
      ? `<p>${formatNumber(state.alerts.length)}
          item(s) met the current activity rule.</p>
         <p>High request counts can have legitimate explanations
          and should be investigated in context.</p>`
      : `<p>No items met the current rule in this time range.</p>
         <p>This does not guarantee that all activity is safe.</p>`);
  }

}

/* Events and API loading */

function attachEvents() {
  const rangeSelect = document.getElementById("range-select");
  const refreshButton = document.getElementById("refresh-button");
  const retryButton = document.getElementById("retry-button");
  const unknownFilter = document.getElementById("hide-unknown");

  if (unknownFilter) {
    unknownFilter.addEventListener("change", async event => {
      state.excludeUnknown = event.target.checked;
      try {
        localStorage.setItem("kestrel.hideUnknown", String(state.excludeUnknown));
      } catch { /* Filtering still works when browser storage is unavailable. */ }
      state.summary = null;
      state.domains = [];
      state.traffic = [];
      state.alerts = [];
      state.recent = [];
      await loadDashboard();
      document.getElementById("hide-unknown")?.focus();
    });
  }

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
  const app = document.getElementById("app");
  if (!app) return;

  const requestId = ++dashboardRequest;
  const excludeUnknown = state.excludeUnknown;

  state.loading = true;
  state.error = "";

  app.innerHTML = dashboardMarkup();
  attachEvents();

  try {
    const window = getWindow();
    const [summary, domains, traffic, alerts, recent] = await Promise.all([
      fetchJSON(API.summary, window, excludeUnknown),
      fetchJSON(API.domains, window, excludeUnknown),
      fetchJSON(API.traffic, window, excludeUnknown),
      fetchJSON(API.alerts, window, excludeUnknown),
      fetchJSON(API.recent, window, excludeUnknown)
    ]);

    if (requestId !== dashboardRequest) return;

    state.summary = summary;
    state.domains = Array.isArray(domains.domains) ? domains.domains : [];
    state.traffic = Array.isArray(traffic.traffic) ? traffic.traffic : [];
    state.alerts = Array.isArray(alerts.alerts) ? alerts.alerts : [];
    state.recent = Array.isArray(recent.events) ? recent.events : [];
  } catch (error) {
    if (requestId !== dashboardRequest) return;
    state.error = error instanceof Error
      ? error.message
      : "An unknown error occurred.";
  } finally {
    if (requestId === dashboardRequest) {
      state.loading = false;
      app.innerHTML = dashboardMarkup();
      attachEvents();

      const status = document.getElementById("dashboard-status");

      if (status) {
        status.textContent = state.error
          ? "Dashboard data could not load. See details below."
          : `Updated ${new Date().toLocaleTimeString()}`;
      }
    }
  }
}

/* Start the correct page */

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
