/**
 * app.js — HSR Route Selection Dashboard
 * Fetches data from the FastAPI backend and renders:
 *   1. Leaflet corridor map
 *   2. Criteria & raw data table
 *   3. AHP weights bar chart
 *   4. MCDM podium + scores chart
 *   5. TOPSIS cross-validation chart
 *   6. Full calculation trace table
 *   7. Academic reconciliation panels
 */

const API = 'http://127.0.0.1:8000';

const ROUTE_COLORS = {
  'Route 1': '#3B82F6',
  'Route 2': '#EF4444',
  'Route 3': '#10B981',
};

const ROUTE_EMOJIS = { 'Route 1': '🔵', 'Route 2': '🔴', 'Route 3': '🟢' };

// ── Utility ────────────────────────────────────────────────────────────────────
const $ = (id) => document.getElementById(id);

function fmt(n, digits = 4) {
  return typeof n === 'number' ? n.toFixed(digits) : n;
}

function fmtPct(n) {
  return (n * 100).toFixed(1) + '%';
}

// ── Chart.js Global Defaults ───────────────────────────────────────────────────
Chart.defaults.color = '#94A3B8';
Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
Chart.defaults.font.size = 12;

// ═══════════════════════════════════════════════════════════════════════════════
//  1. LEAFLET MAP
// ═══════════════════════════════════════════════════════════════════════════════
async function initMap() {
  const map = L.map('map', {
    center: [17.8, 75.5],
    zoom: 6,
    zoomControl: true,
  });

  // Dark tile layer
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '© OpenStreetMap © CARTO',
    maxZoom: 18,
  }).addTo(map);

  try {
    const geojson = await fetchJSON('/api/geojson');
    const bounds = [];

    geojson.features.forEach((feature) => {
      const props = feature.properties;
      const geom = feature.geometry;

      // Resolve route name from properties (supports both 'route' and 'name' keys)
      const routeName = props.route || props.name || `Route ${props.id}`;
      const routeColor = ROUTE_COLORS[routeName] || '#3B82F6';

      if (geom.type === 'LineString') {
        const latlngs = geom.coordinates.map(([lng, lat]) => [lat, lng]);

        // Outer glow
        L.polyline(latlngs, {
          color: routeColor,
          weight: 8,
          opacity: 0.15,
        }).addTo(map);

        // Main line
        const line = L.polyline(latlngs, {
          color: routeColor,
          weight: 3,
          opacity: 0.9,
          dashArray: routeName === 'Route 2' ? '8 5' : null,
        }).addTo(map);

        // Build popup from available properties
        let popupContent = `<strong style="color:${routeColor}">${routeName}</strong>`;
        if (props.length_km) popupContent += `<br/><span style="color:#94A3B8">Length: ~${props.length_km} km</span>`;
        if (props.key_stations) popupContent += `<br/><span style="color:#94A3B8">Stations: ${props.key_stations.join(' → ')}</span>`;
        if (props.description) popupContent += `<br/><em style="color:#60A5FA">${props.description}</em>`;
        line.bindPopup(popupContent);

        latlngs.forEach((ll) => bounds.push(ll));

      } else if (geom.type === 'Point') {
        const [lng, lat] = geom.coordinates;
        const isShared = props.route === 'all';
        const iconHtml = isShared
          ? `<div style="background:linear-gradient(135deg,#1a237e,#006064);width:14px;height:14px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 8px rgba(59,130,246,0.5)"></div>`
          : `<div style="background:${routeColor};width:10px;height:10px;border-radius:50%;border:1.5px solid rgba(255,255,255,0.5)"></div>`;

        const marker = L.marker([lat, lng], {
          icon: L.divIcon({ html: iconHtml, iconSize: [14, 14], iconAnchor: [7, 7], className: '' }),
        }).addTo(map);

        marker.bindTooltip(props.name || routeName, { direction: 'top', offset: [0, -8], className: '' });
      }
    });

    if (bounds.length) map.fitBounds(bounds, { padding: [30, 30] });

  } catch (e) {
    console.warn('GeoJSON load failed:', e);
  }
}

// ═══════════════════════════════════════════════════════════════════════════════
//  2. CRITERIA TABLE
// ═══════════════════════════════════════════════════════════════════════════════
async function renderCriteriaTable(criteriaData) {
  const tbody = $('criteria-tbody');
  tbody.innerHTML = '';

  criteriaData.criteria.forEach((c) => {
    const vals = c.values;
    const rawNums = Object.values(vals);
    const best = c.type === 'cost' ? Math.min(...rawNums) : Math.max(...rawNums);
    const worst = c.type === 'cost' ? Math.max(...rawNums) : Math.min(...rawNums);

    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><strong>${c.name}</strong><br/><small style="color:#4A5568">${c.description.substring(0, 55)}…</small></td>
      <td><span class="type-badge type-${c.type}">${c.type.toUpperCase()}</span></td>
      <td class="val-mono" style="color:#94A3B8">${c.unit}</td>
      ${['Route 1','Route 2','Route 3'].map(r => {
        const v = vals[r];
        const cls = v === best ? 'val-best' : v === worst ? 'val-worst' : '';
        return `<td class="val-mono ${cls}">${fmt(v, 3)}</td>`;
      }).join('')}
    `;
    tbody.appendChild(tr);
  });
}

// ═══════════════════════════════════════════════════════════════════════════════
//  3. AHP WEIGHTS CHART
// ═══════════════════════════════════════════════════════════════════════════════
let ahpChart = null;

async function renderAHPChart(ahpData) {
  const labels = Object.keys(ahpData.weights);
  const data = Object.values(ahpData.weights);

  // Update consistency badge
  $('consistency-label').textContent = `${ahpData.consistency_label} | λmax=${fmt(ahpData.lambda_max, 3)} | CI=${fmt(ahpData.ci, 4)} | CR=${fmt(ahpData.cr, 4)}`;
  $('cr-badge').textContent = `CR = ${fmt(ahpData.cr, 4)} ✓`;

  if (ahpChart) ahpChart.destroy();

  const ctx = $('ahp-chart').getContext('2d');
  ahpChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{
        label: 'Priority Weight',
        data: data,
        backgroundColor: data.map(v => `rgba(59,130,246,${0.4 + v * 1.5})`),
        borderColor: '#3B82F6',
        borderWidth: 1,
        borderRadius: 5,
      }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => ` Weight: ${fmtPct(ctx.raw)} (${fmt(ctx.raw, 5)})`,
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
          max: 0.45,
          grid: { color: 'rgba(255,255,255,0.04)' },
          ticks: { callback: (v) => fmtPct(v) },
        },
        y: { grid: { display: false } },
      },
    },
  });
}

// ═══════════════════════════════════════════════════════════════════════════════
//  4. MCDM SCORES — PODIUM + CHART
// ═══════════════════════════════════════════════════════════════════════════════
let scoresChart = null;

async function renderMCDMScores(mcdmData) {
  const { ranking, scores } = mcdmData;

  // Winner badge
  const winner = ranking[0].route;
  $('winner-badge').textContent = `🏆 Winner: ${winner}`;

  // Podium
  const podiumEl = $('podium');
  podiumEl.innerHTML = '';
  ranking.forEach((item) => {
    const div = document.createElement('div');
    div.className = `podium-item rank-${item.rank}`;
    div.innerHTML = `
      <div class="podium-rank">${item.rank === 1 ? '🥇' : item.rank === 2 ? '🥈' : '🥉'}</div>
      <div class="podium-route">${ROUTE_EMOJIS[item.route]} ${item.route}</div>
      <div class="podium-score">${fmt(item.score, 3)}</div>
      <div class="podium-label">MCDM Score</div>
    `;
    podiumEl.appendChild(div);
  });

  // Bar chart
  const labels = ranking.map((r) => r.route);
  const data = ranking.map((r) => r.score);
  const colors = ranking.map((r) => ROUTE_COLORS[r.route]);

  if (scoresChart) scoresChart.destroy();

  const ctx = $('scores-chart').getContext('2d');
  scoresChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'MCDM Score',
        data,
        backgroundColor: colors.map(c => c + '55'),
        borderColor: colors,
        borderWidth: 2,
        borderRadius: 8,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => ` MCDM Score: ${fmt(c.raw, 5)}` } },
      },
      scales: {
        y: {
          beginAtZero: true,
          max: 1.0,
          grid: { color: 'rgba(255,255,255,0.05)' },
        },
        x: { grid: { display: false } },
      },
    },
  });
}

// ═══════════════════════════════════════════════════════════════════════════════
//  5. TOPSIS CHART
// ═══════════════════════════════════════════════════════════════════════════════
let topsisChart = null;

async function renderTOPSIS(topsisData, mcdmRanking) {
  const { ranking, scores } = topsisData;
  const routes = ranking.map((r) => r.route);
  const data = ranking.map((r) => r.closeness_score);
  const colors = routes.map((r) => ROUTE_COLORS[r]);

  if (topsisChart) topsisChart.destroy();

  const ctx = $('topsis-chart').getContext('2d');
  topsisChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: routes,
      datasets: [{
        label: 'TOPSIS Closeness (C_i)',
        data,
        backgroundColor: colors.map(c => c + '55'),
        borderColor: colors,
        borderWidth: 2,
        borderRadius: 8,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => ` Closeness C_i: ${fmt(c.raw, 5)}` } },
      },
      scales: {
        y: {
          beginAtZero: true,
          max: 1.0,
          grid: { color: 'rgba(255,255,255,0.05)' },
        },
        x: { grid: { display: false } },
      },
    },
  });

  // Agreement note
  const mcdmWinner = mcdmRanking[0].route;
  const topsisWinner = ranking[0].route;
  const agrees = mcdmWinner === topsisWinner;

  $('topsis-agreement').textContent = agrees
    ? `✅ TOPSIS and MCDM agree: ${topsisWinner} is the optimal alignment. Independent cross-validation confirmed.`
    : `⚠️ Ranking divergence detected: MCDM picks ${mcdmWinner}, TOPSIS picks ${topsisWinner}. Review weights and criteria directions.`;
}

// ═══════════════════════════════════════════════════════════════════════════════
//  6. CALCULATION TRACE TABLE
// ═══════════════════════════════════════════════════════════════════════════════
async function renderTraceTable(mcdmData, normTrace) {
  const { scores, trace } = mcdmData;
  const tbody = $('trace-tbody');
  tbody.innerHTML = '';

  const normByID = {};
  normTrace.forEach((n) => { normByID[n.criterion_id] = n; });

  const routes = ['Route 1', 'Route 2', 'Route 3'];
  const maxContrib = {};
  routes.forEach((r) => {
    maxContrib[r] = Math.max(...trace.map((t) => t.contributions[r]?.w_j_x_R_ij ?? 0));
  });
  const globalMax = Math.max(...Object.values(maxContrib));

  trace.forEach((t) => {
    const norm = normByID[t.criterion_id];
    const ctype = norm?.type ?? '';
    const tr = document.createElement('tr');

    const makeContrib = (route) => {
      const c = t.contributions[route];
      if (!c) return '<td>—</td>';
      const barWidth = Math.round((c.w_j_x_R_ij / (globalMax || 1)) * 80);
      const color = ROUTE_COLORS[route];
      return `<td>
        <div class="contrib-bar">
          <span>${fmt(c.w_j_x_R_ij, 5)}</span>
          <div class="contrib-fill" style="width:${barWidth}px;background:${color}55;border:1px solid ${color}88"></div>
        </div>
      </td>`;
    };

    tr.innerHTML = `
      <td><strong>${norm?.criterion_name ?? t.criterion_id}</strong></td>
      <td><span class="type-badge type-${ctype}">${ctype.toUpperCase()}</span></td>
      <td class="val-mono">${fmt(t.weight, 5)}</td>
      ${routes.map(r => `<td class="val-mono">${fmt(t.contributions[r]?.R_ij, 5)}</td>`).join('')}
      ${routes.map(r => makeContrib(r)).join('')}
    `;
    tbody.appendChild(tr);
  });

  // Footer totals
  const tfoot = $('trace-tfoot');
  tfoot.innerHTML = `<tr>
    <td colspan="3" style="font-weight:700;font-size:12px;color:#94A3B8">TOTAL SCORE (S_i)</td>
    ${routes.map((r) => `<td></td>`).join('')}
    ${routes.map((r) => {
      const isWinner = r === 'Route 3';
      return `<td class="val-mono" style="color:${ROUTE_COLORS[r]};font-weight:700">${fmt(scores[r], 5)}</td>`;
    }).join('')}
  </tr>`;
}

// ═══════════════════════════════════════════════════════════════════════════════
//  7. RECONCILIATION PANELS
// ═══════════════════════════════════════════════════════════════════════════════
function renderReconciliation(mcdmData) {
  const rec = mcdmData.stage_reconciliation;
  const anomaly = mcdmData.route2_anomaly;
  const grid = $('reconciliation-grid');

  grid.innerHTML = `
    <div class="recon-panel stage-1">
      <h3>⚖️ Stage 1 — AHP Weighting</h3>
      <p>${rec.stage_1_ahp.description}</p>
      <p class="recon-note">${rec.stage_1_ahp.note}</p>
    </div>
    <div class="recon-panel stage-2">
      <h3>🏆 Stage 2 — MCDM Scoring</h3>
      <p>${rec.stage_2_mcdm.description}</p>
      <p style="margin-top:8px;font-family:'JetBrains Mono',monospace;font-size:12px;color:#34D399">${rec.stage_2_mcdm.output}</p>
      <p class="recon-note">${rec.stage_2_mcdm.note}</p>
    </div>
    <div class="recon-panel anomaly">
      <h3>🔍 Route 2 Anomaly Diagnosis</h3>
      <p>${anomaly.explanation}</p>
      <div class="recon-note">
        ${Object.entries(anomaly.scores).map(([r, s]) =>
          `<strong style="color:${ROUTE_COLORS[r]}">${r}</strong>: ${fmt(s, 5)}`
        ).join(' &nbsp;|&nbsp; ')}
      </div>
    </div>
    <div class="recon-panel stage-2" style="grid-column:1/-1">
      <h3>📋 Contradiction Resolution</h3>
      <p>${rec.contradiction_resolution}</p>
    </div>
  `;
}

// ═══════════════════════════════════════════════════════════════════════════════
//  MAIN — Fetch everything and render
// ═══════════════════════════════════════════════════════════════════════════════
async function fetchJSON(path) {
  const res = await fetch(API + path);
  if (!res.ok) throw new Error(`API ${path} returned ${res.status}`);
  return res.json();
}

async function main() {
  try {
    // Fetch all data in parallel
    const [criteriaData, ahpData, resultsData, topsisData] = await Promise.all([
      fetchJSON('/api/criteria'),
      fetchJSON('/api/ahp'),
      fetchJSON('/api/results'),
      fetchJSON('/api/topsis'),
    ]);

    const { mcdm, normalization_trace } = resultsData;

    // Render all components
    await initMap();
    renderCriteriaTable(criteriaData);
    renderAHPChart(ahpData);
    renderMCDMScores(mcdm);
    renderTOPSIS(topsisData, mcdm.ranking);
    renderTraceTable(mcdm, normalization_trace);
    renderReconciliation(mcdm);

  } catch (err) {
    console.error('Dashboard load error:', err);

    // Show graceful error state
    document.querySelectorAll('.loading-cell').forEach((el) => {
      el.textContent = `⚠️ Cannot connect to API (http://127.0.0.1:8000). Start the backend: cd backend && uvicorn main:app --reload`;
      el.style.color = '#FCA5A5';
    });

    $('cr-badge').textContent = 'API Offline';
    $('cr-badge').className = 'badge badge-red';
    $('winner-badge').textContent = 'Start Backend Server';
    $('winner-badge').className = 'badge badge-amber';
  }
}

document.addEventListener('DOMContentLoaded', main);
