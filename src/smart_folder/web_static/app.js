const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const state = { taskId: null, timer: null, lastEventCount: 0, folderPath: null, folderParent: null, folderHome: null, selectedSources: new Set(), planOperations: [], activeStep: null };
const api = async (path, options = {}) => { const response = await fetch(`/api${path}`, { headers: { "content-type": "application/json" }, ...options }); const data = await response.json(); if (!response.ok) throw Object.assign(new Error(data.error || "Erro inesperado"), { recovery: data.recovery }); return data; };
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[char]));
const time = (value) => new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date(value));
const label = { queued: "Na fila", running: "Analisando", review: "Aguardando revisão", executing: "Organizando", completed: "Concluída", completed_with_errors: "Concluída com alertas", error: "Erro", cancelled: "Cancelada" };
const stateLabel = { READY: "Pronto", NEEDS_REVIEW: "Revisar", CONFLICT: "Conflito", INVALID: "Inválido" };
const icon = (id) => `<svg aria-hidden="true"><use href="#i-${id}"/></svg>`;
const scrollBehavior = () => (matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth");

/* ---------- Categorias visuais por extensão ---------- */
const CATEGORIES = {
  doc: ["pdf", "doc", "docx", "odt", "rtf", "txt", "md", "pages", "ppt", "pptx", "key", "odp", "epub"],
  img: ["jpg", "jpeg", "png", "gif", "webp", "svg", "heic", "bmp", "tif", "tiff", "raw", "psd", "ai", "fig"],
  sheet: ["xls", "xlsx", "csv", "ods", "numbers", "tsv"],
  archive: ["zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "iso", "dmg"],
  code: ["js", "ts", "py", "json", "yaml", "yml", "html", "css", "sh", "go", "rs", "java", "c", "cpp", "rb", "php", "sql", "xml", "toml", "tf"],
  media: ["mp3", "wav", "flac", "aac", "ogg", "m4a", "mp4", "mov", "mkv", "avi", "webm"],
};
const categoryOf = (ext) => Object.keys(CATEGORIES).find((key) => CATEGORIES[key].includes(ext)) || "other";
function splitPath(path) {
  const parts = String(path ?? "").split(/[\\/]/);
  const name = parts.pop() || "";
  const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
  return { name, dir: parts.join("/"), ext };
}
function fileCell(path) {
  const { name, dir, ext } = splitPath(path);
  return `<div class="file"><span class="ftype ${categoryOf(ext)}">${escapeHtml(ext.slice(0, 4) || "—")}</span><span class="file-text"><b title="${escapeHtml(path)}">${escapeHtml(name)}</b>${dir ? `<small>${escapeHtml(dir)}/</small>` : ""}</span></div>`;
}

/* ---------- Pipeline: reflete apenas o estado e os eventos reais da tarefa ---------- */
const STEPS = ["scan", "propose", "validate", "approve", "organize"];
const stepText = { idle: "Aguardando", active: "Em andamento", done: "Concluído", error: "Falhou" };
function renderPipeline(task) {
  const status = task?.status || "idle";
  const scanned = (task?.events || []).some((item) => item.source === "Scanner");
  let done = 0;
  let active = null;
  let failed = null;
  if (status === "queued" || status === "running") { done = scanned ? 1 : 0; active = STEPS[done]; }
  else if (status === "review") { done = 3; active = "approve"; }
  else if (status === "executing") { done = 4; active = "organize"; }
  else if (status === "completed" || status === "completed_with_errors") { done = 5; }
  else if (status === "error") { failed = state.activeStep || "scan"; done = STEPS.indexOf(failed); }
  else if (status === "cancelled") { done = Math.max(0, STEPS.indexOf(state.activeStep || "scan")); }
  if (active) state.activeStep = active;
  $$("#pipeline li").forEach((item, index) => {
    const step = item.dataset.step;
    const kind = step === failed ? "error" : step === active ? "active" : index < done ? "done" : "idle";
    item.classList.toggle("is-done", kind === "done");
    item.classList.toggle("is-active", kind === "active");
    item.classList.toggle("is-error", kind === "error");
    item.querySelector(".step-state").textContent = stepText[kind];
  });
}
function setPipelineMode(mode) {
  $("#pipeline").dataset.mode = mode;
  $("#pipeline .propose-label").textContent = mode === "smart" ? "Kiro propõe" : "Regras propõem";
  $("#pipeline .propose-copy").textContent = mode === "smart" ? "Sugestões semânticas via ACP" : "Organização local por extensão, sem IA";
}

/* ---------- Tarefa ---------- */
function setStatus(status) { const el = $("#task-status"); el.className = `status ${status}`; el.innerHTML = `<span></span>${label[status] || status}`; }
function showError(error) { $("#error-message").textContent = error.message || "Erro não informado"; $("#error-recovery").textContent = error.recovery || "Revise os eventos acima e tente novamente."; $("#error-panel").classList.remove("hidden"); }
const levelIcon = { info: "dot", success: "check", warning: "alert", error: "x" };
function renderEvents(events) {
  $("#event-count").textContent = `${events.length} evento${events.length === 1 ? "" : "s"}`;
  if (events.length === state.lastEventCount) return;
  state.lastEventCount = events.length;
  const list = $("#events");
  list.innerHTML = events.map((item) => `<li class="${escapeHtml(item.level)}"><span class="ev-icon">${icon(levelIcon[item.level] || "dot")}</span><div><div class="ev-meta"><time>${time(item.timestamp)}</time><span class="event-origin">${escapeHtml(item.source)}</span></div><b>${escapeHtml(item.message)}</b>${item.detail ? `<details><summary>Ver detalhes</summary><pre>${escapeHtml(typeof item.detail === "string" ? item.detail : JSON.stringify(item.detail, null, 2))}</pre></details>` : ""}</div></li>`).join("");
  list.scrollTo({ top: list.scrollHeight, behavior: scrollBehavior() });
}
function renderSummary(task) {
  const files = task.scan?.files?.length ?? "—";
  const operations = task.summary?.operations ?? "—";
  const smart = task.mode === "smart";
  const metric = (name, value, glyph) => `<div class="metric"><dt>${icon(glyph)}${name}</dt><dd>${escapeHtml(value)}</dd></div>`;
  $("#summary").innerHTML = metric("Arquivos", files, "file") + metric("Operações", operations, "layers") + metric("Modo", smart ? "ACP" : "Local", smart ? "sparkle" : "grid");
}

/* ---------- Plano ---------- */
function updateSelectionSummary() { const total = state.planOperations.filter((op) => ["READY", "NEEDS_REVIEW"].includes(op.state)).length; const selected = state.selectedSources.size; $("#selection-summary").innerHTML = `<strong>${selected} de ${total}</strong> arquivo(s) elegível(is) serão movidos.`; $("#execute-button").disabled = !$("#confirm-check").checked || selected === 0; }
function toggleOperation(button) { const source = button.dataset.source; const selected = state.selectedSources.has(source); if (selected) state.selectedSources.delete(source); else state.selectedSources.add(source); const willMove = !selected; button.classList.toggle("will-move", willMove); button.classList.toggle("wont-move", !willMove); button.setAttribute("aria-pressed", String(willMove)); button.textContent = willMove ? "Será movido" : "Não será movido"; updateSelectionSummary(); }
function confidenceCell(value) {
  const pct = Math.max(0, Math.min(100, Math.round((Number(value) || 0) * 100)));
  const level = pct >= 80 ? "high" : pct < 50 ? "low" : "mid";
  return `<div class="conf ${level}" data-conf="${pct}"><span class="conf-bar"><i></i></span><b>${pct}%</b></div>`;
}
function renderDistribution(counts) {
  const groups = [["ready", "Prontas", counts.READY || 0], ["review", "Para revisar", counts.NEEDS_REVIEW || 0], ["blocked", "Bloqueadas", (counts.CONFLICT || 0) + (counts.INVALID || 0)]];
  const total = groups.reduce((sum, [, , count]) => sum + count, 0);
  const box = $("#plan-distribution");
  box.classList.toggle("hidden", total === 0);
  box.innerHTML = `<div class="dist-bar" aria-hidden="true">${groups.map(([key, , count]) => `<span class="${key}" data-count="${count}"></span>`).join("")}</div><ul class="dist-legend">${groups.map(([key, name, count]) => `<li><i class="${key}" aria-hidden="true"></i>${name} <b>${count}</b></li>`).join("")}</ul>`;
  // Larguras definidas após a pintura para animar a barra.
  requestAnimationFrame(() => box.querySelectorAll(".dist-bar span").forEach((seg) => { seg.style.flexGrow = seg.dataset.count; }));
}
function renderPlan(task) {
  const operations = task.plan?.operations || []; state.planOperations = operations; state.selectedSources = new Set(operations.filter((op) => op.state === "READY" && op.approved).map((op) => op.source));
  $("#plan-body").innerHTML = operations.map((op) => {
    const selectable = ["READY", "NEEDS_REVIEW"].includes(op.state); const selected = state.selectedSources.has(op.source);
    const toggle = selectable ? `<button type="button" class="move-toggle ${selected ? "will-move" : "wont-move"}" data-source="${escapeHtml(op.source)}" aria-pressed="${selected}">${selected ? "Será movido" : "Não será movido"}</button>` : `<button type="button" class="move-toggle blocked" disabled>Não será movido</button>`;
    return `<tr><td>${toggle}</td><td><span class="state ${op.state.toLowerCase()}">${escapeHtml(stateLabel[op.state] || op.state)}</span>${op.issue ? `<small class="issue">${escapeHtml(op.issue)}</small>` : ""}</td><td>${fileCell(op.source)}</td><td><div class="dest">${icon("arrow")}<span>${escapeHtml(op.destination)}</span></div></td><td>${confidenceCell(op.confidence)}</td><td class="reason">${escapeHtml(op.reason)}</td></tr>`;
  }).join("") || `<tr><td colspan="6" class="empty-cell">Nenhuma movimentação foi proposta.</td></tr>`;
  $("#plan-body").querySelectorAll(".move-toggle:not(:disabled)").forEach((button) => button.addEventListener("click", () => toggleOperation(button)));
  requestAnimationFrame(() => $("#plan-body").querySelectorAll("[data-conf]").forEach((meter) => { meter.querySelector("i").style.width = `${meter.dataset.conf}%`; }));
  const counts = task.summary?.states || {};
  $("#plan-stats").innerHTML = `<span><b>${task.summary?.operations || 0}</b> operações</span><span><b>${counts.READY || 0}</b> prontas</span><span><b>${(counts.CONFLICT || 0) + (counts.INVALID || 0)}</b> bloqueadas</span>`;
  renderDistribution(counts);
  $("#confirm-check").checked = false; updateSelectionSummary(); $("#plan-section").classList.remove("hidden");
}
function renderResult(task) {
  const result = task.result || {};
  $("#result-copy").textContent = `${result.moved || 0} arquivo(s) movido(s), ${result.skipped || 0} ignorado(s) e ${result.conflicts || 0} conflito(s).`;
  $("#result-metrics").innerHTML = [["ok", result.moved || 0, "Movidos"], ["warn", result.skipped || 0, "Ignorados"], ["bad", result.conflicts || 0, "Conflitos"]].map(([kind, value, name]) => `<div class="result-metric ${kind}"><b>${value}</b><span>${name}</span></div>`).join("");
  $("#result-section").classList.remove("hidden"); loadHistory();
}

/* ---------- Ciclo da tarefa ---------- */
async function poll() { if (!state.taskId) return; try { const task = await api(`/tasks/${state.taskId}`); state.status = task.status; setStatus(task.status); renderPipeline(task); renderEvents(task.events || []); renderSummary(task); $("#task-subtitle").textContent = task.root; $("#cancel-button").classList.toggle("hidden", task.status !== "running"); if (task.status === "review") { clearInterval(state.timer); renderPlan(task); } else if (["completed", "completed_with_errors"].includes(task.status)) { clearInterval(state.timer); renderResult(task); } else if (task.status === "error") { clearInterval(state.timer); showError(task.error || {}); } else if (task.status === "cancelled") clearInterval(state.timer); } catch (error) { clearInterval(state.timer); showError(error); } }
function setButtonLabel(button, text) { const target = button.querySelector(".btn-label") || button; target.textContent = text; }
async function startAnalysis(event) {
  event.preventDefault();
  document.querySelectorAll("#plan-section,#result-section,#error-panel").forEach((el) => el.classList.add("hidden"));
  const button = $("#analyze-button"); button.disabled = true; setButtonLabel(button, "Iniciando…"); state.lastEventCount = 0; state.activeStep = null;
  const mode = new FormData(event.currentTarget).get("mode"); setPipelineMode(mode); renderPipeline({ status: "queued", events: [] });
  try { const task = await api("/analyze", { method: "POST", body: JSON.stringify({ path: $("#path").value, mode }) }); state.taskId = task.id; $("#task-section").classList.remove("hidden"); $("#fluxo").scrollIntoView({ behavior: scrollBehavior() }); state.timer = setInterval(poll, 700); await poll(); }
  catch (error) { renderPipeline({ status: "error", events: [] }); showError(error); }
  finally { button.disabled = false; setButtonLabel(button, "Analisar pasta"); }
}
async function execute() { const button = $("#execute-button"); button.disabled = true; setButtonLabel(button, "Aplicando…"); try { await api(`/tasks/${state.taskId}/execute`, { method: "POST", body: JSON.stringify({ confirmed: true, selectedSources: [...state.selectedSources] }) }); $("#plan-section").classList.add("hidden"); state.timer = setInterval(poll, 600); await poll(); } catch (error) { showError(error); button.disabled = false; } finally { setButtonLabel(button, "Aplicar organização"); } }

/* ---------- Histórico ---------- */
const resultTag = { completed: ["ok", "Concluída"], completed_with_errors: ["warn", "Com alertas"], error: ["bad", "Erro"], cancelled: ["warn", "Cancelada"] };
async function loadHistory() {
  try {
    const items = await api("/history");
    $("#history").innerHTML = items.length ? items.map((item) => {
      const smart = item.mode === "smart";
      const [kind, text] = resultTag[item.result] || ["", item.result];
      const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(new Date(item.timestamp));
      return `<article class="history-card glass-lite"><span class="h-icon ${smart ? "smart" : "simple"}">${icon(smart ? "sparkle" : "grid")}</span><div class="h-body"><b title="${escapeHtml(item.root)}">${escapeHtml(item.root)}</b><time>${when} · ${smart ? "Inteligente via ACP" : "Local por tipo"}</time><div class="h-tags"><span class="chip">${icon("file")}${escapeHtml(item.files ?? "—")} arquivos</span><span class="chip">${icon("layers")}${escapeHtml(item.operations)} alterações</span><span class="chip ${kind}">${escapeHtml(text)}</span></div></div></article>`;
    }).join("") : `<p class="empty">Nenhuma tarefa concluída nesta máquina.</p>`;
  } catch (error) { $("#history").innerHTML = `<p class="empty error-text">Erro ao carregar histórico: ${escapeHtml(error.message)}</p>`; }
}

/* ---------- Seletor de pastas ---------- */
async function loadDirectories(path, fallback = true) {
  const loading = $("#folder-loading"); const errorBox = $("#folder-error"); const list = $("#folder-list");
  loading.classList.remove("hidden"); errorBox.classList.add("hidden"); list.setAttribute("aria-busy", "true");
  try {
    const hidden = $("#show-hidden").checked ? "1" : "0";
    const data = await api(`/directories?path=${encodeURIComponent(path || "")}&hidden=${hidden}`);
    state.folderPath = data.path; state.folderParent = data.parent; state.folderHome = data.home;
    $("#current-folder").textContent = data.path; $("#folder-back").disabled = !data.parent;
    list.innerHTML = data.directories.length ? data.directories.map((folder) => `<li><button type="button" data-path="${escapeHtml(folder.path)}"><span class="f-icon">${icon("folder")}</span><span>${escapeHtml(folder.name)}</span><svg class="chevron" aria-hidden="true"><use href="#i-chevron-right"/></svg></button></li>`).join("") : `<li class="folder-empty">Esta pasta não contém outras pastas disponíveis.</li>`;
    list.querySelectorAll("button[data-path]").forEach((button) => button.addEventListener("click", () => loadDirectories(button.dataset.path, false)));
  } catch (error) {
    if (fallback) return loadDirectories("~", false);
    errorBox.textContent = `${error.message}. Escolha outra pasta ou volte ao diretório anterior.`; errorBox.classList.remove("hidden"); list.innerHTML = "";
  } finally { loading.classList.add("hidden"); list.removeAttribute("aria-busy"); }
}

async function openFolderPicker() { $("#folder-dialog").showModal(); await loadDirectories($("#path").value || "~"); }
$("#browse-button").addEventListener("click", openFolderPicker);
$("#folder-back").addEventListener("click", () => state.folderParent && loadDirectories(state.folderParent, false));
$("#folder-home").addEventListener("click", () => loadDirectories(state.folderHome || "~", false));
$("#show-hidden").addEventListener("change", () => loadDirectories(state.folderPath, false));
$("#select-current").addEventListener("click", () => { if (!state.folderPath) return; $("#path").value = state.folderPath; $("#folder-dialog").close("selected"); });
$("#folder-dialog").addEventListener("close", () => $("#browse-button").focus());
$$('input[name="mode"]').forEach((input) => input.addEventListener("change", () => { if (input.checked && !["queued", "running", "executing"].includes(state.status)) setPipelineMode(input.value); }));
$("#analyze-form").addEventListener("submit", startAnalysis);
$("#confirm-check").addEventListener("change", updateSelectionSummary);
$("#execute-button").addEventListener("click", execute);
$("#cancel-button").addEventListener("click", async () => { await api(`/tasks/${state.taskId}/cancel`, { method: "POST", body: "{}" }); poll(); });
$("#retry-button").addEventListener("click", () => { $("#error-panel").classList.add("hidden"); $("#path").focus(); });
$("#new-button").addEventListener("click", () => { document.querySelectorAll("#task-section,#plan-section,#result-section,#error-panel").forEach((el) => el.classList.add("hidden")); state.taskId = null; state.activeStep = null; renderPipeline(null); window.scrollTo({ top: 0, behavior: scrollBehavior() }); });
$("#refresh-history").addEventListener("click", loadHistory);
loadHistory();
