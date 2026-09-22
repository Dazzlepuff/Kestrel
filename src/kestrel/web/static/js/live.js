async function refresh() {
  const status = document.getElementById('status');
  try {
    const response = await fetch('/api/events', { cache: 'no-store', signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    document.getElementById('total').textContent = data.total;
    const rows = data.events.map(event => {
      const row = document.createElement('tr');
      for (const value of [new Date(event.timestamp * 1000).toLocaleString(), event.client_ip, event.domain]) {
        const cell = document.createElement('td');
        cell.textContent = value;
        row.append(cell);
      }
      return row;
    });
    document.getElementById('events').replaceChildren(...rows);
    status.textContent = data.total ? `Updated ${new Date().toLocaleTimeString()}` : 'Connected. Waiting for DNS records.';
  } catch (error) {
    status.textContent = `Connection unavailable; displayed records may be stale. ${error.message}`;
  } finally {
    setTimeout(refresh, 3000);
  }
}
refresh();
