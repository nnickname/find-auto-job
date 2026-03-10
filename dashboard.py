"""
Dashboard visual para Auto Find Job.
Muestra ofertas rankeadas con filtros, estadísticas y gráficos.
Ejecutar: python dashboard.py → http://localhost:5000
"""
import sqlite3
import os
from datetime import date
from flask import Flask, request, jsonify

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "jobs.db")

app = Flask(__name__)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def index():
    return HTML_TEMPLATE


@app.route("/api/jobs")
def api_jobs():
    """API endpoint para obtener ofertas con filtros."""
    min_score = request.args.get("min_score", 0, type=int)
    portal = request.args.get("portal", "")
    scraped_date = request.args.get("date", "")
    search = request.args.get("search", "").strip()
    limit = request.args.get("limit", 200, type=int)

    conn = get_db()
    query = "SELECT * FROM jobs WHERE score >= ?"
    params = [min_score]

    if portal:
        query += " AND portal = ?"
        params.append(portal)
    if scraped_date:
        query += " AND scraped_date = ?"
        params.append(scraped_date)
    if search:
        query += " AND (title LIKE ? OR company LIKE ? OR description LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])

    query += " ORDER BY score DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    jobs = [dict(r) for r in rows]
    conn.close()
    return jsonify(jobs)


@app.route("/api/stats")
def api_stats():
    """Estadísticas generales."""
    conn = get_db()

    # Por portal
    portals = conn.execute(
        "SELECT portal, COUNT(*) as cnt, ROUND(AVG(score),1) as avg_score, MAX(score) as max_score "
        "FROM jobs GROUP BY portal ORDER BY avg_score DESC"
    ).fetchall()

    # Por fecha
    dates = conn.execute(
        "SELECT scraped_date, COUNT(*) as cnt FROM jobs "
        "WHERE scraped_date IS NOT NULL GROUP BY scraped_date ORDER BY scraped_date DESC LIMIT 30"
    ).fetchall()

    # Distribución de scores
    tiers = conn.execute(
        "SELECT "
        "SUM(CASE WHEN score >= 80 THEN 1 ELSE 0 END) as excelente, "
        "SUM(CASE WHEN score >= 60 AND score < 80 THEN 1 ELSE 0 END) as muy_buena, "
        "SUM(CASE WHEN score >= 40 AND score < 60 THEN 1 ELSE 0 END) as buena, "
        "SUM(CASE WHEN score >= 20 AND score < 40 THEN 1 ELSE 0 END) as regular, "
        "SUM(CASE WHEN score < 20 THEN 1 ELSE 0 END) as baja, "
        "COUNT(*) as total "
        "FROM jobs"
    ).fetchone()

    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    conn.close()
    return jsonify({
        "portals": [dict(r) for r in portals],
        "dates": [dict(r) for r in dates],
        "tiers": dict(tiers),
        "total": total,
    })


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Auto Find Job — Dashboard</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:'Segoe UI',system-ui,sans-serif; background:#0f172a; color:#e2e8f0; }
.header { background:linear-gradient(135deg,#1e293b,#334155); padding:24px 32px; border-bottom:2px solid #3b82f6; }
.header h1 { font-size:24px; font-weight:700; }
.header h1 span { color:#3b82f6; }
.header p { color:#94a3b8; font-size:14px; margin-top:4px; }
.container { max-width:1400px; margin:0 auto; padding:20px; }

/* Stats cards */
.stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-bottom:20px; }
.stat-card { background:#1e293b; border-radius:12px; padding:16px; border:1px solid #334155; }
.stat-card .label { font-size:12px; color:#94a3b8; text-transform:uppercase; letter-spacing:1px; }
.stat-card .value { font-size:28px; font-weight:700; margin-top:4px; }
.stat-card .sub { font-size:12px; color:#64748b; margin-top:2px; }
.c-blue { color:#3b82f6; }
.c-green { color:#22c55e; }
.c-amber { color:#f59e0b; }
.c-purple { color:#a855f7; }
.c-red { color:#ef4444; }

/* Charts */
.charts { display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-bottom:20px; }
.chart-box { background:#1e293b; border-radius:12px; padding:20px; border:1px solid #334155; }
.chart-box h3 { font-size:14px; color:#94a3b8; margin-bottom:12px; }
.bar-row { display:flex; align-items:center; margin-bottom:6px; gap:8px; }
.bar-label { width:130px; font-size:13px; text-align:right; flex-shrink:0; }
.bar-track { flex:1; height:24px; background:#0f172a; border-radius:4px; overflow:hidden; position:relative; }
.bar-fill { height:100%; border-radius:4px; transition:width .6s ease; display:flex; align-items:center; padding-left:8px; font-size:11px; font-weight:600; }
.tier-excelente { background:linear-gradient(90deg,#ef4444,#f97316); }
.tier-muy_buena { background:linear-gradient(90deg,#f59e0b,#eab308); }
.tier-buena { background:linear-gradient(90deg,#22c55e,#16a34a); }
.tier-regular { background:linear-gradient(90deg,#3b82f6,#2563eb); }
.tier-baja { background:linear-gradient(90deg,#64748b,#475569); }
.portal-Computrabajo { background:#ef4444; }
.portal-Bumeran { background:#f59e0b; }
.portal-GetOnBoard { background:#22c55e; }
.portal-OCC { background:#3b82f6; }
.portal-Trabajando { background:#a855f7; }
.portal-LinkedIn { background:#0a66c2; }

/* Filters */
.filters { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:16px; align-items:center; }
.filters label { font-size:12px; color:#94a3b8; }
.filters select, .filters input { background:#1e293b; color:#e2e8f0; border:1px solid #334155; border-radius:8px; padding:8px 12px; font-size:13px; outline:none; }
.filters select:focus, .filters input:focus { border-color:#3b82f6; }
.filters input[type=text] { width:220px; }
.filter-group { display:flex; flex-direction:column; gap:3px; }
.btn { background:#3b82f6; color:white; border:none; padding:8px 16px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }
.btn:hover { background:#2563eb; }
.btn-secondary { background:#334155; }
.btn-secondary:hover { background:#475569; }

/* Table */
.table-wrap { background:#1e293b; border-radius:12px; border:1px solid #334155; overflow:hidden; }
table { width:100%; border-collapse:collapse; }
thead th { background:#0f172a; padding:12px 16px; text-align:left; font-size:12px; color:#94a3b8; text-transform:uppercase; letter-spacing:1px; position:sticky; top:0; cursor:pointer; user-select:none; }
thead th:hover { color:#e2e8f0; }
tbody tr { border-top:1px solid #1a2332; transition:background .15s; }
tbody tr:hover { background:#1a2744; }
td { padding:10px 16px; font-size:13px; vertical-align:top; }
.score-badge { display:inline-block; padding:3px 10px; border-radius:20px; font-weight:700; font-size:13px; min-width:44px; text-align:center; }
.score-fire { background:#7f1d1d; color:#fca5a5; }
.score-star { background:#713f12; color:#fde68a; }
.score-good { background:#14532d; color:#86efac; }
.score-ok { background:#1e3a5f; color:#93c5fd; }
.score-low { background:#1e293b; color:#64748b; }
.portal-tag { display:inline-block; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; }
.pt-computrabajo { background:#7f1d1d40; color:#fca5a5; }
.pt-bumeran { background:#71401240; color:#fde68a; }
.pt-getonboard { background:#14532d40; color:#86efac; }
.pt-occ { background:#1e3a5f40; color:#93c5fd; }
.pt-trabajando { background:#3b1a5f40; color:#d8b4fe; }
.pt-linkedin { background:#0a66c240; color:#70b5f9; }
a { color:#60a5fa; text-decoration:none; }
a:hover { text-decoration:underline; }
.title-cell { max-width:350px; }
.company-cell { color:#cbd5e1; }
.location-cell { color:#94a3b8; font-size:12px; }
.salary-cell { color:#22c55e; font-size:12px; font-weight:600; }
.date-cell { color:#64748b; font-size:12px; }
.db-path { font-size:11px; color:#475569; margin-top:8px; }
.empty-state { text-align:center; padding:40px; color:#64748b; }

@media (max-width:900px) {
  .charts { grid-template-columns:1fr; }
  .stats { grid-template-columns:repeat(2,1fr); }
}
</style>
</head>
<body>

<div class="header">
  <h1>🔍 Auto Find <span>Job</span> — Dashboard</h1>
  <p>Ofertas de empleo LATAM rankeadas según tu CV</p>
  <p class="db-path" id="dbPath"></p>
</div>

<div class="container">
  <!-- Stats -->
  <div class="stats" id="statsCards"></div>

  <!-- Charts -->
  <div class="charts">
    <div class="chart-box">
      <h3>📊 Distribución por Score</h3>
      <div id="tierChart"></div>
    </div>
    <div class="chart-box">
      <h3>🌐 Ofertas por Portal</h3>
      <div id="portalChart"></div>
    </div>
  </div>

  <!-- Filters -->
  <div class="filters">
    <div class="filter-group">
      <label>Score mínimo</label>
      <select id="fScore">
        <option value="0">Todos</option>
        <option value="20">≥ 20 Regular+</option>
        <option value="40" selected>≥ 40 Buena+</option>
        <option value="60">≥ 60 Muy Buena+</option>
        <option value="80">≥ 80 Excelente</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Portal</label>
      <select id="fPortal">
        <option value="">Todos</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Fecha</label>
      <select id="fDate">
        <option value="">Todas</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Buscar</label>
      <input type="text" id="fSearch" placeholder="titulo, empresa, tecnología...">
    </div>
    <div class="filter-group">
      <label>&nbsp;</label>
      <button class="btn" onclick="loadJobs()">Filtrar</button>
    </div>
  </div>

  <!-- Table -->
  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th onclick="sortBy('score')">#</th>
          <th onclick="sortBy('score')">Score</th>
          <th onclick="sortBy('title')">Puesto</th>
          <th onclick="sortBy('company')">Empresa</th>
          <th onclick="sortBy('portal')">Portal</th>
          <th onclick="sortBy('location')">Ubicación</th>
          <th onclick="sortBy('salary')">Salario</th>
          <th onclick="sortBy('scraped_date')">Fecha</th>
        </tr>
      </thead>
      <tbody id="jobsBody"></tbody>
    </table>
    <div class="empty-state" id="emptyState" style="display:none">No hay ofertas con estos filtros</div>
  </div>
</div>

<script>
let allJobs = [];
let sortField = 'score';
let sortDir = -1;

async function loadStats() {
  const r = await fetch('/api/stats');
  const d = await r.json();

  // Cards
  const fire = d.tiers.excelente || 0;
  const star = d.tiers.muy_buena || 0;
  const good = d.tiers.buena || 0;
  document.getElementById('statsCards').innerHTML = `
    <div class="stat-card"><div class="label">Total Ofertas</div><div class="value c-blue">${d.total}</div></div>
    <div class="stat-card"><div class="label">🔥 Excelente (80+)</div><div class="value c-red">${fire}</div></div>
    <div class="stat-card"><div class="label">⭐ Muy Buena (60+)</div><div class="value c-amber">${star}</div></div>
    <div class="stat-card"><div class="label">👍 Buena (40+)</div><div class="value c-green">${good}</div></div>
    <div class="stat-card"><div class="label">Portales Activos</div><div class="value c-purple">${d.portals.length}</div></div>
  `;

  // Tier chart
  const total = d.total || 1;
  const tiers = [
    {k:'excelente', label:'🔥 Excelente (80+)', v:d.tiers.excelente||0},
    {k:'muy_buena', label:'⭐ Muy Buena (60-79)', v:d.tiers.muy_buena||0},
    {k:'buena', label:'👍 Buena (40-59)', v:d.tiers.buena||0},
    {k:'regular', label:'🔹 Regular (20-39)', v:d.tiers.regular||0},
    {k:'baja', label:'⚪ Baja (<20)', v:d.tiers.baja||0},
  ];
  document.getElementById('tierChart').innerHTML = tiers.map(t =>
    `<div class="bar-row">
      <div class="bar-label">${t.label}</div>
      <div class="bar-track">
        <div class="bar-fill tier-${t.k}" style="width:${Math.max(2,t.v/total*100)}%">${t.v}</div>
      </div>
    </div>`
  ).join('');

  // Portal chart
  const maxP = Math.max(...d.portals.map(p=>p.cnt), 1);
  document.getElementById('portalChart').innerHTML = d.portals.map(p =>
    `<div class="bar-row">
      <div class="bar-label">${p.portal} <span style="color:#64748b">(avg ${p.avg_score})</span></div>
      <div class="bar-track">
        <div class="bar-fill portal-${p.portal.split(' ')[0]}" style="width:${Math.max(2,p.cnt/maxP*100)}%">${p.cnt}</div>
      </div>
    </div>`
  ).join('');

  // Fill filter dropdowns
  const fPortal = document.getElementById('fPortal');
  d.portals.forEach(p => {
    const o = document.createElement('option');
    o.value = p.portal; o.textContent = p.portal;
    fPortal.appendChild(o);
  });
  const fDate = document.getElementById('fDate');
  d.dates.forEach(dt => {
    const o = document.createElement('option');
    o.value = dt.scraped_date; o.textContent = `${dt.scraped_date} (${dt.cnt})`;
    fDate.appendChild(o);
  });
}

async function loadJobs() {
  const params = new URLSearchParams({
    min_score: document.getElementById('fScore').value,
    portal: document.getElementById('fPortal').value,
    date: document.getElementById('fDate').value,
    search: document.getElementById('fSearch').value,
    limit: 200,
  });
  const r = await fetch('/api/jobs?' + params);
  allJobs = await r.json();
  renderTable();
}

function sortBy(field) {
  if (sortField === field) sortDir *= -1;
  else { sortField = field; sortDir = field === 'score' ? -1 : 1; }
  renderTable();
}

function scoreClass(s) {
  if (s >= 80) return 'score-fire';
  if (s >= 60) return 'score-star';
  if (s >= 40) return 'score-good';
  if (s >= 20) return 'score-ok';
  return 'score-low';
}
function portalClass(p) {
  const n = p.toLowerCase().replace(/[^a-z]/g,'');
  if (n.includes('compu')) return 'pt-computrabajo';
  if (n.includes('bumer')) return 'pt-bumeran';
  if (n.includes('geton')) return 'pt-getonboard';
  if (n.includes('occ')) return 'pt-occ';
  if (n.includes('trabaj')) return 'pt-trabajando';
  if (n.includes('linked')) return 'pt-linkedin';
  return '';
}

function renderTable() {
  const sorted = [...allJobs].sort((a,b) => {
    let va = a[sortField] || '', vb = b[sortField] || '';
    if (typeof va === 'number') return (va - vb) * sortDir;
    return String(va).localeCompare(String(vb)) * sortDir;
  });

  const tbody = document.getElementById('jobsBody');
  const empty = document.getElementById('emptyState');

  if (!sorted.length) {
    tbody.innerHTML = '';
    empty.style.display = 'block';
    return;
  }
  empty.style.display = 'none';

  tbody.innerHTML = sorted.map((j, i) => `
    <tr>
      <td>${i+1}</td>
      <td><span class="score-badge ${scoreClass(j.score)}">${j.score}</span></td>
      <td class="title-cell"><a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a></td>
      <td class="company-cell">${esc(j.company||'')}</td>
      <td><span class="portal-tag ${portalClass(j.portal)}">${esc(j.portal)}</span></td>
      <td class="location-cell">${esc(j.location||'')}</td>
      <td class="salary-cell">${esc(j.salary||'—')}</td>
      <td class="date-cell">${j.scraped_date||''}</td>
    </tr>
  `).join('');
}

function esc(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

// Enter key on search
document.getElementById('fSearch').addEventListener('keydown', e => {
  if (e.key === 'Enter') loadJobs();
});

// Init
loadStats().then(() => loadJobs());
</script>
</body>
</html>"""


if __name__ == "__main__":
    print()
    print("  🔍 Auto Find Job — Dashboard")
    print(f"  📂 Database: {os.path.abspath(DB_PATH)}")
    print("  🌐 http://localhost:5000")
    print()
    app.run(debug=False, port=5000)
