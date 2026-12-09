"""Build a self-contained evidence-led companion deck; preserve the original."""
from pathlib import Path
import base64
import html
import json
import re
from slides_metadados_rag import add_future_slides, CSS as FUTURE_CSS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/apresentacao-status-documenta-works.html"
TARGET = ROOT / "docs/apresentacao-entregas-david.html"
original = SOURCE.read_text()
css = re.search(r"<style>(.*?)</style>", original, re.S).group(1)
sections = re.findall(r'<section class="slide".*?</section>', original, re.S)
assert len(sections) == 13, "Confira a estrutura da apresentação-base antes de regenerar."


def image(name):
    return "data:image/png;base64," + base64.b64encode((ROOT / "docs/assets-status" / (name + ".png")).read_bytes()).decode()


def portal(module, text):
    return f'<a class="action" href="http://localhost:8886/?module={module}" target="_blank" rel="noopener noreferrer">{text} ↗</a>'


slides = []


def add(content, source):
    slides.append(f'<section class="slide"><div class="content">{content}</div><footer><span>Documenta Works · David</span><span>{source}</span></footer></section>')


def reuse(number):
    slides.append(sections[number - 1])


add('''<div class="intro"><div><h1>O trabalho por trás<br><em>dos números.</em></h1><p class="lead">Documenta Works — entregas técnicas e demonstração.</p><div class="intro-purpose"><strong>Apresentado por David</strong><p>Integrações, inventário, portal de validação e um protótipo de busca para demonstrar o uso dos dados.</p></div><p class="small">Complemento ao status da Fase 1 · 04/11/2026<br>Dados documentais da coleta de 03/11.</p></div><div class="intro-visual"><img class="capture" src="'''+image('analytics')+'''" alt="Tela real do painel documental criado no projeto local"><p class="image-label">Uma aplicação em funcionamento para conferir as informações.</p></div></div>''', 'Fonte: projeto local, inventário e capturas de 03/11 · Fase 1 com prazo informado de 09/11')

add('''<h2>O que implementei neste trabalho.</h2><p class="lead">Cada entrega resolve uma parte do levantamento e deixa evidências verificáveis.</p><table class="deliveries"><thead><tr><th>Entrega técnica</th><th>O que foi realizado</th><th>Utilidade para o projeto</th></tr></thead><tbody><tr><td>Integração das fontes</td><td>Consultas Triskelion, TiFlux e Drive, com identificação da origem e dos limites.</td><td>Comparar os cadastros e encontrar divergências.</td></tr><tr><td>Inventário recursivo</td><td>Coleta por arquivo, com ID, caminho, tipo, criação, modificação e link.</td><td>Conhecer o acervo e abrir o documento original.</td></tr><tr><td>Portal de validação</td><td>Módulos por fonte, consolidado, revisão de vínculos e painel documental.</td><td>Conferir e decidir sobre os dados coletados.</td></tr><tr><td>Organização com aprovação</td><td>Sugestões de destino, seleção humana e histórico das execuções.</td><td>Testar a organização com rastreabilidade.</td></tr><tr><td>Agente de demonstração</td><td>Busca por cliente/tema no Kiro, com links, datas e confirmação de nomes.</td><td>Demonstrar como o inventário pode facilitar a consulta.</td></tr></tbody></table>''', 'Fontes: código, relatórios e manuais locais · agente apresentado como apoio adicional de demonstração')

add('''<h2>Como construí o caminho até os dados.</h2><p class="lead">A coleta, o tratamento e a interface têm funções diferentes no projeto.</p><div class="architecture"><div><span class="step">1</span><h3>Consultar fontes</h3><p>Triskelion e TiFlux via API.<br>Drive via API com OAuth local e paginação.</p></div><span class="connector">→</span><div><span class="step">2</span><h3>Preservar origem</h3><p>IDs, nomes, CNPJs cadastrais e pastas de origem, sem apagar divergências.</p></div><span class="connector">→</span><div><span class="step">3</span><h3>Tratar vínculos</h3><p>Nomes normalizados, aliases documentados e casos ambíguos para revisão.</p></div><span class="connector">→</span><div><span class="step">4</span><h3>Expor evidências</h3><p>Inventário, indicadores, decisões e histórico no portal local.</p></div></div><div class="split-notes"><div><h3>O que foi automatizado</h3><p>Coleta, travessia das pastas, padronização dos registros, cálculos e busca nos metadados.</p></div><div><h3>O que depende de decisão humana</h3><p>Confirmar identidades ambíguas, aprovar organização e validar critérios de negócio e entrega.</p></div></div><div class="line-note">Atualizar APIs renova cadastros. A varredura recursiva dos documentos é uma rotina separada, executada sob demanda.</div>''', 'Fontes: client_sources.py · scan_inventory.py · link_decisions.py · dashboard.py')

reuse(3)
reuse(5)
reuse(6)
reuse(7)

add('''<h2>O agente demonstra uma utilidade do inventário.</h2><p class="lead">Pergunta → busca por cliente e tema → links com pasta, data e fonte.</p><div class="agent-demo"><div><div class="tabs" role="tablist" aria-label="Exemplos reais do agente"><button role="tab" aria-selected="true" data-agent-shot="kiro-agent-cervello">Busca: Cervello</button><button role="tab" aria-selected="false" data-agent-shot="kiro-agent-escudo">Nome ambíguo: Escudo</button></div><img class="capture" id="agent-capture" src="'''+image('kiro-agent-cervello')+'''" alt="Captura fornecida pelo solicitante: busca por kickoff de Cervello no agente Kiro"><p class="small" id="agent-caption">Cervello: oito correspondências; cinco exibidas com links, pastas e datas. Teste executado pelo solicitante.</p></div><div><h3>O que foi construído</h3><p>Perfil dedicado no Kiro e MCP local com três ferramentas de leitura. O código filtra os registros e limita os resultados enviados ao modelo.</p><h3>Controle de identidade</h3><p>No teste Escudo, o agente pediu confirmação antes de usar a pasta sugerida. A captura registra a decisão do usuário.</p><h3>Limite desta demonstração</h3><p>Busca de metadados do snapshot. Conteúdo dos documentos e contratos não foram verificados.</p>'''+portal('analytics', 'Mostrar o portal')+'''</div></div>''', 'Fontes: config/kiro · document_search.py · ferramentas MCP · capturas17/18 fornecidas pelo solicitante')

reuse(12)

add('''<h2>Entregas demonstráveis e decisões para fechar.</h2><div class="closing-grid"><div><h3>Construído e demonstrado</h3><ul><li>Portal local criado na primeira semana para alinhar e validar dados.</li><li>Inventário de 1.500 arquivos em 641 pastas; datas e links completos.</li><li>Indicadores calculados, com fonte e limitações explícitas.</li><li>Fluxo de revisão e testes de organização com histórico.</li><li>Agente de consulta por metadados e consumo pontual documentado.</li></ul></div><div><h3>Para validar com o responsável</h3><ul><li>Conciliação da unidade de contagem por empresa e critérios de atividade.</li><li>Indicadores finais e tratamento dos casos não encontrados.</li><li>Local de entrega compartilhada e apresentação/aceite final.</li><li>Custo acumulado e projeção, além dos testes pontuais.</li></ul></div></div><div class="closing"><p>Os números têm um processo de coleta e validação por trás.<br><b>O protótipo mostra como os dados podem ser utilizados.</b></p>'''+portal('analytics','Abrir demonstração local')+'''</div><p class="small final-limit">A Fase 1 permanece centrada no mapeamento. RAG de conteúdo e arquitetura definitiva seguem como propostas de continuidade.</p>''', 'Fontes: entregas locais e registros de tarefas de 03/11 · outras raízes adiadas pelo solicitante para depois da Fase 2')

add_future_slides(add)

css += FUTURE_CSS
css += '''
/* === COMPLEMENTO TÉCNICO === */
.deliveries{width:100%;border-collapse:collapse}.deliveries th{font-size:22px}.deliveries td{font-size:26px;line-height:1.42;padding:24px 17px}.deliveries td:first-child{font-weight:700;color:var(--accent);width:24%}.deliveries td:nth-child(2){width:43%}
.agent-demo{display:grid;grid-template-columns:1.6fr 1fr;gap:52px}.agent-demo .capture{width:1040px;height:510px;object-fit:contain;background:#02050a;margin-bottom:20px}.agent-demo h3{font-size:29px;margin:18px 0 12px}.agent-demo p{font-size:26px;line-height:1.45}.agent-demo .small{font-size:23px}.agent-demo .action{margin-top:22px}.closing-grid{display:grid;grid-template-columns:1.1fr 1fr;gap:80px;margin:55px 0 35px}.closing-grid ul{margin:0;padding-left:30px}.closing-grid li{font-size:29px;line-height:1.45;color:var(--muted);margin:20px 0}.closing-grid li::marker{color:var(--accent)}.final-limit{margin-top:22px}.intro-visual .capture{object-fit:contain}.deck-controls{white-space:nowrap}
'''

captures = {key:image(key) for key in ['analytics','links','execution-summary','kiro-agent-cervello','kiro-agent-escudo']}
js = '''
const stage=document.getElementById('deckStage'),slides=[...document.querySelectorAll('.slide')];let current=0;
function fit(){const s=Math.min(innerWidth/1920,innerHeight/1080);stage.style.transform=`translate(${(innerWidth-1920*s)/2}px,${(innerHeight-1080*s)/2}px) scale(${s})`;}
function go(i){current=Math.max(0,Math.min(slides.length-1,i));slides.forEach((el,n)=>{el.classList.toggle('active',n===current);el.inert=n!==current;el.setAttribute('aria-hidden',n!==current)});document.getElementById('position').textContent=`${current+1} / ${slides.length}`;document.getElementById('prev').disabled=current===0;document.getElementById('next').disabled=current===slides.length-1;history.replaceState(null,'',`#${current+1}`);}
document.getElementById('prev').onclick=()=>go(current-1);document.getElementById('next').onclick=()=>go(current+1);addEventListener('resize',fit);addEventListener('keydown',e=>{if(e.target.closest('dialog'))return;if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();go(current+1)}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(current-1)}if(e.key==='Home')go(0);if(e.key==='End')go(slides.length-1);if(e.key.toLowerCase()==='f')document.getElementById('fullscreen').click();});
document.getElementById('fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{document.getElementById('source-dialog').showModal()}};
let touch;stage.addEventListener('touchstart',e=>touch=e.changedTouches[0].clientX,{passive:true});stage.addEventListener('touchend',e=>{if(e.target.closest('a,button'))return;const d=e.changedTouches[0].clientX-touch;if(Math.abs(d)>55)go(current+(d<0?1:-1));},{passive:true});
const captures=CAPTURES;
const captions={analytics:'Painel documental real; valores e datas preservados da captura de 03/11.',links:'Filtro A revisar sem itens nesta captura; isso não atualiza o mapa histórico das associações.','execution-summary':'Duas execuções registradas em29/10: Softplan e3Corações.'};
document.querySelectorAll('[data-shot]').forEach(button=>button.onclick=()=>{document.querySelectorAll('[data-shot]').forEach(b=>b.setAttribute('aria-selected',b===button));document.getElementById('demo-image').src=captures[button.dataset.shot];document.getElementById('capture-caption').textContent=captions[button.dataset.shot];});
document.querySelectorAll('[data-agent-shot]').forEach(button=>button.onclick=()=>{document.querySelectorAll('[data-agent-shot]').forEach(b=>b.setAttribute('aria-selected',b===button));document.getElementById('agent-capture').src=captures[button.dataset.agentShot];document.getElementById('agent-caption').textContent=button.dataset.agentShot==='kiro-agent-cervello'?'Cervello: oito correspondências; cinco exibidas com links, pastas e datas. Teste executado pelo solicitante.':'Escudo: candidato confirmado pelo usuário antes de buscar. A confirmação foi usada apenas naquela consulta.';document.getElementById('agent-capture').alt=document.getElementById('agent-caption').textContent;});
document.getElementById('sources').onclick=()=>document.getElementById('source-dialog').showModal();document.getElementById('close').onclick=()=>document.getElementById('source-dialog').close();document.getElementById('to-deliveries').onclick=()=>go(0);document.getElementById('to-future').onclick=()=>go(10);fit();go((Number(location.hash.slice(1))||1)-1);
'''.replace('CAPTURES',json.dumps(captures,ensure_ascii=False))

dialog='''<dialog id="source-dialog"><h3>Fontes e demonstração</h3><p>Setas ou espaço para navegar; F para tela cheia. As capturas estão incorporadas e funcionam offline. Botões localhost exigem o portal ativo nesta máquina.</p><p style="margin-top:20px">Dados: inventory_latest.json de03/11/2026 às14:02−03; analytics_panel.py e referência histórica205 de26/10. Journals de organização29/10. Capturas de consultas Kiro fornecidas pelo solicitante. Não houve nova leitura de conteúdo, API, contrato ou modelo para produzir esta apresentação.</p><p style="margin-top:20px">Relação por pasta não confirma contrato atual. Valores de créditos são medições de interface em testes diferentes. A causa da diferença de consumo não foi isolada. O perfil194 do painel não foi usado como denominador documental sem conciliação.</p><button id="close" class="action" style="margin-top:20px">Fechar</button></dialog>'''
dialog=dialog.replace('<button id="close"', '<p style="margin-top:20px">A partir do slide11: proposta futura sobre pastas, metadados e busca híbrida, baseada em texto fornecido pelo solicitante. Exemplos fictícios, notas qualitativas e referências verificáveis no último slide. Nenhuma extração de conteúdo ou infraestrutura foi implantada.</p><button id="close"')
document='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Documenta Works — Entregas técnicas e continuidade · David</title><style>'+css+'</style></head><body><div class="deck-viewport"><main class="deck-stage" id="deckStage">'+''.join(slides)+'</main></div><nav class="deck-controls" aria-label="Controles da apresentação"><button id="prev" aria-label="Slide anterior">←</button><span id="position" aria-live="polite"></span><button id="next" aria-label="Próximo slide">→</button><button id="to-deliveries" class="section-nav">Entregas</button><button id="to-future" class="section-nav">Continuidade</button><button id="fullscreen">Tela cheia</button><button id="sources">Fontes / ajuda</button></nav>'+dialog+'<script>'+js+'</script></body></html>'
TARGET.write_text(document)
print(json.dumps({'html':str(TARGET),'slides':len(slides),'bytes':TARGET.stat().st_size},ensure_ascii=False))
