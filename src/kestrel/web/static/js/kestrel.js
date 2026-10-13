/* Shared presentation components. All traffic values are illustrative demo data. */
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
  return `<svg class="icon ${cls}" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.monitor}</svg>`;
}
const categories = [['Streaming',45,'streaming'],['Work/Productivity',25,'work'],['Social Media',15,'social'],['Gaming',10,'gaming'],['Other',5,'other']];
function donut() { return '<div class="donut" role="img" aria-label="Streaming 45%, Work/Productivity 25%, Social Media 15%, Gaming 10%, Other 5%"><strong>45%</strong></div>'; }
function legend() { return `<ul class="legend">${categories.map(([name,value,color]) => `<li><i class="dot ${color}"></i><span>${name}</span><span>${value}%</span></li>`).join('')}</ul>`; }
function trafficChart() {
  return `<svg class="traffic-chart" viewBox="0 0 440 164" role="img" aria-label="Illustrative traffic over 24 hours, trending upward with a late afternoon peak">
    <defs><linearGradient id="chart-fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#9bcbff" stop-opacity=".5"/><stop offset="1" stop-color="#d8edff" stop-opacity=".12"/></linearGradient></defs>
    <g stroke="#e1edfa" stroke-width="1">${[18,48,78,108,138].map(y=>`<path d="M40 ${y}H425"/>`).join('')}${[40,136,232,328,425].map(x=>`<path d="M${x} 18V138"/>`).join('')}</g>
    <g fill="#12487e" font-size="11">${[400,300,200,100,0].map((v,i)=>`<text x="23" y="${22+i*30}" text-anchor="end">${v}</text>`).join('')}<text x="28" y="158">12 AM</text><text x="125" y="158">6 AM</text><text x="220" y="158">12 PM</text><text x="318" y="158">6 PM</text><text x="405" y="158">12 AM</text></g>
    <path d="M40 90 56 109 72 111 88 104 104 110 120 97 136 105 151 95 166 101 183 97 198 77 214 100 229 92 244 87 260 90 275 76 291 81 307 66 322 72 338 63 353 56 367 59 381 45 397 65 412 64 425 75V138H40Z" fill="url(#chart-fill)"/>
    <path d="M40 90 56 109 72 111 88 104 104 110 120 97 136 105 151 95 166 101 183 97 198 77 214 100 229 92 244 87 260 90 275 76 291 81 307 66 322 72 338 63 353 56 367 59 381 45 397 65 412 64 425 75" fill="none" stroke="#2476ff" stroke-width="2.3"/>
  </svg>`;
}
function domainTable() {
  const rows = [['youtube.com','Streaming','streaming',324],['google.com','Work/Productivity','work',198],['reddit.com','Social Media','social',142],['github.com','Work/Productivity','work',97],['steam.com','Gaming','gaming',76]];
  return `<table><thead><tr><th>#</th><th>Domain</th><th>Category</th><th>Visits</th></tr></thead><tbody>${rows.map((r,i)=>`<tr><td>${i+1}</td><td>${r[0]}</td><td><i class="dot ${r[2]}"></i>${r[1]}</td><td>${r[3]}</td></tr>`).join('')}</tbody></table>`;
}
function dashboard() {
  return `<div class="dashboard-shell">
    <aside class="sidebar"><a class="brand" href="dashboard.html" aria-label="Kestrel dashboard"><span class="bird-mark"></span><strong>KESTREL</strong></a>
      <nav aria-label="Dashboard navigation">${[['monitor','Dashboard'],['server','Devices'],['globe','Domains'],['alert','Alerts'],['gear','Settings']].map(([i,n],index)=>`<button class="nav-item ${index===0?'active':''}" data-view="${n}" ${index===0?'aria-current="page"':''}>${icon(i)}<span>${n}</span></button>`).join('')}</nav>
    </aside>
    <section class="dashboard-main" aria-label="Network traffic overview"><header class="dashboard-heading"><h2>Network Traffic Dashboard</h2><span>▦ Last 24 hours</span></header>
      <div class="metrics">${[['users','Active Devices','5','↑ 1 since last hour','cyan'],['file','DNS Requests','1,245','↑ 12% vs. previous day','blue'],['play','Top Category','Streaming','45% of traffic','purple'],['alert','Unusual Activity','2','requires attention','orange']].map(([i,n,v,s,c])=>`<article class="metric"><span class="metric-icon ${c}">${icon(i)}</span><div><h3>${n}</h3><strong>${v}</strong><small>${s}</small></div></article>`).join('')}</div>
      <div class="chart-grid"><article class="card"><h3>Traffic by Category</h3><div class="category-chart">${donut()}${legend()}</div></article><article class="card"><h3>Traffic Over Time</h3>${trafficChart()}</article></div>
      <div class="detail-grid"><article class="card"><h3>Most Visited Domains</h3>${domainTable()}</article><article class="activity-card">${icon('alert')}<div><h3>Potentially Unusual Activity</h3><p>Device 192.168.1.10 has generated<br> significantly more DNS requests than normal.</p><div class="activity-stats"><span>Current: 850 requests<br>Normal: 250 requests</span><strong>↑ 240%</strong></div><button class="primary" data-details>View Details</button></div></article></div>
    </section>
  </div>`;
}
function sectionHeading(n,title,subtitle='') { return `<header class="section-heading"><span>${n}</span><div><h2>${title}</h2>${subtitle?`<p>${subtitle}</p>`:''}</div></header>`; }
function workflow() {
  return [['monitor','Network Activity','Devices on your network<br>make DNS requests.','navy'],['database','Collect','DNS requests + network metadata','blue'],['gear','Classify','Known domain → Database<br>Unknown domain → ML Model','purple'],['database','Store','SQLite Database','green'],['chart','Analyze','Usage + trends + unusual activity','cyan'],['monitor','Display','Kestrel Dashboard','navy']].map(([i,t,d,c])=>`<div class="workflow-step ${c}"><span class="round-icon">${icon(i)}</span><div><h3>${t}</h3><p>${d}</p></div></div>`).join('');
}
function systemDiagram() {
  return `<div class="system-diagram" aria-label="System architecture: test network to collector and classifier; known domains use the database, unknown domains use the ML model; results enter SQLite, analysis, API, and dashboard.">
    <div class="system-top"><div class="network">${icon('globe')}<strong>Test Network</strong><small>(Authorized)</small></div><span class="arrow">→</span><div class="system-node">${icon('server')}<strong>DNS / Metadata<br>Collector</strong></div><span class="arrow">→</span><div class="system-node">${icon('file')}<strong>Domain Classifier</strong></div></div>
    <div class="split-line"></div><div class="system-branches"><div><div class="branch-label green">Known Domain<br>(From Database)</div><span class="down-arrow">↓</span><div class="system-node green">${icon('database')}<strong>Domain Database</strong></div></div><div><div class="branch-label purple">Unknown Domain</div><span class="down-arrow">↓</span><div class="system-node purple">${icon('brain')}<strong>ML Model</strong></div></div></div>
    <div class="join-line"></div><span class="center-arrow">↓</span><div class="system-node sqlite">${icon('database')}<strong>SQLite Database</strong></div><div class="split-line bottom-split"></div>
    <div class="system-bottom"><div class="system-node">${icon('gear')}<strong>Analysis Engine</strong></div><span class="arrow">→</span><div class="system-node">${icon('cloud')}<strong>Kestrel API</strong></div><span class="arrow">→</span><div class="system-node">${icon('monitor')}<strong>Web Dashboard</strong></div></div>
  </div>`;
}
function mockups() {
  return `<div class="mockup-grid"><div><h3>2. Device Details</h3><div class="device-mockup"><aside>‹</aside><div class="device-info"><b>Device: 192.168.1.10</b><br>DNS Requests: 452<div class="device-charts">${donut()}<ul class="legend">${[['Streaming',50,'streaming'],['Social Media',25,'social'],['Gaming',10,'gaming'],['Work/Productivity',15,'work']].map(([n,v,c])=>`<li><i class="dot ${c}"></i><span>${n}</span><span>${v}%</span></li>`).join('')}</ul></div></div><div class="mini-domains"><h4>Most Visited Domains</h4><p>1. &nbsp; youtube.com</p><p>2. &nbsp; reddit.com</p><p>3. &nbsp; github.com</p></div></div></div><div><h3>3. Activity Details (Alert + Unknown Domain)</h3><div class="mini-alert">${icon('alert')}<div><b>Potentially Unusual Activity</b><br>Device: 192.168.1.10<br>Current Requests: 850 &nbsp; Normal: 250</div><button class="primary" data-details>View Details</button></div><div class="unknown-domain">${icon('globe')}<div><b>Unknown Domain</b><br>exampledomain.com<br>ML Prediction: Gaming &nbsp; Confidence: 87% <small>(Model prediction, not a guarantee)</small></div></div></div></div>`;
}
function visionBoard() {
  const features = [['search','DNS Traffic<br>Monitoring','Collects DNS requests and basic network metadata.'],['file','Domain<br>Classification','Turns domains into easy-to-understand categories.'],['brain','Machine Learning<br>for Unknown Domains','Predicts the category for domains not in the predefined list.'],['chart','Network<br>Analytics Dashboard','Shows devices, categories, domains, trends, and bandwidth usage.'],['alert','Unusual Activity<br>Detection','Identifies activity that is noticeably different from normal usage.']];
  const benefits = [['check','Simple','Easy-to-understand categories and visuals.'],['users','Accessible','Designed for users without advanced cybersecurity knowledge.'],['shield','Privacy-Focused','Uses DNS and network metadata, not traffic contents.'],['bulb','Actionable','Helps users understand usage patterns and notice unusual activity.']];
  return `<div class="vision-board"><header class="board-banner"><div class="board-brand"><span class="bird-mark"></span><div><h1>KESTREL</h1><p>Intelligent Web Traffic Classification and Simple Usage Analytics</p></div></div><div class="target-user">${icon('users')}<div><h2>Target User</h2><p>Small business owners and small-business IT staff<br>who need an easy way to understand network activity<br>without advanced cybersecurity knowledge.</p></div></div><strong class="tagline">Simple insights.<br>Safer networks.<br>Stronger businesses.</strong></header>
    <div class="board-top"><section class="board-section final-product">${sectionHeading(1,'FINAL PRODUCT','Main Dashboard')}${dashboard()}</section><section class="board-section user-workflow">${sectionHeading(2,'USER WORKFLOW','How Kestrel works')}<div class="workflow">${workflow()}</div></section><section class="board-section components">${sectionHeading(3,'MAJOR SYSTEM COMPONENTS','How the pieces fit together')}${systemDiagram()}</section></div>
    <div class="board-middle"><section class="board-section features">${sectionHeading(4,'KEY FEATURES')}<div class="feature-grid">${features.map(([i,t,d],n)=>`<article>${icon(i)}<h3>${n+1}. ${t}</h3><p>${d}</p></article>`).join('')}</div></section><section class="board-section benefits">${sectionHeading(5,'WHAT MAKES KESTREL DIFFERENT?')}<h3 class="benefit-intro">Kestrel turns complicated network data<br>into information that a small business<br>can actually understand.</h3><div class="benefit-grid">${benefits.map(([i,t,d])=>`<article>${icon(i)}<h3>${t}</h3><p>${d}</p></article>`).join('')}</div></section></div>
    <div class="board-bottom"><section class="board-section mockups">${sectionHeading(6,'ADDITIONAL SCREENS / MOCKUPS')}${mockups()}</section><footer class="board-footer"><h2>Kestrel gives small businesses<br>the visibility they need.</h2><p>Understand what’s happening on your network,<br>spot unusual activity, and make informed decisions<br>— without the complexity of enterprise tools.</p></footer></div>
  </div>`;
}
const boardPage = document.body.dataset.page === 'vision-board';
document.getElementById('app').innerHTML = boardPage ? visionBoard() : `<div class="standalone"><div class="preview-note"><span>KESTREL · Dashboard preview · Demo data</span><a href="vision-board.html">View vision board ↗</a></div>${dashboard()}</div>`;
const dialog = document.createElement('dialog');
dialog.className = 'detail-dialog';
dialog.innerHTML = '<form method="dialog"><button class="dialog-close" aria-label="Close dialog">×</button></form><div id="dialog-content"></div>';
document.body.append(dialog);
function showDialog(title, content) { document.getElementById('dialog-content').innerHTML = `<h2>${title}</h2>${content}`; dialog.showModal(); }
document.querySelectorAll('[data-details]').forEach(button => button.addEventListener('click', () => showDialog('Potentially Unusual Activity','<p class="demo-label">Illustrative demo data</p><p>Device <strong>192.168.1.10</strong> generated <strong>850 DNS requests</strong>, compared with a baseline of <strong>250</strong>: a <strong>240% increase</strong>.</p><p>This change is a prompt for investigation; it does not establish that activity is malicious.</p><hr><h3>Unknown domain</h3><p>exampledomain.com<br>ML prediction: Gaming · Confidence: 87%</p><small>Model prediction, not a guarantee.</small>')));
document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => {
  const view = button.dataset.view;
  if (view === 'Dashboard') return;
  const content = {
    Devices: '<p class="demo-label">Demo data · 5 active devices</p><p>Featured device: <strong>192.168.1.10</strong></p><p>DNS requests: 452</p><p>Streaming: 50% · Social Media: 25% · Gaming: 10% · Work/Productivity: 15%</p>',
    Domains: domainTable(),
    Alerts: '<p>2 illustrative activity items: an increase in DNS requests and an unknown-domain prediction.</p><p>Use View Details on the dashboard to inspect the sample alert.</p>',
    Settings: '<p>This is a frontend preview. Capture configuration, data retention, and alert thresholds will be connected when the backend is implemented.</p>'
  };
  showDialog(view, content[view]);
}));
dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
