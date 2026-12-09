"use strict";
window.documentaPresentation = (() => {
  let root, state, openModule, current = 0, loaded = false, inventoryData = null, requestId = 0;
  const chapters = ['Visão geral','Fontes','Metadados','Validação','Resultados','Organização','Agente','Balanço'];
  const e = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const number = v => typeof v === 'number' ? v.toLocaleString('pt-BR') : '—';
  const pct = (n,d) => d ? (100*n/d).toLocaleString('pt-BR',{maximumFractionDigits:2})+'%' : '—';
  const date = v => v ? new Date(v).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}) : 'Não consultado';
  const q = s => root.querySelector(s);
  const heading = (n,title,text) => `<span class="phase1-kicker">ETAPA 1 / ${n}</span><h2>${title}</h2><p class="phase1-lead">${text}</p>`;
  const link = (module,label) => `<button class="phase1-link" data-open="${module}">${label} ↗</button>`;
  const sourceCopy = {
    triskelion:['Triskelion','Identificar o cadastro do cliente','ID, nome e CNPJ ajudam a relacionar as entidades. Coincidência com a base histórica não comprova contrato vigente.'],
    gdrive:['Google Drive','Saber onde a documentação está','ID da pasta, nome e link preservam a origem. A integração consulta a API do Drive; o inventário recursivo fica salvo localmente.'],
    tiflux:['TiFlux','Conferir identidade e situação cadastral','Nome, razão social e CNPJ complementam o cruzamento. Cadastro ativo é diferente de contrato ativo; a consulta de contratos teve bloqueio de permissão.']
  };
  function build() {
    root.innerHTML = `<div class="phase1-deck"><header class="phase1-controls"><span>DOCUMENTA WORKS <small>Entregas · David</small></span><button data-fullscreen>Tela cheia ⛶</button></header><nav class="phase1-chapters" aria-label="Capítulos da apresentação">${chapters.map((c,i)=>`<button data-slide="${i}" aria-pressed="${i===0}"><small>0${i+1}</small>${c}</button>`).join('')}</nav><div class="phase1-stage">
    <article class="phase1-slide" data-panel="0">${heading('01','Da documentação dispersa<br>à informação localizável.','A primeira etapa criou a base para enxergar o acervo, cruzar clientes e validar a organização com revisão humana.')}<div class="phase1-metrics" id="phase1-overview"></div><div class="phase1-flow"><span>Consultar fontes</span><b>→</b><span>Inventariar</span><b>→</b><span>Validar vínculos</span><b>→</b><span>Localizar documentos</span></div><details><summary>De onde vêm os números?</summary><p id="phase1-origin"></p><p>O portal é uma aplicação local para alinhar e validar dados. O acompanhamento do projeto está no ClickUp, com tarefas espelhadas no Trello.</p></details></article>
    <article class="phase1-slide" data-panel="1" hidden>${heading('02','Três fontes. Uma visão do cliente.','O portal mostra os cadastros lado a lado para investigar diferenças e preservar a origem de cada registro.')}<div class="phase1-tabs" aria-label="Escolher integração">${Object.entries(sourceCopy).map(([k,v])=>`<button data-source="${k}" aria-pressed="${k==='triskelion'}">${v[0]}</button>`).join('')}</div><div class="phase1-feature" id="phase1-source"></div><p class="phase1-note">“Atualizar APIs”, no topo do portal, faz uma nova consulta. Trocar slides ou explorar esta apresentação não atualiza as fontes externas.</p></article>
    <article class="phase1-slide" data-panel="2" hidden>${heading('03','Metadados que tornam o acervo verificável.','Em vez de apenas listar nomes, o inventário registra origem, localização, datas e link para abrir o documento.')}<div class="phase1-split"><div><h3>Explore um registro real</h3><div class="phase1-tabs">${[['name','Nome'],['path','Caminho'],['createdTime','Criação'],['modifiedTime','Alteração'],['url','Link']].map(([k,v])=>`<button data-field="${k}" aria-pressed="${k==='name'}">${v}</button>`).join('')}</div><div id="phase1-field" class="phase1-feature" role="status"></div></div><div><h3>Cobertura do inventário</h3><div id="phase1-coverage"></div><p class="phase1-note">Data de criação do Drive não é necessariamente a data de negócio do documento. O conteúdo não foi extraído nem indexado.</p></div></div><p id="phase1-inventory-error" role="status"></p></article>
    <article class="phase1-slide" data-panel="3" hidden>${heading('04','A pessoa decide. O portal registra.','Associações automáticas ajudam a investigar; casos ambíguos exigem validação antes da organização.')}<div class="phase1-feature"><span class="phase1-kicker">EXEMPLO ILUSTRATIVO · NÃO SALVA DECISÕES</span><h3>“Empresa Alfa” ↔ “Alfa Serviços”</h3><p>Nome diferente ou CNPJ divergente pode representar filial ou mudança de razão social. É necessário confirmar o vínculo.</p><div class="phase1-tabs">${[['accepted','Aceitar'],['review','Revisar'],['rejected','Recusar']].map(([k,v])=>`<button data-example="${k}" aria-pressed="false">${v}</button>`).join('')}</div><p id="phase1-decision" role="status">Selecione uma decisão para explicar o fluxo.</p></div><p>Vínculo aceito associa registros; não comprova contrato ativo e não concede acesso ao documento.</p>${link('links','Abrir a fila real de vinculações')}</article>
    <article class="phase1-slide" data-panel="4" hidden>${heading('05','O que foi encontrado no acervo?','Explore a distribuição por tema e a cobertura de clientes identificados na base histórica.')}<div class="phase1-tabs"><button data-metric="files" aria-pressed="true">Arquivos por tema</button><button data-metric="clients" aria-pressed="false">Clientes por tema</button></div><div id="phase1-topics" class="phase1-topics"></div><p id="phase1-topic-detail" class="phase1-note" role="status">Clique em um tema para ver seu contexto.</p><details><summary>Método e limites da análise</summary><p>Temas são identificados nos títulos, sem leitura do conteúdo. Um arquivo pode aparecer em mais de um tema; as porcentagens não somam 100%. Clientes por tema usam a base histórica de 205 como denominador. Os 47 identificados vêm da associação das pastas com essa base, por nomes normalizados e aliases documentados; não são uma nova validação de contratos ativos.</p></details>${link('analytics','Abrir o painel documental completo')}</article>
    <article class="phase1-slide" data-panel="5" hidden>${heading('06','Organização testada com aprovação.','O agente identifica arquivos soltos, propõe destinos e executa apenas o plano aprovado. O histórico permite conferir o que mudou.')}<div class="phase1-tabs">${['Identificar','Sugerir','Aprovar','Executar e registrar'].map((v,i)=>`<button data-step="${i}" aria-pressed="${i===0}">${i+1} · ${v}</button>`).join('')}</div><div class="phase1-feature" id="phase1-step"></div><div class="phase1-table-wrap"><table><caption>Dois testes documentados · 29/10/2026 · São Paulo</caption><thead><tr><th>Pasta</th><th>Horário</th><th>Arquivos movidos</th><th>Pastas criadas</th></tr></thead><tbody><tr><td>Softplan</td><td>13:38</td><td>9</td><td>11</td></tr><tr><td>3 Corações</td><td>13:53</td><td>4</td><td>10</td></tr></tbody></table></div><p class="phase1-note">Esse recorte histórico não representa todo o inventário. A estrutura definitiva das pastas ainda precisa de validação. Os controles deste slide são demonstrativos.</p>${link('drive-history','Conferir o histórico real e os links do Drive')}</article>
    <article class="phase1-slide" data-panel="6" hidden>${heading('07','“Onde encontro o kickoff do cliente?”','O agente Documenta Works usa ferramentas de busca sobre o inventário local e devolve nomes, caminhos e links de origem.')}<form id="phase1-search" class="phase1-search"><label>Cliente<input name="client" value="Softplan" maxlength="300" required autocomplete="off"></label><label>Tema<select name="topic"><option value="kickoff">Kickoff</option><option value="assessment">Assessment</option><option value="">Todos os temas</option></select></label><button type="submit">Buscar no inventário →</button></form><p class="phase1-note">Demonstração real do mecanismo de busca, sem chamar o modelo Kiro ou consumir créditos do modelo. Busca por metadados; não abre o conteúdo nem verifica permissões atuais no Drive.</p><div id="phase1-search-results" aria-live="polite"><p>Faça uma busca para demonstrar o fluxo. Também é possível testar “Cervello” ou um nome não localizado.</p></div></article>
    <article class="phase1-slide" data-panel="7" hidden>${heading('08','Uma base concreta para fechar a etapa.','O trabalho técnico torna os dados visíveis e permite demonstrar o que foi investigado, validado e testado.')}<div class="phase1-split"><div><h3>Entregas realizadas</h3><ul><li>Portal local com integrações e visão consolidada.</li><li>Inventário recursivo, metadados e URLs de origem.</li><li>Painel de temas, cobertura e revisão de associações.</li><li>Teste controlado de organização e histórico.</li><li>Agente de localização de documentos no Kiro.</li></ul></div><div><h3>Validações para o fechamento</h3><ul><li>Aceite do inventário e da apresentação.</li><li>Definição final da estrutura de pastas.</li><li>Permissão para validar contratos no TiFlux.</li><li>Consolidar custo observado e projeção de uso.</li></ul><p class="phase1-note">Prazo informado: 09/11. Esta apresentação não marca tarefas como concluídas nem substitui o aceite da Etapa 1.</p></div></div><details><summary>Créditos observados nas demonstrações do Kiro</summary><div class="phase1-table-wrap"><table><thead><tr><th>Execução</th><th>Créditos exibidos</th><th>Tempo</th></tr></thead><tbody><tr><td>Sem agente dedicado · 3 Corações</td><td>1,58</td><td>47 s</td></tr><tr><td>Com agente · Cervello</td><td>0,22</td><td>14 s</td></tr><tr><td>Com agente · nome ambíguo</td><td>0,02</td><td>8 s</td></tr><tr><td>Com agente · após confirmação</td><td>0,00</td><td>4 s</td></tr></tbody></table></div><p>Fonte: capturas fornecidas pelo usuário. O agente restringe ferramentas e direciona a busca local, o que pode reduzir trabalho. São consultas diferentes, sem controle de modelo, contexto ou cache: não demonstram uma economia percentual garantida. “0,00” é o valor exibido, não promessa de uso gratuito.</p></details><p class="phase1-note">RAG com conteúdo, embeddings e infraestrutura em nuvem permanece como proposta de continuidade.</p></article>
    </div><footer class="phase1-controls"><button data-prev>← Anterior</button><span id="phase1-counter" aria-live="polite"></span><button data-next>Próximo →</button></footer><progress id="phase1-progress" max="8" value="1" aria-label="Progresso da apresentação"></progress></div>`;
    root.addEventListener('click', onClick);
    q('#phase1-search').addEventListener('submit', search);
    document.addEventListener('keydown',event=>{
      if(root.hidden || event.altKey || event.ctrlKey || event.metaKey || event.target.closest('input,textarea,select,button,summary,[contenteditable],dialog'))return;
      const next = {ArrowRight:current+1,ArrowLeft:current-1,Home:0,End:7}[event.key];
      if(next!==undefined){event.preventDefault();show(next);}
    });
    source('triskelion'); step(0); show(current);
  }
  function show(i) {
    current=Math.min(7,Math.max(0,i));
    q(".phase1-stage").scrollTop=0;
    root.querySelectorAll('[data-panel]').forEach(p=>p.hidden=Number(p.dataset.panel)!==current);
    root.querySelectorAll('[data-slide]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.slide)===current));
    q('#phase1-counter').textContent=`${current+1} / 8 · ${chapters[current]}`;
    q('#phase1-progress').value=current+1;
    q('[data-prev]').disabled=current===0;q('[data-next]').disabled=current===7;
  }
  function source(key) {
    const [name,title,copy]=sourceCopy[key], s=state.sources[key];
    root.querySelectorAll('[data-source]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.source===key));
    q('#phase1-source').innerHTML=`<span class="phase1-kicker">${name}</span><h3>${title}</h3><p>${copy}</p><div class="phase1-source-number">${s.updatedAt ? number(s.records.length) : '—'} <small>registros na última consulta desta sessão</small></div><p>Estado: ${e(s.status)} · Consulta: ${e(date(s.updatedAt))}</p>${link(key,'Explorar os registros reais')}`;
  }
  function field(key='name') {
    const sample=inventoryData?.example;
    const descriptions={name:'Título utilizado na busca lexical por tema.',path:'Pasta de origem e contexto do cliente.',createdTime:'Criação registrada no Drive; ajuda na organização temporal.',modifiedTime:'Última alteração registrada; não significa versão aprovada.',url:'Link para conferir a fonte no Google Drive.'};
    root.querySelectorAll('[data-field]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.field===key));
    q('#phase1-field').innerHTML=`<h3>${e(sample?.name || 'Aguardando inventário')}</h3><p class="phase1-value">${e(Array.isArray(sample?.[key])? sample[key].join(' / '):sample?.[key] || 'Não disponível')}</p><p>${descriptions[key]}</p>`;
  }
  function topics(metric='files') {
    const a=state.analytics,b=a.baseline;
    q('#phase1-topics').innerHTML=b.temas.map((t,i)=>{const n=metric==='files'?t.totalTema:t.clientesDistintos,d=metric==='files'?b.universoArquivos:a.referenceClients;return `<button data-topic="${i}"><span>${e(t.tema)}</span><meter min="0" max="${d}" value="${n}" aria-label="${e(t.tema)}"></meter><b>${number(n)} · ${pct(n,d)}</b></button>`;}).join('');
    root.querySelectorAll('[data-metric]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.metric===metric));
  }
  function step(i) {
    const copy=[['Encontrar arquivos soltos','A varredura enumera os arquivos da pasta e preserva IDs, nomes e localização para preparar um plano.'],['Propor a estrutura','O organizador sugere destinos usando metadados. A hierarquia de ano e mês não substitui uma classificação por assunto.'],['Validar antes de alterar','O operador revisa os destinos e aprova explicitamente o plano. Vínculo de cliente e plano de movimentação são decisões diferentes.'],['Executar e deixar rastros','A execução aprovada cria pastas e move os arquivos previstos; resultados ficam no histórico local com referência ao Drive.']][i];
    q('#phase1-step').innerHTML=`<h3>${copy[0]}</h3><p>${copy[1]}</p>`;
    root.querySelectorAll('[data-step]').forEach(x=>x.setAttribute('aria-pressed',Number(x.dataset.step)===i));
  }
  async function search(event) {
    event.preventDefault(); const id=++requestId, form=q('#phase1-search'), values=new FormData(form), button=form.querySelector('button');
    button.disabled=true;q('#phase1-search-results').textContent='Consultando o inventário local…';
    try {
      const response=await fetch('/api/documents/search?'+new URLSearchParams(values),{cache:'no-store'}),data=await response.json();
      if(id!==requestId)return;
      if(!response.ok)throw Error(data.error || 'Não foi possível consultar o inventário.');
      const results=data.results || [];
      q('#phase1-search-results').innerHTML=`<p><strong>${data.status==='client_not_found'?'Cliente não localizado':`${data.total || 0} documento(s) encontrado(s)`}</strong>${results.length ? ` · exibindo ${results.length}`:''}</p><ol class="phase1-results">${results.map(r=>`<li>${r.url?`<a href="${e(r.url)}" target="_blank" rel="noopener noreferrer">${e(r.name)} ↗</a>`:e(r.name)}<small>${e((r.path||[]).join(' / '))} · Alteração: ${e(date(r.modifiedTime))}</small></li>`).join('')}</ol><p class="phase1-note">Coleta: ${e(date(data.inventory?.collectedAt))}. Localizado por metadados; conteúdo não aberto. Nomes semelhantes precisam de confirmação e não são associados automaticamente.</p>`;
    } catch(error) {if(id===requestId)q('#phase1-search-results').textContent=error.message;}
    finally {if(id===requestId)button.disabled=false;}
  }
  async function onClick(event) {
    const b=event.target.closest('button');if(!b)return;
    if(b.hasAttribute('data-slide'))show(Number(b.dataset.slide));
    if(b.hasAttribute('data-prev'))show(current-1);
    if(b.hasAttribute('data-next'))show(current+1);
    if(b.dataset.source)source(b.dataset.source);
    if(b.dataset.field)field(b.dataset.field);
    if(b.dataset.metric)topics(b.dataset.metric);
    if(b.hasAttribute('data-step'))step(Number(b.dataset.step));
    if(b.hasAttribute('data-topic')){const t=state.analytics.baseline.temas[Number(b.dataset.topic)];q('#phase1-topic-detail').textContent=`${t.tema}: ${t.totalTema} arquivos no tema; ${t.arquivosEmPastasDeAtivosIdentificados} em pastas de clientes da base histórica (${pct(t.arquivosEmPastasDeAtivosIdentificados,t.totalTema)} do tema). ${t.clientesDistintos} clientes distintos (${pct(t.clientesDistintos,state.analytics.referenceClients)} da base de referência).`;}
    if(b.dataset.example){root.querySelectorAll('[data-example]').forEach(x=>x.setAttribute('aria-pressed',x===b));q('#phase1-decision').textContent={accepted:'Aceitar: confirma a relação entre cadastros após conferência. A organização ainda exige um plano aprovado.',review:'Revisar: mantém a associação pendente enquanto o operador investiga os dados.',rejected:'Recusar: registra que essa sugestão de vínculo não deve ser usada.'}[b.dataset.example]+' Apenas demonstração; nada foi salvo.';}
    if(b.dataset.open)openModule(b.dataset.open);
    if(b.hasAttribute('data-fullscreen')){try{if(document.fullscreenElement)await document.exitFullscreen();else await q('.phase1-deck').requestFullscreen();}catch{q('#phase1-counter').textContent='Tela cheia indisponível neste navegador.';}}
  }
  async function loadInventory() {
    try {
      const r=await fetch('/api/presentation',{cache:'no-store'});if(!r.ok)throw Error(); inventoryData=await r.json();field();
      const coverage=inventoryData.metadataCoverage,total=inventoryData.inventory.files;
      q('#phase1-coverage').innerHTML=[['created','Data de criação'],['modified','Data de alteração'],['urls','URL explícita']].map(([k,label])=>`<p>${label}<strong class="phase1-count">${number(coverage[k])} / ${number(total)}</strong><meter min="0" max="${total||1}" value="${coverage[k]}" aria-label="${label}"></meter></p>`).join('');
    }catch{q('#phase1-inventory-error').textContent='Não foi possível carregar o inventário. Saia e reabra este módulo para tentar novamente.';loaded=false;}
  }
  return {
    mount(nextState,navigate) {
      root=document.querySelector('#phase1-show');state=nextState;openModule=navigate;
      if(!root.firstElementChild)build();
      const a=state.analytics,b=a.baseline;
      q('#phase1-overview').innerHTML=[[number(b.universoArquivos),'arquivos inventariados'],[number(b.inventoryFolders),'pastas percorridas'],[number(b.clientesDistintos),'clientes históricos identificados'],[pct(b.arquivosEmPastasAtivasIdentificadas,b.universoArquivos),'arquivos em pastas identificadas']].map(([n,label])=>`<div><b>${n}</b><span>${label}</span></div>`).join('');
      q('#phase1-origin').textContent=`Coleta: ${date(b.inventoryDate)} · raiz Clientes - Documentação Técnica e subpastas acessíveis. ${number(b.arquivosEmPastasAtivasIdentificadas)} de ${number(b.universoArquivos)} arquivos estão em pastas associadas a ${number(b.clientesDistintos)} clientes da base histórica de ${a.referenceClients} (26/10). A associação não comprova contrato ativo hoje.`;
      source(root.querySelector('[data-source][aria-pressed="true"]')?.dataset.source || 'triskelion');
      topics(root.querySelector('[data-metric][aria-pressed="true"]')?.dataset.metric || 'files');
      if(!loaded){loaded=true;loadInventory();}
    },
    leave(){if(root?.contains(document.fullscreenElement))document.exitFullscreen().catch(()=>{});}
  };
})();
