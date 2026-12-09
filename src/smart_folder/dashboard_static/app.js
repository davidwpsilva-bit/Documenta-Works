"use strict";
const $ = (selector) => document.querySelector(selector);
const sourceNames = {triskelion: "Triskelion", gdrive: "Google Drive", tiflux: "Tiflux"};
const sourceIcons = {triskelion: "network", gdrive: "folder", tiflux: "ticket"};
const labels = {
 "phase1-slides":["Apresentação · Etapa 1", "Entregas técnicas de David · dados, validação e demonstração do agente", "Apresentação"],
 "rag-architecture":["Arquiteturas para um RAG futuro", "Opções para discussão · nenhuma infraestrutura implantada ou conteúdo indexado", "Da documentação à resposta com fontes"],
 analytics:["Painel documental", "Clientes - Documentação Técnica · inventário de metadados e atualização cadastral pelas APIs", "Temas e cobertura de clientes"],
  "execution-summary": ["Resumo das execuções", "Execuções verificadas de 29/10/2026 · horários de São Paulo.", "Organização por pasta"],
  links: ["Revisar vinculações", "Aceite, revise ou recuse as sugestões. As decisões ficam salvas neste computador.", "Fila de vinculações"],
  "drive-history": ["Alterações no Google Drive", "Registro local das execuções de organização: o que foi criado, movido e renomeado, por plano.", "Histórico de alterações no Drive"],
  consolidated: ["Clientes, em uma só visão.", "Cruze os cadastros e encontre as lacunas entre suas fontes.", "Visão consolidada"],
  triskelion: ["Clientes no Triskelion", "Identidade dos clientes e referências para cruzar os cadastros.", "Cadastro Triskelion"],
  gdrive: ["Pastas no Google Drive", "Subpastas diretas de Clientes - Documentação Técnica.", "Pastas de clientes"],
  tiflux: ["Clientes no Tiflux", "Nome, razão social e CNPJ dos cadastros disponíveis na API.", "Cadastro Tiflux"]
};
let state = null, moduleName = "consolidated", page = 1, pageSize = 25;
let timer = null, busy = false, exactId = null, retryUntil = 0, decisionBusy = false;
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const icon = (id) => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
const normalize = (value) => String(value ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
function doc(value) {
  return value && value.length === 14 ? value.replace(/(.{2})(.{3})(.{3})(.{4})(.{2})/, "$1.$2.$3/$4-$5") : "Não informado";
}
function date(value) {
  return value ? new Date(value).toLocaleString("pt-BR", {timeZone:"America/Sao_Paulo", day:"2-digit", month:"2-digit", hour:"2-digit", minute:"2-digit"}) : "Ainda não consultado";
}
function notice(message) {
  $("#notice").textContent = message;
  $("#notice").hidden = !message;
}
function rowsForModule() {
  if (!state) return [];
  if (moduleName === "links") return state.links || [];
  if (moduleName === "drive-history") return state.driveHistory || [];
  if (moduleName === "consolidated") return state.rows;
  return state.sources[moduleName].records.map(record => {
    const row = state.rows.find(r => r[moduleName].some(item => item.id === record.id));
    return {...record, registry:row};
  });
}
function filteredRows() {
  const query = normalize($("#search").value);
  const filter = $("#filter").value;
  return rowsForModule().filter(row => {
    if (moduleName === "drive-history") {
      const text = JSON.stringify([row.clientName, row.folderName, row.folderId, row.id]);
      return (!query || normalize(text).includes(query)) && (filter === "all" || row.status === filter);
    }
    if (moduleName === "links") {
      const text = JSON.stringify([row.leftRef,row.rightRef,row.left?.name,row.right?.name,row.left?.cnpj,row.right?.cnpj]);
      return (!query || normalize(text).includes(query)) && (filter === "all" || row.status === filter);
    }
    const registry = moduleName === "consolidated" ? row : row.registry;
    if (exactId && registry?.id !== exactId) return false;
    const text = moduleName === "consolidated" ? JSON.stringify([
      row.name, row.cnpj, ...Object.keys(sourceNames).flatMap(s => row[s].map(r => [r.id,r.name,r.cnpj,r.social,r.aliases]))
    ]) : JSON.stringify([row.name,row.id,row.cnpj,row.social,row.aliases]);
    if (query && !normalize(text).includes(query)) return false;
    if (!registry) return filter === "all";
    return filter === "all" || (filter === "review" && registry.review)
      || (filter === "linked" && registry.coverage > 1)
      || (filter === "single" && registry.coverage === 1)
      || (filter === "no-drive" && !registry.gdrive.length);
  });
}
function sourceCell(records, isDrive=false) {
  if (!records.length) return `<span class="unavailable">Sem vínculo confirmado</span>`;
  return records.map(record => `<div class="record">${isDrive
    ? `<a class="drive-link" href="${esc(record.link)}" target="_blank" rel="noopener noreferrer">Abrir pasta ${icon("external")}</a><small>${esc(record.name)}</small>`
    : `<span>${esc(record.name)}</span>`}<small class="mono">${esc(record.id)}</small></div>`).join("");
}
function driveCell(row) {
  const suggested = row.candidates.flatMap(c => state.rows.find(r=>r.id===c.id)?.gdrive || []);
  return sourceCell(row.gdrive,true) + (suggested.length
    ? `<details class="details"><summary>${suggested.length} pasta(s) sugerida(s)</summary><p>Somente nome exato normalizado; confirme o vínculo.</p>${sourceCell(suggested,true)}</details>` : "");
}
function reviewCell(row) {
  const kind = row.review ? "review" : row.coverage > 1 ? "linked" : "single";
  const label = row.review ? "Revisar associação" : row.manualAccepted ? "Aceito por você" : row.coverage > 1 ? "Vínculo confirmado" : "Uma fonte";
  const details = row.notes.length ? `<details class="details"><summary>Ver critérios e sugestões</summary>${row.notes.map(n=>`<p>${esc(n)}</p>`).join("")}${row.candidates.map(c=>`<button class="candidate" data-candidate="${esc(c.id)}">Ver ${esc(c.name)}</button>`).join("")}</details>` : "";
  const organize = row.manualAccepted ? row.gdrive.map(g=>`<button class="organize-button" data-organize="${esc(g.id)}" data-row="${esc(row.id)}" ${!state.complete||state.organizing||state.running ? "disabled" : ""}>Planejar organização${row.gdrive.length>1 ? ": "+esc(g.name) : " do Drive"}</button>`).join("") : "";
  return `<span class="badge ${kind}">${esc(label)}</span><span class="coverage">${row.coverage} de 3 fontes confirmadas</span>${details}${organize}`;
}
function endpointCell(row, ref) {
  if (!row) { const name=state.analytics?.identityNames?.[ref]; return `<span class="client-name">${esc(name || "Nome ainda não recuperado")}</span><small class="coverage">${name ? "Último nome conhecido · ausente da coleta atual" : "Atualize as APIs para tentar recuperar o nome"}</small><small class="mono">ID: ${esc(ref)}</small>`; }
  return `<span class="client-name">${esc(row.name)}</span><span class="doc">${esc(doc(row.cnpj))}</span>${Object.keys(sourceNames).filter(s=>row[s].length).map(s=>`<div class="endpoint-source"><strong>${sourceNames[s]}</strong>${sourceCell(row[s],s==="gdrive")}</div>`).join("")}`;
}
function historyRow(run) {
  const map = {completed:["linked","Concluído"], partial:["review","Parcial"], error:["review","Falha"],
    executing:["single","Executando"], review:["single","Em revisão"], cancelled:["single","Cancelado"]};
  const [kind,label] = map[run.status] || ["single", run.status || "Desconhecido"];
  const summary = `${run.moved} movimento(s) · ${run.created} pasta(s) criada(s) · ${run.renamed} renomeação(ões)`;
  const notes = [run.error, run.auditError].filter(Boolean).map(n=>`<p class="link-reason">${esc(n)}</p>`).join("");
  return `<tr><td><span class="client-name">${esc(run.origin === "Organizador independente" && run.clientName === run.folderName ? "Varredura de pasta e subpastas" : run.clientName || run.folderName || "Cliente não identificado")}<small>${esc(run.origin || "Dashboard de clientes")}</small><small class="mono">Execução: ${esc(run.id || "")}</small></span></td><td class="source-cell">${run.folderId ? `<a class="drive-link" href="https://drive.google.com/drive/folders/${encodeURIComponent(run.folderId)}" target="_blank" rel="noopener noreferrer">${esc(run.folderName || "Abrir pasta no Drive")} ${icon("external")}</a>` : esc(run.folderName || "Pasta não identificada")}<small class="mono">ID da pasta: ${esc(run.folderId || "—")}</small></td><td class="doc">${esc(date(run.createdAt))}</td><td><span class="badge ${kind}">${esc(label)}</span><small class="coverage">${esc(summary)}</small>${notes}</td></tr>`;
}
function linkRow(link) {
  const status = {accepted:"Aceito",review:"Revisar",rejected:"Recusado"}[link.status];
  const disabled = decisionBusy || state.running || state.organizing || !link.available;
  return `<tr><td class="source-cell">${endpointCell(link.left,link.leftRef)}</td><td class="source-cell">${endpointCell(link.right,link.rightRef)}</td><td><span class="badge ${link.status === "accepted" ? "linked" : "review"}">${status}</span><small class="coverage">${link.updatedAt ? "Decisão: "+esc(date(link.updatedAt)) : "Sugestão por nome normalizado"}</small>${link.reason ? `<p class="link-reason">${esc(link.reason)}</p>` : ""}</td><td><div class="decision-actions">${[["accepted","Aceitar"],["review","Revisar"],["rejected","Recusar"]].map(([value,label])=>`<button data-decision="${link.id}" data-status="${value}" class="decision ${value}" ${disabled || (value==="accepted"&&!state.complete) || (value===link.status && link.updatedAt&&!link.blocked) ? "disabled" : ""}>${label}</button>`).join("")}</div></td></tr>`;
}
function renderTable() {
  const presenting = moduleName === "phase1-slides";
  $("#phase1-show").hidden = !presenting;
  $(".registry").hidden = presenting;
  $(".registry").style.display = presenting ? "none" : "";
  if (!presenting) window.documentaPresentation?.leave();
  const summaryOnly = ["execution-summary", "analytics", "rag-architecture", "phase1-slides"].includes(moduleName);
  for (const selector of [".toolbar", ".pagination", ".method", "#export", "#source-status", ".sync-line"]) {
    const element = $(selector);
    if (element) { element.hidden = summaryOnly; element.style.setProperty("display", summaryOnly ? "none" : ""); }
  }
  if (presenting) { $("#drive-plan").hidden = true; window.documentaPresentation.mount(state, changeModule); return; }
  if (moduleName === "rag-architecture") {
    $('#table-head').innerHTML='';$('#table-body').innerHTML='<tr><td>'+ragArchitectureView()+'</td></tr>';
    $('#result-total').textContent='3 opções propostas';$('#empty').hidden=true;$('#drive-plan').hidden=true;return;
  }
  if (moduleName === "analytics") {
    const a=state.analytics,b=a.baseline, pct=(n,d)=>d?(100*n/d).toLocaleString('pt-BR',{maximumFractionDigits:2})+'%':'—';
    $('#table-head').innerHTML='';
    $('#table-body').innerHTML=`<tr><td><div class="panel-metrics">${[[b.universoArquivos,'Arquivos inventariados'],[b.arquivosEmPastasAtivasIdentificadas,'Em pastas da base histórica · '+pct(b.arquivosEmPastasAtivasIdentificadas,b.universoArquivos)],[b.clientesDistintos,'Clientes da base histórica identificados na coleta · '+pct(b.clientesDistintos,a.referenceClients)+' da base'],[b.arquivosEmPastasRevisaveis,'Arquivos com associação histórica revisável'],[a.tifluxActiveGroups,'Empresas com cadastro ativo TiFlux · '+pct(a.tifluxActiveGroups,a.tifluxGroups)], [a.triskelionReferenceMatched,'Empresas Triskelion coincidentes com a base ativa histórica']].map(([n,label],i)=>`<article><b>${n} <button type="button" class="provenance-button" data-provenance="${i}" aria-label="Ver origem: ${esc(label)}">!</button></b><span>${label}</span></article>`).join('')}</div><p>Base de referência: ${a.referenceClients} clientes (26/10). Coleta documental: ${b.inventoryDate ? esc(date(b.inventoryDate))+" · "+(b.inventoryComplete?"concluída no escopo acessível":"parcial")+" · "+b.inventoryFolders+" pastas" : "29/10, parcial"}. Últimas coletas: ${Object.entries(a.sources).map(([k,v])=>esc(k)+': '+esc(date(v.updatedAt))+' ('+esc(v.status)+')').join(' · ')}.</p><h3>Temas nos títulos dos arquivos</h3><div class="topic-bars">${b.temas.map(t=>`<div><span>${esc(t.tema)}</span><meter min="0" max="${b.universoArquivos}" value="${t.totalTema}" aria-label="${esc(t.tema)}"></meter><b>${t.totalTema} · ${pct(t.totalTema,b.universoArquivos)}</b></div>`).join('')}</div><p hidden><strong>De onde vêm os 47?</strong> São clientes distintos da base histórica de 205, identificados pelas pastas de origem dos 557 arquivos da amostra parcial. Clique no “!” para consultar o método e as fontes. Não é uma contagem de clientes ativos confirmados hoje pelo TiFlux.</p><h3>Clientes da base histórica por tema</h3><table><thead><tr><th>Tema</th><th>Arquivos</th><th>Em pastas de ativos</th><th>% do tema</th><th>Clientes</th><th>% dos 205 clientes</th><th>% dos clientes identificados na coleta</th></tr></thead><tbody>${b.temas.map(t=>`<tr><td>${esc(t.tema)}</td><td>${t.totalTema}</td><td>${t.arquivosEmPastasDeAtivosIdentificados}</td><td>${pct(t.arquivosEmPastasDeAtivosIdentificados,t.totalTema)}</td><td>${t.clientesDistintos}</td><td>${pct(t.clientesDistintos,a.referenceClients)}</td><td>${pct(t.clientesDistintos,b.clientesDistintos)}</td></tr>`).join('')}</tbody></table><p hidden>Temas podem se sobrepor. 156 pastas investigadas: 49 correspondências normalizadas/alias, 10 associações descritivas, 10 a revisar, 82 sem correspondência inicial e 5 administrativas. Investigado não significa validado. Duas execuções concluídas: Softplan e 3 Corações, 13 arquivos movidos.</p><p>Atualizar APIs atualiza os cadastros. Triskelion: cadastro atual confrontado com a referência histórica de ativos; não é uma nova confirmação contratual. TiFlux: status cadastral, não contrato. Temas e cobertura documental usam a última coleta documental indicada acima. Filiais com mesma raiz de CNPJ (8 dígitos) são agrupadas dentro de cada fonte; raízes diferentes não são fundidas automaticamente. Sem CNPJ, agrupamento por nome normalizado.</p></td></tr>`;
    $('#result-total').textContent=state.analytics?.baseline?.inventoryComplete ? 'Concluído no escopo acessível' : 'Coleta parcial';$('#empty').hidden=true;$('#drive-plan').hidden=true;return;
  }
  if (summaryOnly) {
    // Snapshot verificado nos journals locais das duas execuções de 29/10/2026.
    const executions = [["Softplan", "13:38", 9, 11], ["3 Corações", "13:53", 4, 10]];
    $("#table-head").innerHTML = "<tr><th scope=\"col\">Pasta</th><th scope=\"col\">Horário</th><th scope=\"col\">Arquivos movidos</th><th scope=\"col\">Pastas criadas</th></tr>";
    $("#table-body").innerHTML = executions.map(row => `<tr>${row.map(value => `<td>${esc(value)}</td>`).join("")}</tr>`).join("");
    $("#caption").textContent = "Execuções de organização de 29/10/2026";
    $("#result-total").textContent = "2 execuções";
    $("#empty").hidden = true;
    $("#drive-plan").hidden = true;
    return;
  }
  const consolidated = moduleName === "consolidated";
  const columns = moduleName === "links" ? ["Cadastro de origem", "Cadastro relacionado", "Decisão", "Ações"]
    : moduleName === "drive-history" ? ["Origem / execução", "Pasta no Drive", "Data", "Resultado"]
    : consolidated ? ["Cliente / ID de referência", "CNPJ", "Triskelion", "Google Drive", "Tiflux", "Associação"]
    : moduleName === "gdrive" ? ["Nome da pasta", "ID da pasta", "Link", "Criação da pasta", "Associação"]
    : ["Cliente", "ID", "CNPJ", moduleName === "tiflux" ? "Razão social" : "IDs Tiflux referenciados", "Associação"];
  $("#table-head").innerHTML = `<tr>${columns.map(c=>`<th scope="col">${c}</th>`).join("")}</tr>`;
  $("#caption").textContent = labels[moduleName][2];
  const rows = filteredRows();
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  page = Math.min(page, pages);
  const slice = rows.slice((page-1)*pageSize, page*pageSize);
  $("#table-body").innerHTML = slice.map(row => moduleName === "links" ? linkRow(row)
    : moduleName === "drive-history" ? historyRow(row)
    : consolidated
    ? `<tr><td><span class="client-name">${esc(row.name)}<small class="mono">${esc(row.id)}</small></span></td><td class="doc">${(row.cnpjs?.length ? row.cnpjs : [row.cnpj]).map(c=>esc(doc(c))).join("<br>")}</td><td class="source-cell">${sourceCell(row.triskelion)}</td><td class="source-cell">${driveCell(row)}</td><td class="source-cell">${sourceCell(row.tiflux)}</td><td>${reviewCell(row)}</td></tr>`
    : `<tr><td><span class="client-name">${esc(row.name)}</span></td><td class="mono">${esc(row.id)}</td>${moduleName === "gdrive"
      ? `<td>${sourceCell([row],true)}</td><td class="doc">${esc(date(row.createdAt))}</td>`
      : `<td class="doc">${esc(doc(row.cnpj))}</td><td>${esc(moduleName === "tiflux" ? row.social || "Não informada" : row.tifluxIds?.join(", ") || "Não informados")}${moduleName === "tiflux" ? `<small class="coverage">Cadastro: ${row.active === true ? "ativo" : row.active === false ? "inativo" : "não informado"}</small>` : ""}</td>`}<td>${row.registry ? reviewCell(row.registry) : "—"}</td></tr>`).join("");
  $("#result-total").textContent = `${rows.length} registros`;
  $("#result-range").textContent = rows.length ? `${(page-1)*pageSize+1}–${Math.min(page*pageSize,rows.length)} de ${rows.length} registros` : "Nenhum registro encontrado";
  $("#page-number").textContent = `${page} / ${pages}`;
  $("#previous").disabled = page <= 1;
  $("#next").disabled = page >= pages;
  $("#export").disabled = !rows.length || moduleName === "links" || moduleName === "drive-history";
  $("#empty").hidden = !!rows.length;
  const attempted = state && Object.values(state.sources).some(s=>s.attemptedAt);
  $("#empty h3").textContent = state?.running ? "Consultando as fontes…" : attempted ? "Nenhum registro nesta visão." : "Conecte os pontos.";
  $("#empty p").textContent = state?.running ? "A coleta está em andamento. As fontes aparecem conforme cada API conclui a consulta." : attempted ? "Revise a busca, o filtro e o estado das integrações acima. Uma fonte sem acesso não confirma ausência de cadastro." : "Atualize as APIs para consultar os clientes no Triskelion, as pastas do Google Drive e os cadastros do Tiflux.";
  $("#empty-refresh").hidden = !!attempted || !!state?.running;
  if (moduleName === "links" && attempted && !rows.length) {
    $("#empty h3").textContent = "Nenhuma vinculação neste filtro.";
    $("#empty p").textContent = "As decisões aceitas e recusadas continuam disponíveis no filtro. Atualize as APIs para encontrar novas sugestões.";
  }
  if (moduleName === "drive-history") {
    $("#empty-refresh").hidden = true;
    $("#empty h3").textContent = "Nenhuma alteração registrada.";
    $("#empty p").textContent = "As organizações executadas no Google Drive aparecem aqui, com o que foi criado, movido e renomeado. Nenhuma alteração foi registrada neste computador ainda.";
  }
}
function renderPlan() {
  if (["execution-summary","analytics","rag-architecture","phase1-slides"].includes(moduleName)) { $("#drive-plan").hidden = true; return; }
  const panel = $("#drive-plan");
  const plan = state.plans?.at(-1);
  panel.hidden = !plan || plan.status === "cancelled";
  if (panel.hidden) return;
  const active = plan.status === "review";
  panel.innerHTML = `<h2>Plano de organização · ${esc(plan.clientName)}</h2><p>Pasta: <strong>${esc(plan.folderName)}</strong>. Somente arquivos diretamente nesta pasta; subpastas existentes são preservadas. Ano e mês pela criação em UTC.</p>${plan.rename ? `<p class="rename-preview">Renomear pasta: <strong>${esc(plan.rename.before)}</strong> → <strong>${esc(plan.rename.after)}</strong></p>` : ""}${plan.warnings.map(w=>`<p class="link-reason">${esc(w)}</p>`).join("")}<div class="plan-files"><table><thead><tr><th>Arquivo (${plan.moves.length})</th><th>Destino dentro da pasta</th></tr></thead><tbody>${plan.moves.map(m=>`<tr><td>${esc(m.name)}</td><td>${esc(m.path.join(" / "))}</td></tr>`).join("") || '<tr><td colspan="2">Nenhum arquivo solto para mover.</td></tr>'}</tbody></table></div>${active ? `<label class="confirm-plan"><input id="confirm-drive" type="checkbox"> Li o plano e autorizo criar as pastas, mover os arquivos listados e aplicar a renomeação indicada.</label><div class="plan-actions"><button class="primary" id="execute-drive" data-plan="${plan.id}" disabled>Aprovar e executar no Drive</button><button class="secondary" id="cancel-drive" data-plan="${plan.id}">Cancelar plano</button></div>` : `<p class="plan-result" role="status">${plan.status === "executing" ? "Executando no Google Drive…" : plan.status === "completed" ? `Concluído: ${plan.result?.moved?.length||0} arquivos movidos, ${plan.result?.created?.length||0} pastas criadas, ${plan.result?.renamed?.length||0} pasta(s) renomeada(s).` : esc(plan.result?.error || "Execução interrompida. Confira o Drive e gere outro plano.")}</p>`}`;
  if(plan.result) panel.insertAdjacentHTML('beforeend', `<p class="coverage">Registro: ${plan.result.moved?.length||0} movimento(s), ${plan.result.created?.length||0} criação(ões), ${plan.result.renamed?.length||0} renomeação(ões).</p><button class="secondary" data-export-plan="${plan.id}">Baixar plano e resultado</button>`);
  if(plan.auditError) panel.insertAdjacentHTML('beforeend',`<p class="link-reason">${esc(plan.auditError)}</p>`);
}
function renderState() {
  if (!state) return;
  retryUntil = Date.now() + state.retryAfter * 1000;
  $("#source-status").innerHTML = Object.entries(sourceNames).map(([key,name]) => {
    const source = state.sources[key];
    $("#count-"+key).textContent = source.updatedAt ? source.records.length : "—";
    const status = state.running ? "Consultando" : ({idle:"Não consultado",ok:"Conectado",error:"Falha na consulta",stale:"Dados anteriores"}[source.status]);
    return `<div class="source"><div class="source-top">${icon(sourceIcons[key])}<strong>${name}</strong><span class="connection"><span class="dot ${esc(source.status)}"></span>${esc(status)}</span></div><div class="source-data"><b>${source.updatedAt ? source.records.length : "—"}</b><span>${key === "gdrive" ? "pastas" : "clientes"}</span></div><div class="source-time">${source.updatedAt ? "Última coleta: "+date(source.updatedAt) : "Aguardando primeira coleta"}</div>${source.error ? `<p class="source-error">${esc(source.error)}${source.status === "stale" ? " Última coleta válida preservada." : ""}</p>` : ""}</div>`;
  }).join("");
  $("#count-consolidated").textContent = Object.values(state.sources).some(s=>s.updatedAt) ? state.rows.length : "—";
  $("#count-links").textContent = state.links?.filter(l=>l.status==="review").length || "0";
  $("#count-drive-history").textContent = state.driveHistory?.length || "0";
  const good = Object.values(state.sources).filter(s=>s.status === "ok").length;
  const attempted = Object.values(state.sources).some(s=>s.attemptedAt);
  $("#sync-summary").textContent = state.running ? "Consultando as três APIs. Você pode continuar navegando." : attempted ? `${good} de 3 fontes atualizadas · horários em São Paulo` : "Nenhuma consulta realizada nesta sessão.";
  if (!state.running && attempted && !state.complete) notice("Coleta parcial: confira as falhas acima. As correspondências usam apenas os dados disponíveis, que podem incluir uma coleta anterior.");
  else if (moduleName === "drive-history" && state.driveHistoryError) notice(state.driveHistoryError);
  else notice(state.decisionError || "");
  updateRefresh();
  renderTable();
  renderPlan();
}
function updateRefresh() {
  const remaining = Math.max(0, Math.ceil((retryUntil-Date.now())/1000));
  const loading = !!state?.running || !!state?.organizing || busy;
  $("#refresh").disabled = loading || remaining > 0;
  $("#refresh").classList.toggle("loading", loading);
  $("#refresh span").textContent = loading ? "Atualizando…" : remaining ? `Atualizar em ${remaining} s` : "Atualizar APIs";
}
async function getState() {
  const response = await fetch("/api/state", {cache:"no-store"});
  if (!response.ok) throw new Error("Não foi possível consultar o servidor local.");
  state = await response.json();
  renderState();
}
let historyBusy = false;
async function syncDriveHistory() {
  if (historyBusy || !state || document.hidden) return;
  historyBusy = true;
  try {
    const response = await fetch('/api/drive/history', {cache:'no-store'});
    if (!response.ok) throw new Error('Histórico local indisponível. Recarregue o painel.');
    const result = await response.json();
    const changed = JSON.stringify(state.driveHistory) !== JSON.stringify(result.runs)
      || state.driveHistoryError !== result.error;
    state.driveHistory = result.runs;
    state.driveHistoryError = result.error;
    $('#count-drive-history').textContent = result.runs.length;
    if (moduleName === 'drive-history') {
      if (changed) renderTable();
      notice(result.error || 'Histórico local atualizado automaticamente a cada 5 segundos.');
    }
  } catch(error) {
    if (moduleName === 'drive-history') notice(error.message);
  } finally { historyBusy = false; }
}
function schedulePoll() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try { await getState(); }
    catch { notice("Conexão com o servidor local interrompida. Verifique se o dashboard está em execução."); }
    if (state?.running || state?.organizing) schedulePoll();
  },1500);
}
async function refresh() {
  if (busy || state?.running) return;
  busy = true;
  updateRefresh();
  try {
    const response = await fetch("/api/refresh", {method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Não foi possível iniciar a atualização.");
    await getState();
    schedulePoll();
  } catch(error) { notice(error.message || "Falha na conexão. Tente novamente."); }
  finally { busy = false; updateRefresh(); }
}
function changeModule(name) {
  moduleName = name;
  page = 1;
  exactId = null;
  $("#search").value = "";
  $("#filter").innerHTML = name === "links" ? '<option value="review">A revisar</option><option value="accepted">Aceitos</option><option value="rejected">Recusados</option><option value="all">Todas as decisões</option>'
    : name === "drive-history" ? '<option value="all">Todas as execuções</option><option value="completed">Concluídas</option><option value="partial">Parciais</option><option value="error">Com falha</option>'
    : '<option value="all">Todos os registros</option><option value="review">Precisam de revisão</option><option value="linked">Vínculo confirmado</option><option value="single">Apenas uma fonte</option><option value="no-drive">Sem pasta confirmada</option>';
  document.querySelectorAll(".nav-item").forEach(button => {
    const selected = button.dataset.module === name;
    button.classList.toggle("selected", selected);
    if (selected) button.setAttribute("aria-current","page"); else button.removeAttribute("aria-current");
  });
  $("#module-title").textContent = labels[name][0];
  $("#module-description").textContent = labels[name][1];
  $("#table-title").textContent = labels[name][2];
  renderTable();
  renderPlan();
  if (name === 'drive-history') syncDriveHistory();
}
function csvCell(value) {
  let text = String(value ?? "");
  if (/^[\s]*[=+@\-\t\r]/.test(text)) text = "'"+text;
  return '"'+text.replace(/"/g,'""')+'"';
}
function exportCsv() {
  const rows = filteredRows();
  const headers = moduleName === "consolidated"
    ? ["Cliente","CNPJ","IDs Triskelion","IDs Google Drive","Links Google Drive","IDs Tiflux","Associação","Observações","Critério de atualização"]
    : ["ID","Nome",moduleName === "gdrive" ? "Link" : "CNPJ","Associação","Critério de atualização"];
  const freshness = Object.entries(state.sources).map(([s,v])=>`${sourceNames[s]}: ${v.status}, ${v.updatedAt || "sem coleta"}`).join("; ");
  const data = rows.map(row => moduleName === "consolidated"
    ? [row.name,row.cnpj,row.triskelion.map(r=>r.id).join("; "),row.gdrive.map(r=>r.id).join("; "),row.gdrive.map(r=>r.link).join("; "),row.tiflux.map(r=>r.id).join("; "),row.status,row.notes.join(" "),freshness]
    : [row.id,row.name,moduleName === "gdrive" ? row.link : row.cnpj,row.registry?.status || "",freshness]);
  const csv = "\ufeff"+[headers,...data].map(row=>row.map(csvCell).join(";")).join("\r\n");
  const url = URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
  const a = document.createElement("a");
  a.href = url; a.download = `documenta-${moduleName}-${new Date().toISOString().slice(0,10)}.csv`;
  a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$("#refresh").addEventListener("click",refresh);
$("#empty-refresh").addEventListener("click",refresh);
$("#modules").addEventListener("click", event=>{const button=event.target.closest("[data-module]"); if(button)changeModule(button.dataset.module);});
$("#search").addEventListener("input",()=>{exactId=null;page=1;renderTable();});
$("#filter").addEventListener("change",()=>{exactId=null;page=1;renderTable();});
$("#page-size").addEventListener("change",()=>{pageSize=Number($("#page-size").value);page=1;renderTable();});
$("#previous").addEventListener("click",()=>{page--;renderTable();});
$("#next").addEventListener("click",()=>{page++;renderTable();});
$("#export").addEventListener("click",exportCsv);
$("#table-body").addEventListener("click",event=>{
  const decision = event.target.closest("[data-decision]");
  if (decision) { submitDecision(decision); return; }
  const organize = event.target.closest("[data-organize]");
  if (organize) { previewDrive(organize); return; }
  const button = event.target.closest("[data-candidate]");
  if (!button) return;
  const id = button.dataset.candidate;
  changeModule("consolidated");
  $("#filter").value = "all";
  const target = state.rows.find(r=>r.id===id);
  exactId = id;
  $("#search").value = target?.name || "";
  renderTable();
  $("#search").focus();
});
async function post(path,data) {
  const response = await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const result = await response.json();
  if(!response.ok) throw new Error(result.error || "A operação não foi concluída.");
  return result;
}
async function submitDecision(button) {
  if(decisionBusy)return;
  decisionBusy=true; renderTable();
  try { await post('/api/decision',{id:button.dataset.decision,status:button.dataset.status}); await getState(); }
  catch(error) { notice(error.message); }
  finally {decisionBusy=false;renderTable();}
}
async function previewDrive(button) {
  button.disabled=true;
  button.textContent="Analisando a pasta…";
  try { await post('/api/drive/preview',{rowId:button.dataset.row,folderId:button.dataset.organize}); await getState(); $('#drive-plan').scrollIntoView({block:'start',behavior:'auto'}); }
  catch(error) {notice(error.message);button.disabled=false;button.textContent="Planejar organização do Drive";}
}
$('#drive-plan').addEventListener('change',event=>{
  if(event.target.id==='confirm-drive')$('#execute-drive').disabled=!event.target.checked;
});
$('#drive-plan').addEventListener('click',async event=>{
  const exported=event.target.closest('[data-export-plan]');
  if(exported){
    const plan=state.plans.find(p=>p.id===exported.dataset.exportPlan);
    const url=URL.createObjectURL(new Blob([JSON.stringify(plan,null,2)],{type:'application/json'}));
    const a=document.createElement('a');a.href=url;a.download=`drive-plano-${plan.id}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return;
  }
  const execute=event.target.closest('#execute-drive');
  const cancel=event.target.closest('#cancel-drive');
  if(!execute&&!cancel)return;
  const button=execute||cancel;button.disabled=true;
  try {await post(execute?'/api/drive/execute':'/api/drive/cancel',{planId:button.dataset.plan,confirmed:execute?$('#confirm-drive').checked:false});await getState();if(execute)schedulePoll();}
  catch(error){notice(error.message);button.disabled=false;}
});
document.addEventListener("keydown", event=>{
  if(event.key==="/" && !["INPUT","TEXTAREA","SELECT"].includes(document.activeElement.tagName)) {event.preventDefault();$("#search").focus();}
});
setInterval(updateRefresh,1000);
setInterval(syncDriveHistory,5000);
window.addEventListener('focus',syncDriveHistory);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncDriveHistory();});
getState().then(()=>{const requested=new URLSearchParams(location.search).get('module');if(requested&&Object.prototype.hasOwnProperty.call(labels,requested))changeModule(requested);if(state.running||state.organizing)schedulePoll();}).catch(()=>notice("Não foi possível acessar o servidor local. Verifique se ele está em execução e recarregue a página."));

// Evidência de cada indicador, acessível por teclado e sem inserir HTML de fontes externas.
const provenanceDetails = [
 ["1.491 arquivos da amostra", "Fonte: journal local organizer-runs/a5ba8c852fed4988b97e9e86df5a889a.json. Varredura de 29/10/2026 na pasta Clientes - Documentação Técnica e subpastas: 612 pastas, 1.500 itens inspecionados, 9 atalhos. Os 1.491 são arquivos únicos registrados nas sugestões. A coleta atingiu um limite e é parcial; não representa todo o Drive. Temas inferidos dos títulos, sem leitura do conteúdo."],
 ["557 arquivos em pastas identificadas", "Fonte: cruzamento por IDs das pastas de origem/ancestrais do journal de 29/10 com a aba Conferência completa de clientes_nao_localizados_base_ativa_2026-10-28.xlsx. Aceitos somente nome normalizado ou alias documentado. 557 ÷ 1.491 = 37,36%. Estar numa pasta não valida o pertencimento ou conteúdo do arquivo. Não utiliza o destino sugerido para confirmar cliente."],
 ["Origem dos 47 clientes", "São 47 nomes canônicos distintos da base histórica de 205 clientes com pelo menos um dos 557 arquivos em pastas identificadas na amostra. Base utilizada: aba Base utilizada de clientes_nao_localizados_base_ativa_2026-10-28.xlsx, snapshot Triskelion de 26/10/2026. Critério de atividade dessa base: monitoramento e/ou FinOps nas contas visíveis. Identidade da pasta: nome normalizado ou alias documentado, nunca só semelhança. Os 49 vínculos de pastas não são 49 clientes com arquivos na amostra: ela contém documentos de 47 clientes distintos. Associações descritivas e candidatos foram excluídos. Não é confirmação atual de contrato TiFlux e não foi recalculado por grupos de filiais: é a unidade cliente da base original. Fonte do resultado: topicos_clientes_ativos_identificados_2026-10-30.json. 47 ÷ 205 = 22,93% da base de referência, não cobertura documental completa."],
 ["80 arquivos revisáveis", "Mesmo journal e planilha do cruzamento histórico. São arquivos em pastas com associação descritiva ou candidato a revisar. Ficam fora dos 557 identificados e dos 47 clientes; não são classificados como inativos."],
 ["Cadastro ativo TiFlux — API", "Fonte: última coleta de GET /api/v2/clients pelo botão Atualizar APIs. Conta grupos com pelo menos um cadastro cujo status é true. CNPJs com os mesmos 8 primeiros dígitos são agrupados dentro do TiFlux; sem CNPJ, usa nome normalizado. Percentual: grupos ativos ÷ grupos TiFlux coletados, não sobre 205 ou 47. Abrange o cadastro consultado, não somente os clientes desta pasta. Sem coleta, o zero representa ausência de dados e não ausência de clientes. Cadastro ativo não comprova contrato ativo; GET /contracts retornou 40301 na consulta de 30/10."],
 ["Triskelion — correspondência com referência histórica", "Fonte: cadastros da última coleta Triskelion, confrontados por nome normalizado com os 205 nomes do snapshot de 26/10. Agrupa por raiz CNPJ quando disponível, senão por nome. Não consulta novamente indicadores de monitoramento/FinOps de contas nem confirma contrato atual. Não é automaticamente o mesmo denominador dos 47 clientes históricos. Consulte horários e estado das fontes no painel."],
];
document.addEventListener('click', event=>{
 const trigger=event.target.closest('[data-provenance]');if(!trigger)return;
 const entry=state.analytics?.baseline?.inventoryDate && Number(trigger.dataset.provenance)<4 ? ["Origem: nova coleta de metadados", "Inventário recursivo de Clientes - Documentação Técnica, data "+date(state.analytics.baseline.inventoryDate)+". Arquivos únicos por ID; atalhos não seguidos. Temas pelos títulos. Clientes identificados pelo ID da pasta associado a nome normalizado/alias documentado, ou pelo nome normalizado na base histórica de 205. Não confirma contrato atual nem conteúdo. Associações históricas por ID foram preservadas; casos revisáveis continuam separados. Estado completo/parcial exibido no painel."] : provenanceDetails[Number(trigger.dataset.provenance)];if(!entry)return;
 let modal=document.querySelector('#provenance-dialog');
 if(!modal){modal=document.createElement('dialog');modal.id='provenance-dialog';modal.setAttribute('aria-labelledby','provenance-title');modal.innerHTML='<h2 id="provenance-title"></h2><p id="provenance-text"></p><form method="dialog"><button class="secondary">Fechar</button></form>';document.body.append(modal);modal.addEventListener('click',e=>{if(e.target===modal){const r=modal.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)modal.close();}});}
 modal.querySelector('h2').textContent=entry[0];modal.querySelector('p').textContent=entry[1];modal.showModal();
});

function ragArchitectureView(){
 const flow=(nodes)=>'<ol class="rag-flow">'+nodes.map(([name,desc])=>`<li><strong>${name}</strong><span>${desc}</span></li>`).join('')+'</ol>';
 const options=[
 {title:'1 · Piloto local com agente',benefit:'Validar qualidade com uma amostra autorizada e controlar cada etapa.',ingest:[['Drive autorizado','OAuth no servidor · somente leitura'],['Extração e catálogo','Exportar Docs/Sheets/Slides e extrair texto; preservar versão e permissões'],['Índice local','Busca textual + vetorial; trechos com fileId, cliente e fonte']],query:[['Usuário autenticado','Interface local ou agente'],['Busca filtrada','Cliente + permissões + versão válida'],['Modelo e fontes','Enviar apenas trechos autorizados; citar o arquivo original']],trade:'Menor esforço de infraestrutura no piloto; operação, backup, identidade e disponibilidade dependem da máquina. Se o modelo for externo, trechos sairão da máquina e isso precisa de aprovação.'},
 {title:'2 · Site próprio na AWS',benefit:'Experiência personalizada, integração com cadastros e maior controle sobre o fluxo.',ingest:[['Drive → coletor','Agenda + coleta incremental; credencial em Secrets Manager'],['Fila e processamento','SQS + worker Lambda ou ECS conforme tamanho/tempo; extração e versionamento'],['S3 + base de conhecimento','Conteúdo autorizado e metadados → Bedrock Knowledge Bases; escolher modalidade e índice no piloto']],query:[['Site + identidade','Login corporativo; backend validando usuário'],['API de consulta','Recuperar trechos permitidos; filtro cliente + ACL aplicado no servidor'],['Bedrock → resposta','Gerar com evidências, links e indicação de informação insuficiente']],trade:'Mais liberdade e maior responsabilidade de operação. Custos dependem de volume, índice, extração, modelos e consultas. Na modalidade com índice gerido pelo cliente, a aplicação deve implementar a autorização documental; não presumir herança automática de ACL do Drive.'},
 {title:'3 · Amazon Quick com conector Drive',benefit:'Avaliar uma experiência gerenciada de pesquisa e perguntas sobre documentos.',ingest:[['Drive selecionado','Administrador configura conector e escopo autorizado'],['Knowledge base Quick','Sincronizar e indexar conteúdo selecionado'],['Espaço / agente','Disponibilizar a base aos usuários autorizados']],query:[['Usuário corporativo','Identidade compatível com o serviço'],['Pesquisa / agente Quick','Consultar a base e recuperar evidências'],['Resposta com referências','Avaliar utilidade, fontes e acesso no piloto']],trade:'Menos construção da experiência de consulta; depende de licenças, conector, limites e integração de identidade. Validar ACL por documento para a configuração escolhida: acesso à base inteira não substitui permissões do arquivo.'}
 ];
 return `<div class="rag-module"><p class="rag-tag">Proposta de continuidade · não é entrega implantada da Fase 1</p><h3>O que temos hoje e o que falta</h3><p>Hoje: inventário de metadados, associação de clientes e revisão humana. Para RAG: autorizar leitura de conteúdo, extrair texto, criar trechos pesquisáveis e respeitar permissões em cada consulta. CNPJ/cliente ajuda a filtrar; não concede acesso ao documento.</p><h3>Exemplo visual · caminho completo</h3><p>Diagramas conceituais. Setas representam o fluxo de dados; nenhum componente abaixo foi implantado.</p><div class="rag-blueprints">${[
 ['Piloto local','Seu computador','Drive autorizado','Extrator local','Índice local','Chat local','Busca + permissões','Modelo escolhido'],
 ['Site na AWS','Conta AWS a definir','Drive autorizado','Coletor → SQS → worker','S3 + Knowledge Base','Site + login corporativo','API + filtro de acesso','Modelo Bedrock'],
 ['Amazon Quick','Ambiente corporativo Quick','Drive autorizado','Conector + sincronização','Knowledge base Quick','Usuário + espaço Quick','Agente / pesquisa','Resposta com referências']
].map(([title,boundary,drive,extract,index,ui,search,model])=>`<figure class="rag-blueprint"><figcaption>${title}</figcaption><div class="rag-origin">${drive}</div><div class="rag-arrow" aria-hidden="true">↓</div><div class="rag-boundary"><span class="rag-boundary-label">${boundary}</span><div class="rag-node">${extract}</div><div class="rag-arrow" aria-hidden="true">↓</div><div class="rag-node rag-index">${index}<small>Trechos + fonte + versão + permissões</small></div><div class="rag-arrow" aria-hidden="true">↑ consulta autorizada</div><div class="rag-node">${ui}</div><div class="rag-arrow" aria-hidden="true">↓</div><div class="rag-node">${search}</div><div class="rag-arrow" aria-hidden="true">↓</div><div class="rag-node">${model}</div></div><div class="rag-arrow" aria-hidden="true">↓</div><div class="rag-answer">Resposta + link do documento</div></figure>`).join('')}</div><h3>Como a consulta apareceria para a pessoa</h3><div class="rag-chat" aria-label="Exemplo fictício de consulta RAG"><header>Consulta de documentos <span>Demonstração fictícia</span></header><div class="rag-question">Onde encontro o kickoff do Cliente Exemplo?</div><ol class="rag-query-steps"><li>Identificar usuário e suas permissões</li><li>Buscar trechos do cliente no índice</li><li>Gerar resposta com evidência</li></ol><div class="rag-chat-answer"><strong>Encontrei uma referência ao kickoff.</strong><p>O documento “Kickoff — Cliente Exemplo” descreve o objetivo, os responsáveis e as etapas iniciais do projeto.</p><div class="rag-citation">Fonte ilustrativa: Drive / Cliente Exemplo / Projetos / Kickoff<br>Versão: exemplo · acesso: permitido no cenário fictício</div><p>Se o usuário não tiver acesso ou não houver evidência suficiente, o sistema deve informar que não encontrou uma fonte autorizada.</p></div></div>${options.map((o,i)=>`<details class="rag-option" ${i===0?'open':''}><summary>${o.title}</summary><p>${o.benefit}</p><h4>Preparação dos documentos · fora do caminho da pergunta</h4>${flow(o.ingest)}<h4>Consulta · caminho da pergunta</h4>${flow(o.query)}<p class="rag-trade">${o.trade}</p></details>`).join('')}<h3>Dados que acompanham cada trecho</h3><table><thead><tr><th>Campo</th><th>Para quê</th></tr></thead><tbody><tr><td>fileId, URL, versão, data de sincronização</td><td>Citar a origem, evitar documento antigo e rastrear atualização.</td></tr><tr><td>Cliente canônico, grupo empresarial, tema</td><td>Filtrar e contextualizar; preservar CNPJs e vínculos originais.</td></tr><tr><td>Usuários/grupos autorizados e estado da ACL</td><td>Impedir recuperação de conteúdo sem acesso. Mudanças de permissão invalidam índice/cache.</td></tr><tr><td>Trecho, hash e estado de extração</td><td>Atualizar somente alterações e isolar falhas de OCR ou formatos não suportados.</td></tr></tbody></table><h3>Como manter rápido e atualizado</h3><p>Preparar o índice em segundo plano; consultar o índice em vez de percorrer o Drive a cada pergunta. Sincronização incremental, exclusões e revogações devem remover trechos antigos. Cache deve variar por identidade/permissão e versão; não compartilhar respostas entre usuários sem autorização equivalente.</p><h3>Validação antes de escolher</h3><table><thead><tr><th>Critério</th><th>Como medir no piloto</th></tr></thead><tbody><tr><td>Qualidade</td><td>Perguntas reais com resposta de referência; avaliar recuperação, citação e resposta sem evidência.</td></tr><tr><td>Segurança</td><td>Usuários com permissões diferentes; documento revogado/excluído não pode aparecer nem em cache.</td></tr><tr><td>Latência</td><td>Medir p50/p95 de autenticação, busca e geração; não há benchmark ou meta acordada.</td></tr><tr><td>Custo</td><td>Registrar extração, embeddings, armazenamento/índice e tokens por pergunta. Sem estimativa financeira validada.</td></tr><tr><td>Operação</td><td>Fila de falhas, tentativas limitadas, logs sem conteúdo sensível, restauração do índice e desligamento do piloto.</td></tr></tbody></table><p><strong>Próximo passo proposto:</strong> selecionar uma amostra autorizada, perguntas de teste e usuários revisores; comparar as opções antes de decidir arquitetura. Região, conta AWS, orçamento, retenção, RTO/RPO e metas de desempenho ainda precisam ser definidos.</p><p>Fontes oficiais consultadas em 03/11/2026: <a href="https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html" target="_blank" rel="noopener noreferrer">Bedrock Knowledge Bases</a> · <a href="https://docs.aws.amazon.com/quick/latest/userguide/knowledge-base-integrations.html" target="_blank" rel="noopener noreferrer">Amazon Quick: bases de conhecimento</a>. Capacidades dos serviços não comprovam configuração no nosso ambiente.</p></div>`;
}
