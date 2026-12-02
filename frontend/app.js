const API =
  new URLSearchParams(location.search).get("api") || "http://127.0.0.1:8001";
const icons = {
  grid: "▦",
  globe: "◎",
  bug: "◈",
  scan: "⌁",
  file: "▤",
  shield: "⬡",
  users: "♙",
  settings: "⚙",
  bell: "♢",
  search: "⌕",
  arrow: "↗",
  clock: "◷",
  lock: "▣",
  sun: "☼",
  moon: "☾",
  check: "✓",
};
const state = {
  token: localStorage.getItem("asm_token"),
  user: JSON.parse(localStorage.getItem("asm_user") || "null"),
  page: "Dashboard",
  dashboard: null,
  assets: [],
  findings: [],
  scans: [],
  assignees: [],
  filter: "Todos",
  domain: "Todos",
  dark: true,
};
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
async function api(path, opts = {}) {
  const r = await fetch(API + path, {
    ...opts,
    headers: {
      "Content-Type": "application/json",
      ...(state.token ? { Authorization: "Bearer " + state.token } : {}),
      ...(opts.headers || {}),
    },
  });
  if (!r.ok) {
    let msg = "Error de conexión";
    try {
      msg = (await r.json()).detail || msg;
    } catch {}
    if (r.status === 401) {
      logout();
      throw Error(msg);
    }
    throw Error(msg);
  }
  if (r.headers.get("content-type")?.includes("application/json"))
    return r.json();
  return r;
}
function esc(x = "") {
  return String(x).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
}
function roleName() {
  return state.user?.role || "Invitado";
}
if (!state.user && location.hash === "#login") state.page = "Acceso";
const nav = [
  [
    "OVERVIEW",
    [
      ["Dashboard", "grid"],
      ["Superficie", "globe"],
      ["Hallazgos", "bug"],
      ["Escaneos", "scan"],
    ],
  ],
  [
    "GOBIERNO",
    [
      ["Reportes", "file"],
      ["Bitácora", "shield"],
      ["Usuarios", "users"],
      ["Configuración", "settings"],
    ],
  ],
];
function can(page) {
  const r = roleName();
  if (r === "Auditor") return page === "Bitácora";
  if (r === "Gestor") return ["Dashboard", "Reportes"].includes(page);
  return true;
}
function login() {
  document.body.innerHTML = `<main class="login-shell"><div class="login-card"><div class="brand-mark">${icons.globe}</div><div class="eyebrow">EXTERNAL ATTACK SURFACE</div><h1>ASM<span>·</span>Lite</h1><p>Visibilidad continua. Riesgo bajo control.</p><form id="login"><label>Usuario</label><input name="username" value="admin" autocomplete="username" required><label>Contraseña</label><input name="password" type="password" placeholder="Contraseña de administrador" required><button class="btn-primary">Ingresar <span>→</span></button><div class="login-note">Acceso de desarrollo · cambie la contraseña inicial</div><div id="login-error" class="error"></div></form><div class="login-foot">ENTORNO SEGURO · ESCANEO DESHABILITADO</div></div></main>`;
  $("#login").onsubmit = async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.target));
    try {
      const x = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(d),
      });
      state.token = x.access_token;
      state.user = x.user;
      localStorage.setItem("asm_token", state.token);
      localStorage.setItem("asm_user", JSON.stringify(state.user));
      render();
    } catch (err) {
      $("#login-error").textContent = err.message;
    }
  };
}
async function logout() {
  const token = state.token;
  state.token = null;
  state.user = null;
  localStorage.removeItem("asm_token");
  localStorage.removeItem("asm_user");
  if (token) {
    try {
      await fetch(API + "/api/auth/logout", {
        method: "POST",
        headers: { Authorization: "Bearer " + token },
      });
    } catch {}
  }
  login();
}
function layout() {
  document.body.innerHTML = `<div class="app"><aside class="sidebar"><div class="brand"><span class="brand-mark small">${icons.globe}</span><span>ASM<span>·</span>Lite</span></div><div class="workspace"><span class="pulse"></span><div><b>Superficie externa</b><small>Workspace · UNT</small></div><span class="chevron">⌄</span></div>${nav
    .map(
      ([section, items]) =>
        `<div class="nav-section">${section}</div>${items
          .filter(([p]) => can(p))
          .map(
            ([p, ic]) =>
              `<button class="nav-item ${state.page === p ? "active" : ""}" data-page="${p}"><span class="nav-icon">${icons[ic]}</span>${p}${p === "Hallazgos" && state.dashboard?.findings_open ? `<span class="nav-count">${state.dashboard.findings_open}</span>` : ""}</button>`,
          )
          .join("")}`,
    )
    .join(
      "",
    )}<div class="sidebar-bottom"><div class="safe-card"><span class="safe-icon">${icons.lock}</span><div><b>Modo seguro activo</b><small>Scanner deshabilitado</small></div><span class="status-dot"></span></div><button class="profile" id="profile"><div class="avatar">${(state.user?.name || "A").slice(0, 1)}</div><span><b>${esc(state.user?.name || "Iniciar sesión")}</b><small>${esc(roleName())}</small></span><span class="more">${state.user ? "···" : "→"}</span></button></div></aside><main class="main"><header class="topbar"><div class="crumb">ASM <span>/</span> <b>${esc(state.page)}</b></div><div class="top-actions"><span class="connected"><i></i> API ${state.dashboard ? "operativa" : "conectando"}</span><button class="icon-btn" id="theme" title="Cambiar tema">${state.dark ? icons.sun : icons.moon}</button><button class="icon-btn notify" title="Notificaciones">${icons.bell}</button><div class="top-avatar">${(state.user?.name || "A").slice(0, 1)}</div></div></header><div class="content" id="page"></div><footer><span><i class="green-dot"></i> Plataforma protegida</span><span>ASM-Lite <b>v1.0</b> <span class="footer-sep">·</span> Caso 09</span></footer></main><div id="toast"></div></div>`;
  $$("[data-page]").forEach(
    (b) =>
      (b.onclick = () => {
        state.page = b.dataset.page;
        render();
      }),
  );
  $("#profile").onclick = () => {
    if (!state.token) {
      login();
      return;
    }
    if (confirm("¿Cerrar sesión?")) logout();
  };
  $("#theme").onclick = () => {
    state.dark = !state.dark;
    document.body.classList.toggle("light", !state.dark);
    render();
  };
}
function toast(t) {
  const x = $("#toast");
  x.textContent = t;
  x.classList.add("show");
  setTimeout(() => x.classList.remove("show"), 3600);
}
function sever(s) {
  return `<span class="severity ${s.toLowerCase()}"><i></i>${esc(s)}</span>`;
}
function changeTag(s) {
  return `<span class="change ${s.toLowerCase()}">${s === "new" ? "Nuevo" : s === "changed" ? "Cambiado" : s === "removed" ? "Removido" : "Estable"}</span>`;
}
function chartLine(points) {
  const max = Math.max(1, ...points.map((p) => p.findings || 0));
  const pts = points
    .map((p, i) => `${30 + i * 70},${138 - (p.findings / max) * 92}`)
    .join(" ");
  return `<svg viewBox="0 0 520 170" class="line-chart" preserveAspectRatio="none"><defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#4bd6c2" stop-opacity=".22"/><stop offset="1" stop-color="#4bd6c2" stop-opacity="0"/></linearGradient></defs><path d="M${pts.replaceAll(" ", " L")} L${30 + (points.length - 1) * 70},170 L30,170 Z" fill="url(#area)"/><polyline points="${pts}" fill="none" stroke="#4bd6c2" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>${points.map((p, i) => `<circle cx="${30 + i * 70}" cy="${138 - (p.findings / max) * 92}" r="3.5" fill="#4bd6c2"/>`).join("")}</svg>`;
}
function dashboard() {
  let d = state.dashboard || {};
  const trend = d.trend || [];
  const sev = d.severity || {};
  const assetRows = state.assets.slice(0, 5);
  return `<div class="page-heading"><div><div class="eyebrow">MONITOREO DE SUPERFICIE EXTERNA</div><h1>Dashboard <span class="heading-period">/ Overview</span></h1><p>Panorama de activos y exposición de seguridad en tiempo real.</p></div><div class="heading-actions"><button class="btn-secondary" id="refresh">↻ <span>Actualizar</span></button><button class="btn-primary" id="scan" ${d.scanner_enabled ? "" : "disabled"}>＋ Nuevo escaneo</button></div></div><div class="notice"><span class="notice-icon">!</span><div><b>Escaneo en modo seguro</b><span>Antes de habilitar el scanner, coordine ventana e IP de origen con el equipo IDS y registre la autorización del alcance.</span></div><button class="notice-link" data-page="Configuración">Revisar requisitos <span>↗</span></button></div><section class="metrics"><article class="metric"><div class="metric-top"><span>DOMINIOS AUTORIZADOS</span><span class="metric-icon blue">${icons.globe}</span></div><strong>${d.authorized_domains || 0}<small>dominios</small></strong><div class="metric-foot"><span class="muted">Alcance validado</span><span class="metric-arrow">↗</span></div></article><article class="metric"><div class="metric-top"><span>ACTIVOS EXTERNOS</span><span class="metric-icon teal">◉</span></div><strong>${d.assets_total || 0}<small>activos</small></strong><div class="metric-foot"><span class="positive">${d.assets_new || 0} nuevos</span><span class="muted">esta semana</span></div></article><article class="metric"><div class="metric-top"><span>HALLAZGOS ABIERTOS</span><span class="metric-icon orange">${icons.bug}</span></div><strong>${d.findings_open || 0}<small>pendientes</small></strong><div class="metric-foot"><span class="critical">${(sev["Crítica"] || 0) + (sev["Alta"] || 0)} alta prioridad</span><span class="muted">requieren atención</span></div></article><article class="metric"><div class="metric-top"><span>ÚLTIMO ESCANEO</span><span class="metric-icon purple">${icons.clock}</span></div><strong class="date-value">${d.last_scan ? new Date(d.last_scan).toLocaleDateString("es-PE", { day: "2-digit", month: "short" }) : "—"}<small>${d.last_scan ? new Date(d.last_scan).toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" }) : "sin ejecuciones"}</small></strong><div class="metric-foot"><span class="muted">Ventana semanal</span><span class="metric-arrow">◷</span></div></article></section><section class="grid-main"><article class="panel trend-panel"><div class="panel-head"><div><h2>Evolución de superficie</h2><p>Activos identificados y hallazgos · últimas ejecuciones</p></div><select id="trend-period"><option>Últimas 12 semanas</option><option>Últimas 4 semanas</option></select></div><div class="chart-legend"><span><i class="legend-line teal-line"></i>Hallazgos</span><span><i class="legend-line blue-line"></i>Activos</span></div><div class="chart-wrap">${trend.length ? chartLine(trend) : '<div class="empty-chart"><span>⌁</span><b>Sin historial todavía</b><small>El gráfico aparecerá luego de las ejecuciones autorizadas.</small></div>'}<div class="chart-labels">${trend.map((x) => `<span>${esc(x.week)}</span>`).join("")}</div></div></article><article class="panel severity-panel"><div class="panel-head"><div><h2>Severidad activa</h2><p>Distribución de hallazgos</p></div><button class="dots">···</button></div><div class="severity-total"><b>${Object.values(sev).reduce((a, b) => a + b, 0)}</b><span>hallazgos</span></div><div class="severity-bars">${[
    ["Crítica", sev["Crítica"] || 0, "#f1666c"],
    ["Alta", sev["Alta"] || 0, "#ff9b59"],
    ["Media", sev["Media"] || 0, "#e8c66a"],
    ["Baja", sev["Baja"] || 0, "#49cdb7"],
  ]
    .map(
      ([s, n, c]) =>
        `<div><div><span>${s}</span><b>${n}</b></div><i><em style="width:${Math.min(100, n ? Math.max(8, n * 14) : 0)}%;background:${c}"></em></i></div>`,
    )
    .join(
      "",
    )}</div></article></section><section class="grid-bottom"><article class="panel"><div class="panel-head"><div><h2>Superficie por dominio</h2><p>Distribución de activos descubiertos</p></div><button class="text-btn" data-page="Superficie">Ver inventario <span>→</span></button></div><div class="domain-surface">${
    assetRows.length
      ? assetRows
          .slice(0, 4)
          .map(
            (a, i) =>
              `<div class="domain-row"><span class="domain-icon">${["◉", "◈", "◎", "◇"][i]}</span><span class="domain-name"><b>${esc(a.root_domain)}</b><small>${esc(a.fqdn)}</small></span>${changeTag(a.diff_state || "persistent")}<span class="domain-count">:${a.port}</span></div>`,
          )
          .join("")
      : '<div class="empty-state">Aún no hay activos en el inventario.<br><small>El sistema no carga datos simulados.</small></div>'
  }</div></article><article class="panel category-panel"><div class="panel-head"><div><h2>Exposición detectada</h2><p>Hallazgos por categoría</p></div><button class="text-btn" data-page="Hallazgos">Ver todos <span>→</span></button></div><div class="category-list">${
    Object.entries(d.categories || {})
      .map(
        ([c, n]) =>
          `<div class="category-row"><span class="cat-dot"></span><span>${esc(c)}</span><b>${n}</b></div>`,
      )
      .join("") || '<div class="empty-state">Sin hallazgos registrados.</div>'
  }</div></article></section><section class="panel asset-panel"><div class="panel-head"><div><h2>Activos recientes</h2><p>Inventario externo · cambios más recientes</p></div><button class="text-btn" data-page="Superficie">Ver activos <span>→</span></button></div>${assetTable(assetRows)}</section>`;
}
function assetTable(rows) {
  return `<div class="table-scroll"><table><thead><tr><th>ACTIVO / FQDN</th><th>DOMINIO RAÍZ</th><th>IP RESUELTA</th><th>PUERTO</th><th>TECNOLOGÍAS</th><th>ESTADO</th><th>DIFF</th></tr></thead><tbody>${rows.length ? rows.map((a) => `<tr><td><span class="asset-name">${esc(a.fqdn)}</span></td><td>${esc(a.root_domain)}</td><td class="mono">${esc(a.ip_address || "—")}</td><td>${a.port}</td><td>${(a.technologies || []).map((t) => `<span class="tech-tag">${esc(t.name || t)}</span>`).join(" ") || "—"}</td><td><span class="state-dot active"></span>Activo</td><td>${changeTag(a.diff_state || "persistent")}</td></tr>`).join("") : `<tr><td colspan="7"><div class="table-empty"><span>◎</span><b>Inventario vacío</b><small>No se han registrado activos. Añade un dominio autorizado y ejecuta el proceso cuando se haya coordinado la ventana IDS.</small></div></td></tr>`}</tbody></table></div>`;
}
function surface() {
  const domains = ["Todos", ...new Set(state.assets.map((a) => a.root_domain))];
  let rows = state.assets.filter(
    (a) =>
      (state.domain === "Todos" || a.root_domain === state.domain) &&
      (state.filter === "Todos" || a.diff_state === state.filter.toLowerCase()),
  );
  return `<div class="page-heading"><div><div class="eyebrow">INVENTARIO EXTERNO</div><h1>Superficie <span class="heading-period">/ Activos</span></h1><p>Activos descubiertos y cambios frente al último ciclo.</p></div><div class="heading-actions"><button class="btn-secondary" id="refresh">↻ Actualizar</button><button class="btn-primary" id="scan" disabled>＋ Nuevo escaneo</button></div></div><div class="filterbar"><label class="searchbox">⌕ <input id="asset-search" placeholder="Buscar FQDN, IP o tecnología…"></label><select id="domain-filter">${domains.map((d) => `<option>${esc(d)}</option>`).join("")}</select><select id="diff-filter">${["Todos", "Nuevo", "Cambiado", "Removido"].map((d) => `<option>${d}</option>`).join("")}</select><button class="btn-secondary" id="export-assets">↓ Exportar</button></div><div class="panel asset-panel">${assetTable(rows)}</div><div class="scope-strip"><span class="scope-shield">⬡</span><div><b>La seguridad de alcance es prioritaria</b><small>La validación se aplica en la API. Los activos fuera del dominio autorizado nunca se consultan.</small></div><button class="text-btn" data-page="Configuración">Gestionar alcance →</button></div>`;
}
function findingsPageLegacy() {
  let rows = state.findings.filter(
    (f) => state.filter === "Todos" || f.severity === state.filter,
  );
  return `<div class="page-heading"><div><div class="eyebrow">PRIORIZACIÓN DE RIESGO</div><h1>Hallazgos <span class="heading-period">/ Registro</span></h1><p>Evidencia técnica, explicación y acciones recomendadas.</p></div><button class="btn-secondary" id="refresh">↻ Actualizar</button></div><div class="filterbar"><label class="searchbox">⌕ <input id="finding-search" placeholder="Buscar categoría o activo…"></label><select id="severity-filter"><option>Todos</option>${["Crítica", "Alta", "Media", "Baja"].map((x) => `<option>${x}</option>`)}</select><select id="status-filter"><option value="">Todos los estados</option>${["nuevo", "abierto", "en_remediacion", "resuelto", "falso_positivo", "aceptado"].map((x) => `<option value="${x}">${x.replace("_", " ")}</option>`)}</select><span class="review-chip">◉ Revisión humana <b>${state.findings.filter((f) => f.confidence < 0.85).length}</b></span></div><div class="finding-list">${
    rows.length
      ? rows
          .map(
            (f) =>
              `<article class="finding-card"><div class="finding-color ${f.severity.toLowerCase()}"></div><div class="finding-main"><div class="finding-top">${sever(f.severity)} <span class="finding-category">${esc(f.category)}</span><span class="finding-diff">${esc(f.diff_state)}</span></div><h3>${esc((state.assets.find((a) => a.id === f.asset_id) || {}).fqdn || `Activo #${f.asset_id}`)}</h3><p>${esc(f.explanation)}</p><div class="evidence">EVIDENCIA ${Object.entries(
                f.evidence || {},
              )
                .map(
                  ([k, v]) =>
                    `<code>${esc(k)}: ${esc(typeof v === "object" ? JSON.stringify(v) : v)}</code>`,
                )
                .join(
                  " ",
                )}</div><div class="recommendation"><b>Recomendación</b><span>${esc(f.recommendation)}</span></div><div class="finding-meta"><span>Confianza IA <b>${Math.round(f.confidence * 100)}%</b></span><span>Estado: <b>${esc(f.status)}</b></span><span>Actualizado ${new Date(f.created_at).toLocaleDateString("es-PE")}</span></div></div><div class="finding-actions">${can("Hallazgos") && roleName() !== "Gestor" ? `<select data-finding="${f.id}" class="status-select">${["nuevo", "abierto", "en_remediacion", "resuelto", "falso_positivo", "aceptado"].map((x) => `<option ${x === f.status ? "selected" : ""}>${x}</option>`).join("")}</select>` : ""}</div></article>`,
          )
          .join("")
      : '<div class="panel table-empty"><span>◈</span><b>Sin hallazgos</b><small>La evaluación se ejecuta solo sobre evidencia de activos autorizados. No se inventan resultados.</small></div>'
  }</div>`;
}
function scansPage() {
  return `<div class="page-heading"><div><div class="eyebrow">AUTOMATIZACIÓN CONTROLADA</div><h1>Escaneos <span class="heading-period">/ Historial</span></h1><p>Ejecuciones semanales y cambios históricos.</p></div><button class="btn-primary" disabled title="Coordinación IDS y motor de escaneo requerido">＋ Escaneo manual</button></div><div class="scan-warning"><span>!</span><div><b>Las ejecuciones remotas están deshabilitadas</b><small>Antes de activar n8n: confirmar autorización, ventana horaria con IDS, origen fijo, rate limit y prueba de laboratorio.</small></div></div><div class="panel asset-panel"><div class="panel-head"><div><h2>Historial de ejecuciones</h2><p>Rastro operativo y resumen del diff.</p></div></div><div class="table-scroll"><table><thead><tr><th>ID</th><th>INICIO</th><th>TIPO</th><th>DOMINIOS</th><th>ACTIVOS</th><th>DIFF NUEVOS / REMOVIDOS</th><th>ESTADO</th></tr></thead><tbody>${state.scans.length ? state.scans.map((s) => `<tr><td>#${s.id}</td><td>${new Date(s.started_at).toLocaleString("es-PE")}</td><td>${esc(s.trigger)}</td><td>${(s.domains || []).join(", ") || "—"}</td><td>${s.assets_found}</td><td>${s.assets_new} / ${s.assets_removed}</td><td><span class="change ${s.status === "completed" ? "new" : "removed"}">${esc(s.status)}</span></td></tr>`).join("") : `<tr><td colspan="7"><div class="table-empty"><span>◷</span><b>Sin ejecuciones registradas</b><small>El horario semanal sugerido es domingo 02:00, sujeto a la ventana acordada con IDS.</small></div></td></tr>`}</tbody></table></div></div><div class="workflow-card"><div class="workflow-head"><span class="workflow-icon">⌁</span><div><b>Workflow ASM semanal · n8n</b><small>11 nodos · Enumeración → evaluación → persistencia → reportes → auditoría</small></div><span class="workflow-state">PAUSADO</span></div><div class="workflow-steps">${["Schedule", "Alcance", "crt.sh + DNS", "httpx/TLS", "Reglas", "LangChain", "Diff DB", "Severidad", "Alertas", "Reportes", "Audit log"].map((x, i) => `<span><i>${i + 1}</i>${x}</span>`).join("")}</div></div>`;
}
function reportsPage() {
  return `<div class="page-heading"><div><div class="eyebrow">INTELIGENCIA OPERACIONAL</div><h1>Reportes <span class="heading-period">/ Exportación</span></h1><p>Documentación operacional y ejecutiva con trazabilidad por consulta.</p></div><button class="btn-secondary" id="refresh">↻ Actualizar</button></div><div class="report-grid">${[
    [
      "xlsx",
      "Excel",
      "Operacional · Analistas",
      "Inventario, evidencias, severidad, estado y comparación histórica.",
      "#37c9a9",
      "▦",
    ],
    [
      "pdf",
      "PDF",
      "Ejecutivo · Dirección",
      "Resumen de situación, indicadores y recomendaciones.",
      "#5b9fff",
      "▤",
    ],
    [
      "docx",
      "Word",
      "Técnico · Editable",
      "Alcance, metodología, evidencia, análisis y conclusiones.",
      "#ac8fff",
      "▧",
    ],
  ]
    .map(
      ([ext, title, sub, desc, c, ic]) =>
        `<article class="report-card"><div class="report-icon" style="--c:${c}">${ic}</div><div class="eyebrow">${sub}</div><h2>${title}</h2><p>${desc}</p><button class="btn-secondary download" data-kind="${ext}">↓ Descargar ${ext.toUpperCase()}</button></article>`,
    )
    .join(
      "",
    )}</div><div class="notice report-note"><span class="notice-icon">i</span><div><b>Fuentes de datos verificables</b><span>Los reportes reflejan registros existentes. En inventario vacío, no se agregan activos o hallazgos de demostración.</span></div></div>`;
}
function auditPage() {
  return `<div class="page-heading"><div><div class="eyebrow">TRAZABILIDAD E INMUTABILIDAD</div><h1>Bitácora <span class="heading-period">/ Auditoría</span></h1><p>Registro de acceso y actividad del sistema · Solo lectura.</p></div><button class="btn-secondary" id="refresh">↻ Actualizar</button></div><div class="notice audit-notice"><span class="notice-icon">⬡</span><div><b>Registro append-only</b><span>Los eventos solo admiten inserción. PostgreSQL aplica privilegios y trigger de protección en el despliegue.</span></div></div><div class="panel asset-panel"><div class="panel-head"><div><h2>Eventos recientes</h2><p>Entradas y salidas de módulos y cambios críticos.</p></div><input id="audit-search" class="small-search" placeholder="Filtrar acción…"></div><div class="table-scroll"><table><thead><tr><th>FECHA / HORA</th><th>USUARIO</th><th>ROL</th><th>ACCIÓN</th><th>MÓDULO</th><th>IP</th><th>DETALLES</th></tr></thead><tbody id="audit-rows"><tr><td colspan="7"><div class="table-empty">Cargando eventos de auditoría…</div></td></tr></tbody></table></div></div>`;
}
function settingsPage() {
  return `<div class="page-heading"><div><div class="eyebrow">CONFIGURACIÓN DEL SISTEMA</div><h1>Configuración <span class="heading-period">/ Alcance y seguridad</span></h1><p>Administración de dominios autorizados y controles de operación.</p></div></div><section class="settings-grid"><article class="panel settings-card"><div class="panel-head"><div><h2>Dominios autorizados</h2><p>Alcance aprobado para monitoreo · requiere referencia.</p></div><span class="metric-icon blue">◎</span></div><div id="domains-list" class="domain-config-list">Cargando alcance…</div>${roleName() === "Administrador" ? `<form id="add-domain" class="domain-form"><input name="domain" placeholder="empresa.example" required><input name="owner" placeholder="Responsable" required><input name="authorization_ref" placeholder="Referencia de autorización" required><label><input name="enabled" type="checkbox"> Habilitar en alcance</label><button class="btn-primary">＋ Añadir dominio</button></form>` : ""}</article><article class="panel settings-card"><div class="panel-head"><div><h2>Guardrails de escaneo</h2><p>Puertas obligatorias antes de cualquier ejecución real.</p></div><span class="metric-icon orange">${icons.lock}</span></div><div class="guard-list">${[
    ["Autorización escrita del dominio", "Requerida"],
    ["Ventana horaria acordada con IDS", "Pendiente"],
    ["IP de origen fija", "Pendiente"],
    ["Rate limit bajo / sin intrusión", "Obligatorio"],
    ["Scanner habilitado en este build", "No"],
  ]
    .map(
      ([a, b]) =>
        `<div><span class="guard-check">${b === "Obligatorio" ? "✓" : "○"}</span><span>${a}</span><b>${b}</b></div>`,
    )
    .join(
      "",
    )}</div></article><article class="panel settings-card role-card"><div class="panel-head"><div><h2>Control de acceso RBAC</h2><p>Permisos evaluados en el servidor en cada endpoint.</p></div></div><div class="role-list">${[
    ["Administrador", "Control completo, alcance, usuarios, bitácora"],
    ["Analista", "Dashboard, hallazgos, escaneo manual justificado, reportes"],
    ["Gestor", "Dashboard e informes"],
    ["Auditor", "Bitácora de solo lectura"],
  ]
    .map(
      ([a, b]) =>
        `<div><span class="role-avatar">${a[0]}</span><span><b>${a}</b><small>${b}</small></span></div>`,
    )
    .join(
      "",
    )}</div></article><article class="panel settings-card"><div class="panel-head"><div><h2>Servicios e integraciones</h2><p>Configuración externa mediante variables de entorno.</p></div></div><div class="integration-list">${[
    ["API FastAPI", "Conectada", true],
    ["PostgreSQL", "Estado del backend", true],
    ["Redis", "Bloqueos y límites", false],
    ["LangChain / Ollama", "Local · opcional", false],
    ["n8n", "Workflow exportable · pausado", false],
    ["Slack / Telegram", "Credenciales requeridas", false],
  ]
    .map(
      ([a, b, ok]) =>
        `<div><span class="integration-dot ${ok ? "ok" : ""}"></span><b>${a}</b><small>${b}</small><span class="integration-status">${ok ? "LOCAL" : "NO CONFIG."}</span></div>`,
    )
    .join("")}</div></article></section>`;
}
function usersPage() {
  return `<div class="page-heading"><div><div class="eyebrow">IDENTIDAD Y PERMISOS</div><h1>Usuarios <span class="heading-period">/ Administración</span></h1><p>Gestión de acceso mínimo y asignación de rol.</p></div></div><div class="panel asset-panel"><div class="panel-head"><div><h2>Usuarios del sistema</h2><p>Contraseñas con Argon2 y tokens JWT de expiración corta.</p></div></div><div class="table-scroll"><table><thead><tr><th>USUARIO</th><th>NOMBRE</th><th>ROL</th><th>ESTADO</th><th>ÚLTIMO ACCESO</th></tr></thead><tbody>${state.userList?.map((u) => `<tr><td>${esc(u.username)}</td><td>${esc(u.full_name)}</td><td>${esc(u.role)}</td><td>${u.active ? "Activo" : "Desactivado"}</td><td>${u.last_login ? new Date(u.last_login).toLocaleString("es-PE") : "Nunca"}</td></tr>`).join("") || '<tr><td colspan="5">Cargando…</td></tr>'}</tbody></table></div></div>`;
}
function pageContent() {
  let node = $("#page");
  if (!node) return;
  const p = state.page;
  node.innerHTML =
    p === "Acceso"
      ? `<div class="page-heading"><div><div class="eyebrow">AUTENTICACIÓN</div><h1>Iniciar sesión</h1><p>Accede a módulos protegidos con tu perfil.</p></div></div><div class="panel login-inline"><form id="login"><label>Usuario</label><input name="username" value="admin" required><label>Contraseña</label><input name="password" type="password" required><button class="btn-primary">Ingresar →</button><div id="login-error" class="error"></div><small>Cuenta de desarrollo inicial; cambia la contraseña antes de uso real.</small></form></div>`
      : p === "Dashboard"
        ? dashboard()
        : p === "Superficie"
          ? surface()
          : p === "Hallazgos"
            ? findingsPage()
            : p === "Escaneos"
              ? scansPage()
              : p === "Reportes"
                ? reportsPage()
                : p === "Bitácora"
                  ? auditPage()
                  : p === "Configuración"
                    ? settingsPage()
                    : p === "Usuarios"
                      ? usersPage()
                      : dashboard();
  bindPage();
}
async function load() {
  try {
    if (!state.token) {
      state.dashboard = await api("/api/public/dashboard");
      return;
    }
    const [d, a, f, s] = await Promise.all([
      api("/api/asm/dashboard"),
      api("/api/asm/assets"),
      api("/api/asm/findings"),
      api("/api/asm/scans"),
    ]);
    state.dashboard = d;
    state.assets = a;
    state.findings = f;
    state.scans = s;
    state.assignees = ["Administrador", "Analista"].includes(roleName())
      ? await api("/api/users/assignable")
      : [];
  } catch (e) {
    if (state.token) toast(e.message);
  }
}
async function bindPage() {
  if ($("#login"))
    $("#login").onsubmit = async (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.target));
      try {
        const x = await api("/api/auth/login", {
          method: "POST",
          body: JSON.stringify(data),
        });
        state.token = x.access_token;
        state.user = x.user;
        localStorage.setItem("asm_token", state.token);
        localStorage.setItem("asm_user", JSON.stringify(state.user));
        state.page = "Dashboard";
        render();
      } catch (x) {
        $("#login-error").textContent = x.message;
      }
    };
  $$("[data-page]").forEach(
    (b) =>
      (b.onclick = () => {
        state.page = b.dataset.page;
        render();
      }),
  );
  const refresh = $("#refresh");
  if (refresh)
    refresh.onclick = async () => {
      await load();
      pageContent();
      toast("Datos actualizados");
    };
  const scan = $("#scan");
  if (scan)
    scan.onclick = async () => {
      try {
        await api("/api/asm/scans", {
          method: "POST",
          body: JSON.stringify({
            justification:
              prompt("Justificación de escaneo (mín. 12 caracteres)") || "",
            confirmation: "AUTORIZO-SCAN",
          }),
        });
      } catch (e) {
        toast(e.message);
      }
    };
  if ($("#domain-filter")) {
    $("#domain-filter").onchange = (e) => {
      state.domain = e.target.value;
      pageContent();
    };
    $("#diff-filter").onchange = (e) => {
      state.filter = e.target.value;
      pageContent();
    };
    $("#asset-search").oninput = (e) =>
      $$("tbody tr").forEach(
        (r) =>
          (r.hidden = !r.textContent
            .toLowerCase()
            .includes(e.target.value.toLowerCase())),
      );
    $("#export-assets").onclick = () => download("xlsx");
  }
  if ($("#severity-filter")) {
    $("#severity-filter").onchange = (e) => {
      state.filter = e.target.value;
      pageContent();
    };
    $("#finding-search").oninput = (e) =>
      $$(".finding-card").forEach(
        (r) =>
          (r.hidden = !r.textContent
            .toLowerCase()
            .includes(e.target.value.toLowerCase())),
      );
    $("#status-filter").onchange = async (e) => {
      try {
        state.findings = await api(
          "/api/asm/findings?status=" + encodeURIComponent(e.target.value),
        );
        pageContent();
      } catch (x) {
        toast(x.message);
      }
    };
  }
  $$("[data-finding]").forEach(
    (el) =>
      (el.onchange = async () => {
        try {
          await api("/api/asm/findings/" + el.dataset.finding, {
            method: "PATCH",
            body: JSON.stringify({ status: el.value }),
          });
          await load();
          pageContent();
          toast("Estado actualizado y auditado");
        } catch (e) {
          toast(e.message);
        }
      }),
  );
  $$(".download").forEach((b) => (b.onclick = () => download(b.dataset.kind)));
  if ($("#add-domain"))
    $("#add-domain").onsubmit = async (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.target));
      data.enabled = !!e.target.enabled.checked;
      try {
        await api("/api/asm/scope", {
          method: "POST",
          body: JSON.stringify(data),
        });
        await settingsDomains();
        e.target.reset();
        toast("Dominio registrado");
      } catch (x) {
        toast(x.message);
      }
    };
  if ($("#audit-rows")) {
    await loadAudit();
    $("#audit-search").oninput = (e) =>
      $$("#audit-rows tr").forEach(
        (r) =>
          (r.hidden = !r.textContent
            .toLowerCase()
            .includes(e.target.value.toLowerCase())),
      );
  }
  if (state.page === "Usuarios") {
    try {
      state.userList = await api("/api/users");
      pageContent();
    } catch (e) {
      toast(e.message);
    }
  }
  if ($("#domains-list")) settingsDomains();
}
async function settingsDomains() {
  try {
    const list = await api("/api/asm/scope");
    $("#domains-list").innerHTML = list.length
      ? list
          .map(
            (d) =>
              `<div class="domain-config"><span class="domain-icon">◎</span><span><b>${esc(d.domain)}</b><small>${esc(d.owner)} · Ref ${esc(d.authorization_ref)}</small></span><span class="change ${d.enabled ? "new" : "removed"}">${d.enabled ? "HABILITADO" : "INACTIVO"}</span></div>`,
          )
          .join("")
      : '<div class="empty-state">Sin dominios autorizados. El escaneo permanece bloqueado.</div>';
  } catch (e) {
    $("#domains-list").innerHTML =
      `<div class="empty-state">${esc(e.message)}</div>`;
  }
}
async function loadAudit() {
  try {
    const rows = await api("/api/audit?limit=200");
    $("#audit-rows").innerHTML = rows.length
      ? rows
          .map(
            (a) =>
              `<tr><td>${new Date(a.ts).toLocaleString("es-PE")}</td><td>${esc(a.username || "Servicio")}</td><td>${esc(a.role || "—")}</td><td class="audit-action">${esc(a.action)}</td><td>${esc(a.module)}</td><td class="mono">${esc(a.ip || "—")}</td><td>${esc(JSON.stringify(a.details || {}))}</td></tr>`,
          )
          .join("")
      : '<tr><td colspan="7"><div class="table-empty">Sin eventos disponibles</div></td></tr>';
  } catch (e) {
    $("#audit-rows").innerHTML =
      `<tr><td colspan="7">${esc(e.message)}</td></tr>`;
  }
}
async function download(kind) {
  try {
    const r = await api("/api/asm/reports/" + kind);
    const blob = await r.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "asm-reporte." + kind;
    a.click();
    URL.revokeObjectURL(a.href);
    toast("Reporte descargado");
  } catch (e) {
    toast(e.message);
  }
}
async function render() {
  layout();
  document.body.classList.toggle("light", !state.dark);
  pageContent();
  await load();
  layout();
  document.body.classList.toggle("light", !state.dark);
  pageContent();
  if (!state.token) {
    $(".content").classList.add("public-mode");
    $$("[data-page]").forEach(
      (b) =>
        (b.onclick = () => {
          toast("Inicia sesión para consultar los módulos protegidos");
        }),
    );
  }
}
function findingsPage() {
  queueMicrotask(bindFindingControls);
  let rows = state.findings.filter(
    (f) => state.filter === "Todos" || f.severity === state.filter,
  );
  const editable = ["Administrador", "Analista"].includes(roleName());
  return `<div class="page-heading"><div><div class="eyebrow">PRIORIZACIÓN DE RIESGO</div><h1>Hallazgos <span class="heading-period">/ Registro</span></h1><p>Evidencia técnica, revisión humana y responsables.</p></div><button class="btn-secondary" id="refresh">↻ Actualizar</button></div><div class="filterbar"><label class="searchbox">⌕ <input id="finding-search" placeholder="Buscar categoría o activo…"></label><select id="severity-filter"><option>Todos</option>${["Crítica", "Alta", "Media", "Baja"].map((x) => `<option>${x}</option>`)}</select><select id="status-filter"><option value="">Todos los estados</option>${["nuevo", "abierto", "en_remediacion", "resuelto", "falso_positivo", "aceptado"].map((x) => `<option value="${x}">${x.replace("_", " ")}</option>`)}</select>${editable ? '<label class="review-filter"><input id="review-filter" type="checkbox"> Revisión &lt;85%</label>' : ""}<span class="review-chip">◉ Revisión humana <b>${state.findings.filter((f) => f.confidence < 0.85).length}</b></span></div><div class="finding-list">${
    rows.length
      ? rows
          .map(
            (f) =>
              `<article class="finding-card"><div class="finding-color ${f.severity.toLowerCase()}"></div><div class="finding-main"><div class="finding-top">${sever(f.severity)} <span class="finding-category">${esc(f.category)}</span><span class="finding-diff">${esc(f.diff_state)}</span></div><h3>${esc((state.assets.find((a) => a.id === f.asset_id) || {}).fqdn || `Activo #${f.asset_id}`)}</h3><p>${esc(f.explanation)}</p><div class="evidence">EVIDENCIA ${Object.entries(
                f.evidence || {},
              )
                .map(
                  ([k, v]) =>
                    `<code>${esc(k)}: ${esc(typeof v === "object" ? JSON.stringify(v) : v)}</code>`,
                )
                .join(
                  " ",
                )}</div><div class="recommendation"><b>Recomendación</b><span>${esc(f.recommendation)}</span></div><div class="finding-meta"><span>Confianza IA <b>${Math.round(f.confidence * 100)}%</b></span><span>Estado: <b>${esc(f.status)}</b></span><span>Responsable: <b>${esc((state.assignees.find((u) => u.id === f.assignee_id) || {}).name || "Sin asignar")}</b></span><span>Comentarios: <b>${f.comments_count || 0}</b></span></div></div>${editable ? `<div class="finding-actions"><select data-finding="${f.id}" class="status-select">${["nuevo", "abierto", "en_remediacion", "resuelto", "falso_positivo", "aceptado"].map((x) => `<option ${x === f.status ? "selected" : ""}>${x}</option>`).join("")}</select><select data-assignee="${f.id}" class="status-select"><option value="">Sin asignar</option>${state.assignees.map((u) => `<option value="${u.id}" ${u.id === f.assignee_id ? "selected" : ""}>${esc(u.name)}</option>`).join("")}</select><button class="text-btn finding-comment" data-comment="${f.id}">Comentar</button><button class="text-btn finding-comments" data-comments="${f.id}">Ver comentarios</button></div>` : ""}</article>`,
          )
          .join("")
      : '<div class="panel table-empty"><span>◈</span><b>Sin hallazgos</b><small>La evaluación se ejecuta solo sobre evidencia de activos autorizados. No se inventan resultados.</small></div>'
  }</div>`;
}
function bindFindingControls() {
  const review = $("#review-filter");
  if (review)
    review.onchange = async (e) => {
      try {
        state.findings = e.target.checked
          ? await api("/api/asm/review-queue")
          : await api("/api/asm/findings");
        pageContent();
      } catch (err) {
        toast(err.message);
      }
    };
  $$("[data-assignee]").forEach(
    (el) =>
      (el.onchange = async () => {
        if (!el.value)
          return toast(
            "La desasignación se incorporará con el siguiente modelo de responsables",
          );
        try {
          await api("/api/asm/findings/" + el.dataset.assignee, {
            method: "PATCH",
            body: JSON.stringify({ assignee_id: Number(el.value) }),
          });
          await load();
          pageContent();
          toast("Responsable actualizado y auditado");
        } catch (err) {
          toast(err.message);
        }
      }),
  );
  $$("[data-comment]").forEach(
    (el) =>
      (el.onclick = async () => {
        const comment = prompt("Comentario de revisión:");
        if (!comment?.trim()) return;
        try {
          await api("/api/asm/findings/" + el.dataset.comment + "/comments", {
            method: "POST",
            body: JSON.stringify({ comment }),
          });
          await load();
          pageContent();
          toast("Comentario registrado");
        } catch (err) {
          toast(err.message);
        }
      }),
  );
  $$("[data-comments]").forEach(
    (el) =>
      (el.onclick = async () => {
        try {
          const comments = await api(
            "/api/asm/findings/" + el.dataset.comments + "/comments",
          );
          alert(
            comments.length
              ? comments.map((c) => `${c.username}: ${c.comment}`).join("\n\n")
              : "Sin comentarios registrados",
          );
        } catch (err) {
          toast(err.message);
        }
      }),
  );
}
render();
