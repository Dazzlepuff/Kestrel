function tableRows(id, values) {
  const rows = values.map(values => {
    const row = document.createElement('tr');
    for (const value of values) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    }
    return row;
  });
  document.getElementById(id).replaceChildren(...rows);
}

async function getJSON(url) {
  const response = await fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function refresh() {
  const status = document.getElementById('status');
  try {
    const end = Date.now() / 1000;
    const params = `?start=${end - 86400}&end=${end}`;
    const [data, summary, domains, clients, hours, alerts] = await Promise.all([
      getJSON('/api/events'), getJSON('/api/summary' + params),
      getJSON('/api/top-domains' + params), getJSON('/api/client-activity' + params),
      getJSON('/api/traffic-over-time' + params), getJSON('/api/alerts' + params)
    ]);
    document.getElementById('total').textContent = data.total;
    document.getElementById('window-total').textContent = summary.total_dns_requests;
    document.getElementById('clients-total').textContent = summary.active_clients;
    tableRows('events', data.events.map(event => [
      new Date(event.timestamp * 1000).toLocaleString(), event.client_ip, event.domain
    ]));
    tableRows('categories', summary.category_counts.map(category => [
      category.label, category.dns_requests,
      summary.total_dns_requests ? `${(100 * category.dns_requests / summary.total_dns_requests).toFixed(1)}%` : '0%'
    ]));
    tableRows('domains', domains.domains.map(row => [row.domain, row.dns_requests]));
    tableRows('clients', clients.clients.map(row => [row.client_ip, row.dns_requests]));
    tableRows('hours', hours.traffic.map(row => [new Date(row.time_window * 1000).toLocaleString(), row.dns_requests]));
    document.getElementById('alerts').textContent = alerts.alerts.length
      ? alerts.alerts.map(alert => `${alert.client_ip}: ${alert.observed_requests} queries (threshold ${alert.threshold}).`).join(' ') + ' High counts alone do not establish abuse.'
      : 'No client IP reached the request-count threshold in this window.';
    status.textContent = data.total ? `Updated ${new Date().toLocaleTimeString()}` : 'Connected. Waiting for DNS records.';
  } catch (error) {
    status.textContent = `Connection unavailable; displayed records may be stale. ${error.message}`;
  } finally {
    setTimeout(refresh, 3000);
  }
}
refresh();
