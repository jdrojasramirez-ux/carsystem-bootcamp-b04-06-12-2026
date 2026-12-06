"use strict";

const sb = supabase.createClient(CONFIG.SUPABASE_URL, CONFIG.SUPABASE_KEY);
const $ = (id) => document.getElementById(id);
const ESTADOS = ["pendiente", "contactado", "confirmada", "cancelada"];
const money = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });

let cotizaciones = [];
let repuestos = [];

/* ---------- utilidades ---------- */
function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleString("es-CO", { dateStyle: "short", timeStyle: "short" }) : "";
}
function phoneOf(t) {
  return String(t ?? "").replace(/@.*$/, "");
}
let toastTimer;
function toast(msg, isError = false) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.toggle("err", isError);
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3500);
}
function toNum(v) {
  return v === "" || v === null || v === undefined ? null : Number(v);
}
function setTable(table, headHtml, rowsHtml, cols) {
  table.innerHTML = `<thead><tr>${headHtml}</tr></thead><tbody>${rowsHtml || `<tr><td class="empty" colspan="${cols}">Sin registros</td></tr>`}</tbody>`;
}

/* ---------- autenticación ---------- */
$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  const { error } = await sb.auth.signInWithPassword({
    email: $("login-email").value.trim(),
    password: $("login-pass").value,
  });
  if (error) $("login-error").textContent = "No se pudo iniciar sesión: " + error.message;
});

$("logout").addEventListener("click", () => sb.auth.signOut());

sb.auth.onAuthStateChange((_event, session) => showApp(session));
sb.auth.getSession().then(({ data }) => showApp(data.session));

let appLoaded = false;
function showApp(session) {
  const logged = !!session;
  $("login-view").classList.toggle("hidden", logged);
  $("app-view").classList.toggle("hidden", !logged);
  if (logged) {
    $("user-email").textContent = session.user.email;
    if (!appLoaded) {
      appLoaded = true;
      initAgentLinks();
      refreshAll();
    }
  } else {
    appLoaded = false;
  }
}

/* ---------- navegación ---------- */
document.querySelectorAll(".sidebar nav button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".sidebar nav button").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("hidden", t.id !== "tab-" + btn.dataset.tab));
  });
});

async function refreshAll() {
  await Promise.all([loadCotizaciones(), loadRepuestos()]);
  renderResumen();
}

/* ---------- cotizaciones ---------- */
async function loadCotizaciones() {
  const { data, error } = await sb.from("cotizaciones").select("*").order("created_at", { ascending: false }).limit(500);
  if (error) return toast("Error cargando cotizaciones: " + error.message, true);
  cotizaciones = data;
  renderCotizaciones();
}

function totalOf(c) {
  return Number(c.precio_unitario || 0) * Number(c.cantidad || 0);
}

function renderCotizaciones() {
  const q = $("q-search").value.trim().toLowerCase();
  const estado = $("q-estado").value;
  const rows = cotizaciones.filter((c) => {
    if (estado && c.estado !== estado) return false;
    if (!q) return true;
    return [c.nombre, c.telefono, c.repuesto, c.marca, c.modelo].some((v) => String(v ?? "").toLowerCase().includes(q));
  });
  const head = "<th>Fecha</th><th>Cliente</th><th>Teléfono</th><th>Tipo</th><th>Repuesto</th><th>Vehículo</th><th class='num'>Cant.</th><th class='num'>Total</th><th>Estado</th>";
  const body = rows.map((c) => `
    <tr>
      <td>${esc(fmtDate(c.created_at))}</td>
      <td>${esc(c.nombre)}</td>
      <td>${esc(phoneOf(c.telefono))}</td>
      <td>${esc(c.tipo_cliente)}</td>
      <td>${esc(c.repuesto)}</td>
      <td>${esc([c.marca, c.modelo, c.anio].filter(Boolean).join(" "))}</td>
      <td class="num">${esc(c.cantidad)}</td>
      <td class="num">${c.precio_unitario != null ? esc(money.format(totalOf(c))) : ""}</td>
      <td><select data-id="${esc(c.id)}" class="estado-sel">
        ${ESTADOS.map((s) => `<option${s === c.estado ? " selected" : ""}>${s}</option>`).join("")}
      </select></td>
    </tr>`).join("");
  setTable($("q-table"), head, body, 9);
}

$("q-table").addEventListener("change", async (e) => {
  if (!e.target.classList.contains("estado-sel")) return;
  const id = e.target.dataset.id;
  const estado = e.target.value;
  const { error } = await sb.from("cotizaciones").update({ estado }).eq("id", id);
  if (error) return toast("No se pudo actualizar: " + error.message, true);
  const c = cotizaciones.find((x) => x.id === id);
  if (c) c.estado = estado;
  renderResumen();
  toast("Estado actualizado");
});
$("q-search").addEventListener("input", renderCotizaciones);
$("q-estado").addEventListener("change", renderCotizaciones);
$("q-refresh").addEventListener("click", async () => { await loadCotizaciones(); renderResumen(); });

/* ---------- resumen ---------- */
function renderResumen() {
  const total = cotizaciones.length;
  const por = (s) => cotizaciones.filter((c) => c.estado === s).length;
  const confirmadas = por("confirmada");
  const conversion = total ? Math.round((confirmadas / total) * 100) + "%" : "—";
  const valorConf = cotizaciones.filter((c) => c.estado === "confirmada").reduce((a, c) => a + totalOf(c), 0);
  const sinStock = repuestos.filter((r) => Number(r.stock) <= 0).length;
  const kpis = [
    ["Cotizaciones", total],
    ["Pendientes", por("pendiente")],
    ["Confirmadas", confirmadas],
    ["Conversión", conversion],
    ["Valor confirmado", money.format(valorConf)],
    ["Repuestos en catálogo", repuestos.length],
    ["Repuestos sin stock", sinStock],
  ];
  $("kpis").innerHTML = kpis.map(([l, v]) => `<div class="kpi"><div class="v">${esc(v)}</div><div class="l">${esc(l)}</div></div>`).join("");

  const head = "<th>Fecha</th><th>Cliente</th><th>Repuesto</th><th class='num'>Cant.</th><th>Estado</th>";
  const body = cotizaciones.slice(0, 5).map((c) => `
    <tr>
      <td>${esc(fmtDate(c.created_at))}</td><td>${esc(c.nombre)}</td><td>${esc(c.repuesto)}</td>
      <td class="num">${esc(c.cantidad)}</td><td><span class="badge ${esc(c.estado)}">${esc(c.estado)}</span></td>
    </tr>`).join("");
  setTable($("recent-table"), head, body, 5);
}

/* ---------- inventario ---------- */
async function loadRepuestos() {
  const { data, error } = await sb.from("repuestos").select("*").order("nombre", { ascending: true }).limit(2000);
  if (error) return toast("Error cargando inventario: " + error.message, true);
  repuestos = data;
  renderRepuestos();
}

function renderRepuestos() {
  const q = $("i-search").value.trim().toLowerCase();
  const rows = repuestos.filter((r) => !q || [r.nombre, r.referencia, r.marca_vehiculo, r.modelo_vehiculo].some((v) => String(v ?? "").toLowerCase().includes(q)));
  const head = "<th>Referencia</th><th>Nombre</th><th>Vehículo</th><th>Años</th><th class='num'>Stock</th><th class='num'>P. particular</th><th class='num'>P. taller</th><th></th>";
  const body = rows.map((r) => `
    <tr>
      <td>${esc(r.referencia)}</td>
      <td>${esc(r.nombre)}</td>
      <td>${esc([r.marca_vehiculo, r.modelo_vehiculo].filter(Boolean).join(" "))}</td>
      <td>${esc([r.anio_desde, r.anio_hasta].filter((x) => x != null).join(" - "))}</td>
      <td class="num">${Number(r.stock) <= 0 ? '<span class="badge sinstock">0</span>' : esc(r.stock)}</td>
      <td class="num">${r.precio_particular != null ? esc(money.format(r.precio_particular)) : ""}</td>
      <td class="num">${r.precio_taller != null ? esc(money.format(r.precio_taller)) : ""}</td>
      <td>
        <button class="btn small" data-edit="${esc(r.id)}">Editar</button>
        <button class="btn small danger" data-del="${esc(r.id)}">Borrar</button>
      </td>
    </tr>`).join("");
  setTable($("i-table"), head, body, 8);
}

$("i-search").addEventListener("input", renderRepuestos);
$("i-refresh").addEventListener("click", async () => { await loadRepuestos(); renderResumen(); });

const dlg = $("part-dialog");
function openPart(r) {
  $("part-title").textContent = r ? "Editar repuesto" : "Nuevo repuesto";
  $("p-id").value = r?.id ?? "";
  $("p-referencia").value = r?.referencia ?? "";
  $("p-nombre").value = r?.nombre ?? "";
  $("p-marca").value = r?.marca_vehiculo ?? "";
  $("p-modelo").value = r?.modelo_vehiculo ?? "";
  $("p-desde").value = r?.anio_desde ?? "";
  $("p-hasta").value = r?.anio_hasta ?? "";
  $("p-stock").value = r?.stock ?? 0;
  $("p-pp").value = r?.precio_particular ?? "";
  $("p-pt").value = r?.precio_taller ?? "";
  dlg.showModal();
}
$("i-new").addEventListener("click", () => openPart(null));
$("part-cancel").addEventListener("click", () => dlg.close());

$("i-table").addEventListener("click", async (e) => {
  const edit = e.target.dataset.edit;
  const del = e.target.dataset.del;
  if (edit) return openPart(repuestos.find((r) => r.id === edit));
  if (del) {
    const r = repuestos.find((x) => x.id === del);
    if (!confirm(`¿Borrar "${r?.nombre}"?`)) return;
    const { error } = await sb.from("repuestos").delete().eq("id", del);
    if (error) return toast("No se pudo borrar: " + error.message, true);
    toast("Repuesto borrado");
    await loadRepuestos();
    renderResumen();
  }
});

$("part-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = $("p-id").value;
  const row = {
    referencia: $("p-referencia").value.trim() || null,
    nombre: $("p-nombre").value.trim(),
    marca_vehiculo: $("p-marca").value.trim() || null,
    modelo_vehiculo: $("p-modelo").value.trim() || null,
    anio_desde: toNum($("p-desde").value),
    anio_hasta: toNum($("p-hasta").value),
    stock: toNum($("p-stock").value) ?? 0,
    precio_particular: toNum($("p-pp").value),
    precio_taller: toNum($("p-pt").value),
    updated_at: new Date().toISOString(),
  };
  const { error } = id ? await sb.from("repuestos").update(row).eq("id", id) : await sb.from("repuestos").insert(row);
  if (error) return toast("No se pudo guardar: " + error.message, true);
  dlg.close();
  toast("Repuesto guardado");
  await loadRepuestos();
  renderResumen();
});

/* ---------- importar CSV ---------- */
function parseCsv(text) {
  const rows = [];
  let row = [], field = "", inQ = false;
  const t = text.replace(/^﻿/, "");
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (inQ) {
      if (c === '"' && t[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') inQ = false;
      else field += c;
    } else if (c === '"') inQ = true;
    else if (c === "," || c === ";") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && t[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.some((x) => x.trim() !== "")) rows.push(row);
      row = [];
    } else field += c;
  }
  row.push(field);
  if (row.some((x) => x.trim() !== "")) rows.push(row);
  return rows;
}

$("i-csv").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const rows = parseCsv(await file.text());
  if (rows.length < 2) return toast("El CSV está vacío", true);
  const head = rows[0].map((h) => h.trim().toLowerCase());
  const idx = (n) => head.indexOf(n);
  if (idx("nombre") < 0) return toast("Falta la columna 'nombre'", true);
  const get = (r, n) => (idx(n) >= 0 ? (r[idx(n)] ?? "").trim() : "");
  const items = rows.slice(1).map((r) => ({
    referencia: get(r, "referencia") || null,
    nombre: get(r, "nombre"),
    marca_vehiculo: get(r, "marca_vehiculo") || null,
    modelo_vehiculo: get(r, "modelo_vehiculo") || null,
    anio_desde: toNum(get(r, "anio_desde")),
    anio_hasta: toNum(get(r, "anio_hasta")),
    stock: toNum(get(r, "stock")) ?? 0,
    precio_particular: toNum(get(r, "precio_particular")),
    precio_taller: toNum(get(r, "precio_taller")),
  })).filter((r) => r.nombre);
  if (!items.length) return toast("No hay filas válidas", true);
  if (items.some((r) => [r.stock, r.precio_particular, r.precio_taller, r.anio_desde, r.anio_hasta].some((n) => Number.isNaN(n)))) {
    return toast("Hay valores numéricos inválidos en el CSV", true);
  }
  // Con referencia: actualiza si ya existe. Sin referencia: inserta.
  const withRef = items.filter((r) => r.referencia);
  const noRef = items.filter((r) => !r.referencia);
  let err = null;
  if (withRef.length) ({ error: err } = await sb.from("repuestos").upsert(withRef, { onConflict: "referencia" }));
  if (!err && noRef.length) ({ error: err } = await sb.from("repuestos").insert(noRef));
  if (err) return toast("Error importando: " + err.message, true);
  toast(`Importados ${items.length} repuestos`);
  await loadRepuestos();
  renderResumen();
});

/* ---------- agente ---------- */
function initAgentLinks() {
  const items = [
    ["Workflow en n8n", CONFIG.N8N_WORKFLOW_URL],
    ["Webhook que recibe los mensajes de wapi2", CONFIG.WEBHOOK_URL],
  ];
  $("agent-links").innerHTML = items
    .filter(([, url]) => url)
    .map(([label, url]) => `<li>${esc(label)}: <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(url)}</a></li>`)
    .join("");
}
