"use strict";
const $=s=>document.querySelector(s);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const warningText=w=>String(w).replace('Não aprove sem uma análise completa.','Você pode selecionar e aprovar os arquivos encontrados; eles serão revalidados antes de mover.').replace('Validação de destinos não concluída; faça uma nova varredura.','Os destinos dos arquivos selecionados serão verificados antes de qualquer movimento.').replace('As sugestões parciais não podem ser executadas.','As sugestões encontradas podem ser aprovadas após revalidação individual.');
const statuses={review:'Aguardando revisão',executing:'Executando…',completed:'Concluído',partial:'Resultado parcial',error:'Interrompido',rejected:'Sugestões recusadas',interrupted:'Execução interrompida'};
let state=null,busy=false,poll=null,selected=new Set(),planId=null,page=1,query='';
const date=v=>v?new Date(v).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}):'—';
const norm=v=>String(v??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function message(text){$('#message').textContent=text;$('#message').hidden=!text;}
function eligible(){return state?.plan?.moves.filter(m=>!m.blocked)||[];}
function controls(){
 const working=busy||state?.running||state?.scanning;
 $('#scan').disabled=!!working;$('#scan').textContent=state?.scanning?'Vasculhando o Drive…':'Vasculhar arquivos soltos';
 $('#cancel-scan').hidden=!state?.scanning;$('#cancel-scan').disabled=busy;
 const approve=$('#approve');if(approve){approve.disabled=!!working||!selected.size||!$('#consent')?.checked;approve.textContent=`Aprovar e executar ${selected.size} selecionado(s)`;}
 if($('#reject'))$('#reject').disabled=!!working;
 const hint=$('#approval-hint');if(hint)hint.textContent=working?'Aguarde a operação em andamento.':!selected.size?'Marque os arquivos que deseja organizar.':!$('#consent')?.checked?'Marque também a confirmação de revisão para habilitar a aprovação.':'Pronto para revalidar e mover somente os arquivos selecionados.';
 document.body.classList.toggle('busy',!!working);
 const count=$('#selection-count');if(count)count.textContent=`${selected.size} de ${eligible().length} sugestões elegíveis selecionadas`;
 const all=$('#select-all');if(all){all.checked=!!eligible().length&&eligible().every(m=>selected.has(m.id));all.indeterminate=selected.size>0&&!all.checked;all.disabled=!eligible().length||!!working||state?.plan?.status!=='review';}
}
function filtered(){const text=norm(query);return (state?.plan?.moves||[]).filter(m=>!text||norm([m.name,m.originPath,m.targetBaseName,m.path.join(' '),m.reason].join(' ')).includes(text));}
function renderRows(){
 const p=state.plan,rows=filtered(),pages=Math.max(1,Math.ceil(rows.length/50));page=Math.min(page,pages);
 $('#suggestions-body').innerHTML=rows.slice((page-1)*50,page*50).map(m=>`<tr><td><input type="checkbox" data-move="${esc(m.id)}" aria-label="Selecionar ${esc(m.name)}" ${selected.has(m.id)?'checked':''} ${m.blocked||p.status!=='review'?'disabled':''}></td><td><strong>${esc(m.name)}</strong><small>${esc(m.originPath||p.folderName)}</small></td><td>${esc([m.targetBaseName||p.folderName,...m.path].join(' / '))}</td><td><span class="suggestion-label ${m.blocked?'blocked':m.needsReview?'review-needed':''}">${m.blocked?'Bloqueado':m.needsReview?'Conferir associação':'Por tipo e data'}</span><small>${esc(m.reason||'Sugestão por metadados.')}</small></td></tr>`).join('')||'<tr><td colspan="4">Nenhuma sugestão corresponde à busca.</td></tr>';
 $('#suggestion-page').textContent=`Página ${page} de ${pages} · ${rows.length} sugestões`;
 $('#previous').disabled=page<=1;$('#next').disabled=page>=pages;controls();
}
function render(){
 if(!state)return;
 if(state.plan?.id!==planId){planId=state.plan?.id;selected=new Set();page=1;query='';}
 const stats=state.plan?.stats||state.scanProgress||{};
 $('#scan-progress').innerHTML=`<p class="scan-numbers"><strong>${stats.folders||0}</strong> pastas analisadas<br><strong>${stats.files||0}</strong> arquivos inspecionados<br><strong>${stats.suggestions||0}</strong> sugestões encontradas</p>${stats.preservedFolders?`<small>${stats.preservedFolders} pasta(s) já no padrão preservadas, sem varrer seu conteúdo.</small>`:''}${state.loadedAt?`<small>Última varredura: ${esc(date(state.loadedAt))}</small>`:''}`;
 $('#connection').textContent=state.scanning?'Varredura em andamento':state.plan?(state.plan.status!=='review'?(statuses[state.plan.status]||state.plan.status):state.plan.complete?'Varredura concluída':'Varredura parcial · aprovação individual disponível'):'Aguardando varredura';$('#connection').classList.toggle('connected',!!state.plan?.complete);
 const p=state.plan;$('#empty').hidden=!!p;$('#plan').hidden=!p;$('#plan-status').textContent=p?(!p.complete&&p.kind==='discovery'&&p.status==='review'?'Varredura parcial':statuses[p.status]||p.status):state.scanning?'Vasculhando…':'Nenhuma varredura';
 document.querySelectorAll('.steps li').forEach(el=>el.classList.remove('active'));
 $(p?(p.status==='review'?'#step-review':'#step-execute'):'#step-select').classList.add('active');
 if(p){const r=p.result;$('#plan').innerHTML=`<h3 class="plan-folder">${esc(p.folderName)}</h3><p class="plan-meta">${p.moves.length} sugestão(ões) · ${esc(date(p.createdAt))}</p>${p.warnings.map(w=>`<p class="warning">${esc(warningText(w))}</p>`).join('')}<label for="suggestion-search" class="search-label">Buscar arquivo, origem, destino ou motivo</label><input id="suggestion-search" name="suggestion-search" type="search" autocomplete="off" placeholder="Nome de arquivo ou pasta…" value="${esc(query)}"><div class="selection-toolbar"><label><input type="checkbox" id="select-all"> Selecionar todas as sugestões elegíveis</label><span id="selection-count"></span></div><div class="plan-table" tabindex="0" aria-label="Sugestões com arquivo, origem, destino e motivo"><table><thead><tr><th scope="col">Aprovar</th><th scope="col">Arquivo e local atual</th><th scope="col">Destino sugerido</th><th scope="col">Motivo</th></tr></thead><tbody id="suggestions-body"></tbody></table></div><div class="suggestion-pagination"><span id="suggestion-page"></span><button id="previous" class="secondary" aria-label="Página anterior">←</button><button id="next" class="secondary" aria-label="Próxima página">→</button></div>${p.status==='review'?`<label class="confirm"><input id="consent" type="checkbox">Revisei as sugestões selecionadas e autorizo criar os destinos e mover somente esses arquivos.</label><div class="actions"><button id="approve" class="primary" disabled>Aprovar selecionados</button><button id="reject" class="danger">Recusar todas as sugestões</button></div><p class="muted" id="approval-hint" role="status"></p><p class="muted">Sugestões não selecionadas permanecem no local atual. Antes de qualquer movimento, os arquivos selecionados, suas origens e os destinos serão revalidados no Drive.</p>`:`<p class="result ${p.status==='partial'||p.status==='error'?'partial':''}" role="status">${p.status==='executing'?'Executando somente as sugestões aprovadas…':p.status==='rejected'?'Sugestões recusadas. Nenhuma alteração foi executada.':`${esc(statuses[p.status]||p.status)} · ${r?.moved?.length||0} arquivo(s) movido(s), ${r?.created?.length||0} pasta(s) criada(s).`}</p>${r?.error?`<p class="warning">${esc(r.error)}</p>`:''}${p.auditError?`<p class="warning">${esc(p.auditError)}</p>`:''}<button class="secondary" data-download="${p.id}">Baixar sugestões e resultado</button>${["completed","partial","error"].includes(p.status)&&p.moves.some(m=>!(p.result?.moved||[]).some(done=>done.id===m.id))?'<button class="secondary" id="continue-review">Revisar sugestões restantes</button>':''}`}`;renderRows();}
 $('#history-count').textContent=`${state.history.length} execuções`;
 $('#history-list').innerHTML=state.history.map(h=>`<details class="history-item"><summary>${esc(h.folderName)} · ${esc(statuses[h.status]||h.status)} · ${esc(date(h.createdAt))}</summary><p>${h.folderId?`<a href="https://drive.google.com/drive/folders/${encodeURIComponent(h.folderId)}" target="_blank" rel="noopener noreferrer">Abrir ${esc(h.folderName||"pasta")} no Google Drive</a>`:"Pasta não identificada"}</p><p class="muted">Execução: ${esc(h.id)}</p><p>${h.result?.moved?.length||0} movimento(s) · ${h.result?.created?.length||0} pasta(s) criada(s).</p>${h.result?.error?`<p>${esc(h.result.error)}</p>`:''}<button class="secondary" data-download="${esc(h.id)}">Baixar resultado</button></details>`).join('')||'<p class="muted">Nenhuma execução registrada nesta versão.</p>';
 if(state.scanError)message(state.scanError);else if(state.warnings.length)message(state.warnings.join(' '));controls();
}
async function loadState(){const r=await fetch('/api/state',{cache:'no-store'});if(!r.ok)throw Error('Servidor local indisponível.');state=await r.json();render();}
async function action(path,data={}){
 if(busy)return;busy=true;controls();message('');
 try{const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const result=await response.json();if(!response.ok)throw Error(result.error||'A operação não foi concluída.');state=result;render();if(state.running||state.scanning)schedule();}
 catch(error){message(error.message||'Não foi possível conectar. Confira o servidor local.');}
 finally{busy=false;controls();}
}
function schedule(){clearTimeout(poll);poll=setTimeout(async()=>{try{await loadState();}catch{message('Conexão interrompida. Recarregue a página para consultar o resultado.');}if(state?.running||state?.scanning)schedule();},1200);}
$('#scan').addEventListener('click',()=>action('/api/scan'));
$('#cancel-scan').addEventListener('click',()=>action('/api/scan/cancel'));
$('#plan').addEventListener('input',event=>{if(event.target.id==='suggestion-search'){query=event.target.value;page=1;renderRows();}});
$('#plan').addEventListener('change',event=>{
 if(event.target.matches('[data-move]')){if(event.target.checked)selected.add(event.target.dataset.move);else selected.delete(event.target.dataset.move);if($('#consent'))$('#consent').checked=false;}
 if(event.target.id==='select-all'){selected=event.target.checked?new Set(eligible().map(m=>m.id)):new Set();if($('#consent'))$('#consent').checked=false;renderRows();}
 controls();
});
document.addEventListener('click',event=>{
 if(event.target.closest('#approve'))action('/api/execute',{planId:state.plan.id,confirmed:$('#consent').checked,selectedIds:[...selected]});
 if(event.target.closest('#reject'))action('/api/reject',{planId:state.plan.id});
 if(event.target.closest('#continue-review'))action('/api/continue',{planId:state.plan.id});
 if(event.target.closest('#previous')){page--;renderRows();}
 if(event.target.closest('#next')){page++;renderRows();}
 const download=event.target.closest('[data-download]');if(!download)return;
 const p=state.plan?.id===download.dataset.download?state.plan:state.history.find(h=>h.id===download.dataset.download);if(!p)return;
 const url=URL.createObjectURL(new Blob([JSON.stringify(p,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`organizacao-${p.id}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
loadState().then(()=>{if(state.running||state.scanning)schedule();}).catch(()=>message('Não foi possível acessar o organizador. Verifique se o servidor local está em execução.'));
