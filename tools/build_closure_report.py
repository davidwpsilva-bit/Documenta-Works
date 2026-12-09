"""Consolidate read-only evidence: volumes, operations, names, scope and themes."""
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import json,re,unicodedata,statistics,math,hashlib,zipfile
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.utils import get_column_letter
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/'src/smart_folder/panel_data';OUT=ROOT/'reports/fechamento-2026-11-04'
def read(p):return json.loads(p.read_text())
def norm(v):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFD',str(v).lower()).encode('ascii','ignore').decode())
def text(v):return re.sub('[^a-z0-9]+',' ',unicodedata.normalize('NFD',v.lower()).encode('ascii','ignore').decode())
def join(v):return ' | '.join(sorted(set(str(x) for x in v if x is not None and str(x))))
def url(i,folder=False):return 'https://drive.google.com/'+('drive/folders/' if folder else 'file/d/')+i+('' if folder else '/view')
def pt(v,d=3):return f'{v:,.{d}f}'.replace(',','X').replace('.',',').replace('X','.')
inv=read(DATA/'inventory_latest.json');volume=read(OUT/'volumetria-coleta.json');audit=read(OUT/'auditoria-movimentos.json');names=read(OUT/'conferencia-nomes.json');scope=read(OUT/'triskelion-escopo-suporte.json');permission=read(OUT/'tiflux-contratos-permissao.json');mapping=read(DATA/'folder_associations.json');base=read(DATA/'base.json');snap=read(ROOT/'reports/insumos-planilhas-2026-11-04.json');sources=snap['sources'];tr=sources['triskelion']['records'];bm={norm(n):n for n in base};rules=read(DATA/'topicos_documentacao_tecnica_2026-10-30.json')['temas'];current=read(OUT/'reconciliacao-decisoes-atuais.json');folderrow={f['id']:r for r in current['rows'] for f in r['gdrive']}
# The previous export is immutable evidence of the title-only method.
old=load_workbook(ROOT/'reports/planilhas-yasmin-2026-11-04/01_clientes_documentos_indicadores.xlsx',read_only=True,data_only=True)
formatmap={r[0]:r[2] for r in list(old['Inventário completo'].values)[1:]};old.close()
# Enrich explicit variants with same-full-CNPJ identity, preserving distinct source records.
for case in names['cases']:
 confirmed={r['id']:r for r in case['confirmedRecords']};docs={r['cnpj'] for r in confirmed.values() if r.get('cnpj')}
 for r in tr:
  if r.get('cnpj') in docs:confirmed[r['id']]=r
 if len(confirmed)>len(case['confirmedRecords']):case['evidence'].append('Cadastros adicionais com mesmo CNPJ completo; nomes/IDs preservados')
 case['confirmedRecords']=list(confirmed.values());case['baseMatches']=sorted({bm[norm(r['name'])] for r in confirmed.values() if norm(r['name']) in bm})
 if not confirmed and case.get('folderId') and folderrow.get(case['folderId'],{}).get('manualAccepted'):
  case['status']='Vínculo humano com TiFlux; sem identificação na base Triskelion'
# Additional exact identity chains: legal-form suffixes and punctuation/token-order variants.
def business_name(value):
 parts=text(value).split()
 while parts and parts[-1] in {'ltda','eireli','me','epp'}:parts.pop()
 return ''.join(parts)
for case in names['cases']:
 if not case.get('folderId') or case['baseMatches']:continue
 tfhits=[r for r in sources['tiflux']['records'] if business_name(case['input']) in {business_name(r['name']),business_name(r.get('social',''))}]
 permutation=[r for r in tr if len(text(case['input']).split())>=2 and sorted(text(case['input']).split())==sorted(text(r['name']).split())]
 refs={v for r in permutation for v in r.get('tifluxIds',[])}
 linked=[r for r in sources['tiflux']['records'] if r['id'] in refs]
 docs={r['cnpj'] for r in tfhits+linked if r.get('cnpj')}
 if len(docs)!=1:continue
 records=[r for r in tr if r.get('cnpj') in docs]
 matched=sorted({bm[norm(r['name'])] for r in records if norm(r['name']) in bm})
 if not matched:continue
 confirmed={r['id']:r for r in case['confirmedRecords']+records+permutation}
 case['confirmedRecords']=list(confirmed.values());case['baseMatches']=matched
 case['status']='Correspondência cadastral confirmada por razão social/variante exata e CNPJ TiFlux'
 if tfhits:case['evidence'].append('Razão social/nome TiFlux igual após remover SOMENTE sufixos legais LTDA/EIRELI/ME/EPP; CNPJ completo único coincide com Triskelion da base')
 if linked:case['evidence'].append('Mesmos termos do nome em ordem diferente; ID TiFlux explicitamente referenciado pelo Triskelion; CNPJ completo TiFlux coincide com cadastro da base')
 case['tifluxExact']=tfhits+linked
case_by_folder={c['folderId']:c for c in names['cases'] if c.get('folderId')}
basegroups={}
for n in base:
 records=[r for r in tr if norm(n) in {norm(r['name']),*(norm(v) for v in r.get('aliases',[]))}];roots={r['cnpj'][:8] for r in records if r.get('cnpj')};basegroups[n]='cnpj-raiz:'+next(iter(roots)) if len(roots)==1 else 'base:'+norm(n)
metadata_sizes=[int(x['metadata']['size']) for x in volume['items'].values() if x.get('metadata',{}).get('mimeType')=='application/vnd.google-apps.spreadsheet' and x['metadata'].get('size') is not None]
missing_estimate=int(statistics.median(metadata_sizes));known_total=0;estimated_total=0;missing_ids=[];files=[];old_ids=set();old_names=set();new_ids=set();new_names=set();old_groups=set();new_groups=set();old_unknown=[];improved=[];new_unknown=[]
for f in inv['files']:
 item=volume['items'][f['id']];meta=item['metadata'];size=int(meta['size']) if meta.get('size') is not None else None
 if size is not None:known_total+=size
 else:missing_ids.append(f['id'])
 estimate=size if size is not None else missing_estimate;estimated_total+=estimate
 folder=f.get('clientFolder') or {};a=mapping.get(folder.get('id'),{});historical=[]
 if a.get('confirmed'):historical=[bm[norm(n)] for n in (a.get('name') or '').split(';') if norm(n) in bm]
 elif norm(folder.get('name','')) in bm:historical=[bm[norm(folder['name'])]]
 operational=sorted(set(historical+case_by_folder.get(folder.get('id'),{}).get('baseMatches',[])))
 tt=[r['tema'] for r in rules if re.search(r['regra'],text(f['name']))]
 parts=[v for v in f.get('path',[]) if norm(v)!=norm(folder.get('name',''))];tp=[] if tt else [r['tema'] for r in rules if re.search(r['regra'],text(' / '.join(parts)))]
 tags=tt or tp
 record={**f,'size':size,'sizeEstimated':estimate,'sizeBasis':'Drive API size' if size is not None else 'Mediana dos 121 Google Sheets com size (estimativa, não medição)','format':formatmap[f['id']],'historicalNames':historical,'operationalNames':operational,'titleThemes':tt,'pathThemes':tp,'themes':tags,'themeBasis':'Título' if tt else ('Inferido da subpasta; conteúdo não lido' if tp else 'Sem tema identificado'),'pdfBytes':item.get('bytes') if item.get('method')=='export_pdf_census' else None,'versionChanged':str(meta.get('version'))!=str(f.get('version'))};files.append(record)
 if historical:
  old_ids.add(f['id']);old_names.update(historical);old_groups.update(basegroups[n] for n in historical)
  if not tt:old_unknown.append(record)
  if not tt and tp:improved.append(record)
  if not tags:new_unknown.append(record)
 if operational:new_ids.add(f['id']);new_names.update(operational);new_groups.update(basegroups[n] for n in operational)
assert len(files)==1500 and len(old_ids)==558 and len(old_names)==49
assert len(old_unknown)==190 and len(improved)==39 and len(new_unknown)==151
print('Conferência adicional:',len(new_names),len(new_groups),len(new_ids),sorted(new_names-old_names),flush=True)
assert len(new_names)==56 and len(new_groups)==55 and len(new_ids)==609
assert len(missing_ids)==1 and len(metadata_sizes)==121
assert not any(f.get('clientFolder') is None and f['operationalNames'] for f in files), 'Loose files must never inherit no-folder meeting examples'
# PDF estimate: independent deterministic sample of 30 per MIME, using all-population N*sample mean.
pdfstats=[]
for mime,ids in volume['sampling']['sampleIds'].items():
 values=[volume['items'][i]['bytes'] for i in ids];population=sum(f['mimeType']==mime for f in files);mean=statistics.mean(values);sd=statistics.stdev(values);se=population*sd/math.sqrt(len(values))*math.sqrt((population-len(values))/(population-1));margin=2.04523*se
 pdfstats.append({'mime':mime,'population':population,'sample':len(values),'mean':mean,'sd':sd,'estimate':population*mean,'se':se,'lowerApprox95':max(0,population*mean-margin),'upperApprox95':population*mean+margin})
common_total=sum(f['size'] for f in files if not f['mimeType'].startswith('application/vnd.google-apps.'))
forms_total=sum(f['size'] for f in files if f['mimeType']=='application/vnd.google-apps.form')
portable_total=common_total+forms_total+sum(s['estimate'] for s in pdfstats)
portable_se=math.sqrt(sum(s['se']**2 for s in pdfstats));portable_margin=2.04523*portable_se
metrics={'inventoryFiles':1500,'metadataSizesMeasured':1499,'metadataBytesMeasured':known_total,'missingSizeIds':missing_ids,'missingSheetSizeEstimatedByMedian':missing_estimate,'metadataBytesEstimatedTotal':estimated_total,'metadataGBDecimalEstimatedTotal':estimated_total/1e9,'metadataGiBEstimatedTotal':estimated_total/(1024**3),'pdfScenarioBytesEstimated':portable_total,'pdfScenarioGBDecimalEstimated':portable_total/1e9,'pdfScenarioApprox95GB':[max(0,portable_total-portable_margin)/1e9,(portable_total+portable_margin)/1e9],'pdfPopulation':603,'randomPdfSample':90,'historicalFiles':558,'titleOnlyUnclassified':190,'resolvedByPath':39,'remainingUnclassified':151,'operationalFilesAfterEvidenceReview':len(new_ids),'operationalBaseEntries':len(new_names),'operationalGroups':len(new_groups),'historicalReviewCases':20,'historicalReviewWithBaseEvidence':sum(bool(c['baseMatches']) for c in names['cases'] if c.get('folderId')),'additionalBaseEntries':sorted(new_names-old_names),'executedMovements':13,'createdFolders':21,'currentPermittedReturns':sum(m['returnLocationUnchanged'] and m['capabilitiesPermitReturn'] for r in audit['runs'] for m in r['executedMoves']),'changedVersionsSinceInventory':sum(f['versionChanged'] for f in files)}
(OUT/'resumo-validado.json').write_text(json.dumps({'metrics':metrics,'pdfStats':pdfstats,'nameCases':names['cases']},ensure_ascii=False,indent=2))
class Book:
 def __init__(self):self.w=Workbook();self.w.remove(self.w.active);self.num=0
 def add(self,name,headers,rows):
  ws=self.w.create_sheet(name);ws.append(headers)
  for row in rows:
   ws.append(list(row))
   for c in ws[ws.max_row]:
    if isinstance(c.value,str):c.data_type='s'
    c.alignment=Alignment(wrap_text=True,vertical='top')
    if isinstance(c.value,str) and c.value.startswith(('https://drive.google.com/','https://docs.google.com/','https://kiro.dev/','https://developers.google.com/')) and ' | ' not in c.value:c.hyperlink=c.value;c.font=Font(color='2563EB',underline='single')
    if isinstance(c.value,float):c.number_format='0.000000'
  for c in ws[1]:c.fill=PatternFill('solid',fgColor='10213A');c.font=Font(bold=True,color='FFFFFF');c.alignment=Alignment(wrap_text=True)
  ws.row_dimensions[1].height=36;ws.freeze_panes='B2';ws.sheet_view.showGridLines=False
  for j,h in enumerate(headers,1):ws.column_dimensions[get_column_letter(j)].width=min(60,max(20,len(h)*.95))
  if len(headers)==2:ws.column_dimensions['A'].width=45;ws.column_dimensions['B'].width=115
  if ws.max_row>1:
   self.num+=1;t=Table(displayName='Dados'+str(self.num),ref=f'A1:{get_column_letter(len(headers))}{ws.max_row}');t.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True);ws.add_table(t)
  return ws
 def save(self,name):
  p=OUT/name;self.w.save(p);w=load_workbook(p,read_only=True,data_only=False)
  for ws in w:
   for row in ws:
    for c in row:assert c.data_type!='f'
  print(name,[(s.title,s.max_row-1) for s in w]);w.close();return p

b=Book();b.add('LEIA-ME',['Item','Explicação'],[
 ['Geração',datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat()],['Coleta documental',inv['collectedAt']],['Tamanhos medidos em',volume['updatedAt']],['Tamanho Drive para 1500 (estimado)',f'{estimated_total} bytes = {pt(estimated_total/1e9,6)} GB decimais; 1499 sizes exatos + 1 estimativa por mediana de 121 Sheets'],['Tamanho medido sem estimativa',f'{known_total} bytes de 1499 arquivos; um Sheets sem size'],['Unidades','GB = 1.000.000.000 bytes. GiB = 1.073.741.824 bytes.'],['Exportação PDF','Alternativa para dimensionar conteúdo exportado, diferente do tamanho nativo do Drive. 30 PDFs amostrados por tipo: Docs, Slides e Sheets.'],['Seleção da amostra',volume['sampling']['method']+'; salt='+volume['sampling']['salt']],['Fórmula PDF','Para cada MIME: N × média(bytes PDF dos 30 IDs). Somar arquivos comuns originais e 2 Forms no tamanho Drive; Forms não foram exportados.'],['Intervalo PDF','Aproximação de 95%, t=2,04523 (29 graus de liberdade), variância amostral e correção por população finita; soma de erros por MIME em quadratura. Não é garantia, nem mede imagens externas/respostas Forms.'],['Exportações adicionais','337 PDFs foram medidos ao todo, incluindo 90 da amostra. Somente a amostra aleatória entra na média projetada, evitando viés da ordem de coleta. Conteúdo contado e descartado, sem salvar PDFs.'],['Sem tema','Comparação no mesmo conjunto histórico de 558 arquivos: título 190 sem tema; título ou subpasta 151 sem tema.'],['Inferência temática','Para arquivos sem tema no título, aplica as mesmas expressões lexicais apenas às subpastas, excluindo nome da pasta do cliente; preserva a origem da inferência. Não comprova conteúdo.'],['Associações atuais','609 arquivos em pastas de 56 entradas da base, 55 grupos operacionais, após usar evidências cadastrais e decisões humanas preexistentes para nove pastas. Não é nova validação de contratos.'],['Escopo de 47','47 eram chaves históricas; a chave Escudo representa três nomes e dois grupos. Não somar 47+8 como se fossem empresas únicas.'],['Mudança temporal',f'{metrics["changedVersionsSinceInventory"]} arquivos têm versão atual diferente da registrada em 03/11; tamanhos refletem consulta de 04/11, não snapshot atômico.'],['Permissões e conteúdo','Somente leitura; nenhuma movimentação/reversão ou cadastro de apelido realizado. PDF contado, não indexado ou enviado a modelo.'],['Referência size','https://developers.google.com/workspace/drive/api/reference/rest/v3/files'],['Referência export','https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export']])
vol_rows=[]
for fmt in sorted({f['format'] for f in files}):
 fs=[f for f in files if f['format']==fmt];vol_rows.append([fmt,len(fs),sum(f['size'] is not None for f in fs),sum(f['size'] is None for f in fs),sum(f['size'] or 0 for f in fs),sum(f['sizeEstimated'] for f in fs),sum(f['sizeEstimated'] for f in fs)/1e9,'Medido API' if all(f['size'] is not None for f in fs) else '1499 medidos no total; este formato inclui 1 Sheets estimado pela mediana'])
b.add('Volumetria por formato',['Formato','Arquivos','Com size API','Sem size API','Bytes medidos','Bytes com estimativa','GB decimal','Método'],vol_rows)
b.add('Projeção exportação PDF',['Tipo Google','População','Amostra aleatória','Média PDF bytes','Desvio padrão bytes','Bytes estimados','GB estimados','GB inferior aprox95','GB superior aprox95'],[[s['mime'],s['population'],s['sample'],s['mean'],s['sd'],s['estimate'],s['estimate']/1e9,s['lowerApprox95']/1e9,s['upperApprox95']/1e9] for s in pdfstats])
sampleids={i for ids in volume['sampling']['sampleIds'].values() for i in ids}
b.add('Amostras PDF',['ID','Nome','MIME','Bytes PDF medidos','Bytes nativos Drive','URL','Método seleção'],[[f['id'],f['name'],f['mimeType'],f['pdfBytes'],f['size'],f.get('webViewLink'),'SHA256 rank com salt; 30 por MIME'] for f in files if f['id'] in sampleids])
file_headers=['ID arquivo','Nome','Formato','MIME','Bytes API Drive','Bytes com estimativa','Método tamanho','Bytes PDF medidos (se houver)','Amostra aleatória PDF','Tema pelo título','Tema inferido da subpasta','Temas finais','Método temático','Nomes da base histórica','Nomes após revisão evidências','Pasta de cliente','Caminho','URL','Versão 03/11','Versão na coleta de tamanho','Mudou versão']
def file_row(f):return [f['id'],f['name'],f['format'],f['mimeType'],f['size'],f['sizeEstimated'],f['sizeBasis'],f['pdfBytes'],f['id'] in sampleids,join(f['titleThemes']),join(f['pathThemes']),join(f['themes']),f['themeBasis'],join(f['historicalNames']),join(f['operationalNames']),(f.get('clientFolder') or {}).get('name'),' / '.join(f.get('path') or []),f.get('webViewLink'),str(f.get('version')),str(volume['items'][f['id']]['metadata'].get('version')),f['versionChanged']]
b.add('Arquivos com tamanhos',file_headers,[file_row(f) for f in files])
b.add('39 temas por subpasta',file_headers,[file_row(f) for f in improved]);b.add('151 sem tema históricos',file_headers,[file_row(f) for f in new_unknown])
b.add('609 arquivos revisados',file_headers,[file_row(f) for f in files if f['operationalNames']])
b.add('Regras de temas',['Ordem','Tema','Regex no título e subpasta'],[[j+1,r['tema'],r['regra']] for j,r in enumerate(rules)])
p1=b.save('03_volumetria_temas_revisados.xlsx')

b=Book();b.add('LEIA-ME',['Item','Explicação'],[
 ['Histórico auditado',audit['checkedAt']],['Registro de execução','Lista usa apenas result.moved e result.created, não todos os movimentos do plano.'],['Correção da descrição anterior','O primeiro plano abrangia a raiz, mas os nove movimentos executados ocorreram DENTRO de Softplan. Não há evidência de cópia isolada de teste.'],['Reversão','13 arquivos ainda no destino registrado e com permissões atuais para retorno. Plano proposto, sem execução ou promessa de rollback já testado.'],['Pastas criadas','Não excluir automaticamente. Após retorno, verificar conteúdo novamente; enviar à lixeira somente as criadas nesta execução e comprovadamente vazias, com aprovação específica.'],['Conflitos','Novo arquivo com mesmo nome na origem não deve ser sobrescrito. Verificar pais, versão, lixeira e permissões imediatamente antes de cada movimento.'],['Oito nomes','Usuário esclareceu que são variantes de nomes/CNPJs, sem enumerar oito. Foram revisadas as 20 pastas pendentes e 7 exemplos explícitos, sem limitar artificialmente a oito.'],['Resultado nomes','Nove pastas possuem vínculo por aceite humano vigente ou cadeia razão social/variante exata + CNPJ completo TiFlux/Triskelion. Sete entradas novas; Dpaschoal e Domper já tinham outras pastas identificadas.'],['Como informar 55 e 28%','56 de 205 entradas = 27,32%; 55 de 194 grupos operacionais = 28,35%. Sete novas entradas confirmadas. Os 55 grupos não equivalem a 55 contratos atuais ou 55 entradas; o denominador agrupado é 194, não 205.'],['Contratos de suporte','Triskelion retornou campos monitoramento/finops, sem campo de suporte; /contratos no TiFlux segue HTTP 403. Nenhum total de suporte excluído foi comprovado.'],['Kiro','Usuário informou assinatura empresarial Kiro Pro. Valor efetivamente faturado e compra/uso de extras não comprovados; não acessar faturamento AWS sem contexto/autorização específicos.'],['Preço público Kiro','Pro: US$20/mês e 1000 créditos; adicional US$0,04/crédito, conforme páginas oficiais consultadas. Referência, não extrato da empresa.'],['Consumo observado','Soma das quatro capturas: 1,82 créditos exibidos. Não representa consumo total do projeto; arredondamento de interface, 0,00 não implica custo zero.'],['Nenhuma alteração','Não revertidos movimentos nem excluídas pastas; não cadastrados aliases nas APIs.']])
b.add('13 arquivos movidos',['Execução','Horário UTC','Nome arquivo','ID arquivo','Pasta original','Caminho original','ID original','Destino registrado','Caminho atual','ID destino','Pais atuais','Retorno sem desvio observado','Permissões permitem retorno','Ação proposta','URL arquivo','URL original','URL destino'],[[r['label'],r['createdAt'],m['name'],m['id'],m['originName'],m['originPath'],m['from'],m['destinationPath'],m['currentPath'],m['to'],join(m['current'].get('parents',[])),m['returnLocationUnchanged'],m['capabilitiesPermitReturn'],m['rollbackStatus'],m['url'],url(m['from'],True),url(m['to'],True)] for r in audit['runs'] for m in r['executedMoves']])
createdids={c['id'] for r in audit['runs'] for c in r['createdFolders']};movedids={m['id'] for r in audit['runs'] for m in r['executedMoves']}
b.add('21 pastas criadas',['Execução','Nome pasta','ID','Caminho atual','ID pai original','Quantidade filhos atuais','Filhos fora do teste','Listagem concluída','Regra para desfazer','URL pasta'],[[r['label'],c['name'],c['id'],c['path'],c['parent'],len(c['children']),join(x['name'] for x in c['children'] if x['id'] not in createdids|movedids),not bool(c['listingError']),'Após devolver arquivos, verificar vazia; só então propor lixeira, de baixo para cima',c['url']] for r in audit['runs'] for c in r['createdFolders']])
b.add('Plano de reversão',['Ordem','Ação','Validação','Autorização / estado'],[[1,'Avisar cliente e confirmar janela','Conferir lista dos 13 movimentos e preservar logs','Pendente de aprovação'],[2,'Revalidar estado imediatamente antes','Pais atuais, versões, acesso, lixeira e colisões na origem','Não executado'],[3,'Retornar 9 arquivos para Softplan e 4 para 3 Corações','Atualizar parents pelos IDs de origem/destino registrados; não renomear/sobrescrever conteúdo','Não executado'],[4,'Conferir retorno individual','GET por ID, pais originais e auditoria de cada resultado; parar na primeira divergência','Não executado'],[5,'Rever 21 pastas criadas, folhas primeiro','Somente se ainda vazias e sem conteúdo de terceiros; lixeira reversível, nunca exclusão definitiva automática','Exige aprovação específica'],[6,'Se retorno falhar','Registrar o que foi concluído; não repetir cegamente nem prosseguir com limpeza','Plano, não testado em escrita']])
name_rows=[]
for c in names['cases']:
 records=c['confirmedRecords'];row=folderrow.get(c.get('folderId'),{});candidates=c['candidates'];name_rows.append([c['input'],c.get('folderId'),c['status'],join(c['baseMatches']),join(r['name'] for r in records),join(r['id'] for r in records),join(r.get('cnpj') for r in records),join(c['evidence']),join(r['name'] for r in row.get('tiflux',[])) or join(t['name'] for t in c['tifluxExact']),join(r.get('cnpj') for r in row.get('tiflux',[])) or join(t.get('cnpj') for t in c['tifluxExact']),join(str(h.get('name'))+' ['+str(h.get('score'))+'; '+str(h.get('matchedBy'))+']' for h in candidates[:5]),url(c['folderId'],True) if c.get('folderId') else '',c.get('searchError') or '', 'Nenhum cadastro escrito'])
b.add('27 casos nomes e CNPJs',['Nome investigado','ID pasta','Conclusão','Nomes na base histórica','Nome oficial confirmado','ID Triskelion','CNPJ Triskelion','Evidência','TiFlux relacionado','CNPJ TiFlux','Sugestões API (não são prova)','Link pasta','Erro consulta','Execução'],name_rows)
# Scope review retains per-client service flags, without AWS account IDs.
accounts=defaultdict(list)
for r in scope['accounts']:
 c=r.get('cliente') or {};accounts[c.get('id')].append(r)
support_rows=[]
for c in scope['clients']:
 rows=accounts[c['id']];monitor=sum(r.get('monitoramento') is True for r in rows);finops=sum(r.get('finops') is True for r in rows);support_rows.append([c['nome'],c['id'],len(rows),monitor,finops,bool(monitor or finops),'Sim' if norm(c['nome']) in bm else 'Não','Não exposto pela API','Não é possível confirmar inclusão/exclusão de suporte apenas por estes campos'])
b.add('Critério por cadastro',['Cliente Triskelion','ID','Contas visíveis','Contas monitoramento','Contas FinOps','Satisfaz critério atual','Na base histórica por nome','Campo suporte','Conclusão'],support_rows)
support_candidates=[f for f in files if re.search(r'\bsuporte\b|\bmsp\b',text(f['name']))]
b.add('Indícios suporte por título',['Nome arquivo','Pasta','Associado à base','Clientes históricos','URL','Limite'],[[f['name'],(f.get('clientFolder') or {}).get('name'),bool(f['historicalNames']),join(f['historicalNames']),f.get('webViewLink'),'Menção no título; não comprova contrato vigente'] for f in support_candidates])
b.add('Kiro consumo e cobrança',['Item','Valor','Unidade','Origem / limite'],[['Plano informado','Kiro Pro da empresa','Declaração usuário','Não é comprovante de cobrança'],['Preço público mensal de referência',20,'USD/mês','https://kiro.dev/pricing/'],['Créditos incluídos de referência',1000,'créditos/mês','Não confirma saldo ou assinatura contratada'],['Crédito adicional de referência',.04,'USD/crédito','https://kiro.dev/docs/billing/overages/'],['Sem agente dedicado · 3 Corações',1.58,'créditos exibidos','Captura usuário; 47s'],['Com agente · Cervello',.22,'créditos exibidos','Captura usuário; 14s'],['Com agente · nome ambíguo',.02,'créditos exibidos','Captura usuário; 8s'],['Com agente · após confirmar',0,'créditos exibidos','Captura usuário; 4s; arredondamento'],['Soma das quatro capturas',1.82,'créditos exibidos','Não é o consumo total do projeto'],['Cobrança efetiva do plano','Não apurada','USD','Necessário extrato/período/usuários'],['Créditos extras comprados/consumidos','Não apurados','créditos / USD','Não presumir zero nem classificar as capturas como extras'],['Rateio hipotético das capturas',.0364,'USD','1,82 × (20/1000); apenas referência de rateio, não fatura'],['Valor hipotético se todos fossem extras',.0728,'USD','1,82 × 0,04; cenário, não cobrança efetiva']])
p2=b.save('04_auditoria_nomes_suporte_custos.xlsx')
# A human-readable note for the client meeting.
report=f'''# Fechamento técnico — Documenta Works

Gerado em {datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat()}. Somente leitura; nenhuma reversão, exclusão ou escrita de apelidos executada.

## 1. Volumetria

**Total estimado dos 1.500 arquivos no tamanho informado pelo Drive: {pt(estimated_total/1e9,6)} GB decimais ({pt(estimated_total/(1024**3),6)} GiB).**
Foram medidos {known_total:,} bytes em 1.499 arquivos. Um Google Sheets (“Disponibilidade Ambiente”) não retornou size; atribuiu-se {missing_estimate:,} bytes, mediana dos 121 Sheets com tamanho disponível. Trata-se de estimativa explícita para um arquivo, não zero nem PDF tratado como tamanho nativo.

A API atual também informa size de Google Workspace; ver [campo size](https://developers.google.com/workspace/drive/api/reference/rest/v3/files).

| Formato | Arquivos | GB (size API + estimativa indicada) |
|---|---:|---:|
'''
for r in vol_rows:report+=f'| {r[0]} | {r[1]} | {pt(r[6],6)} |\n'
report+=f'''
**Cenário alternativo de conteúdo exportado: {pt(portable_total/1e9,6)} GB estimados.** Arquivos comuns no formato original + Docs/Slides/Sheets em PDF + 2 Forms no tamanho informado pelo Drive (não exportados). Para cada tipo Google, selecionados 30 IDs por ordenação SHA-256 com salt fixo, sem usar os tamanhos. Estimativa = população × média dos 30 PDFs. Aproximação de intervalo de 95%: {pt(max(0,portable_total-portable_margin)/1e9,3)}–{pt((portable_total+portable_margin)/1e9,3)} GB; é uma projeção amostral, não uma garantia nem a ocupação nativa do Drive. Conteúdo exportado contado e descartado. Versões atuais diferem em {metrics['changedVersionsSinceInventory']} arquivos do inventário de 03/11; levantamento não atômico de 04/11.

## 2. Movimentos de 29/10 e proposta de retorno

**9 arquivos foram movidos dentro de Softplan e 4 dentro de 3 Corações; 11 e 10 pastas criadas respectivamente.** O plano do organizador abrangia a raiz, mas seus arquivos não selecionados não foram movidos. A descrição anterior baseada no cabeçalho do plano era incompleta; a lista abaixo usa os resultados efetivamente executados. Não há evidência de uma cópia isolada de teste: os movimentos ocorreram em Clientes - Documentação Técnica / Softplan e / 3 Corações.

Na inspeção atual os 13 arquivos continuam nos destinos registrados, com permissões para propor retorno. Não foi testada escrita nem executada reversão. Antes da operação: validar novamente pais, versões, permissões e colisões; retornar cada arquivo para o ID de origem; conferir individualmente. Só depois considerar enviar à lixeira, com aprovação específica, pastas criadas que estejam comprovadamente vazias, folhas primeiro. Não sobrescrever arquivos nem remover conteúdo de terceiros.

| Pasta | Arquivo | Origem | Destino registrado |
|---|---|---|---|
'''
for run in audit['runs']:
 for m in run['executedMoves']:report+=f'| {run["label"]} | [{m["name"].replace("|","/")}]({m["url"]}) | [{m["originPath"]}]({url(m["from"],True)}) | [{m["destinationPath"]}]({url(m["to"],True)}) |\n'
report+='\n### Pastas criadas\n\n'
for run in audit['runs']:
 report+=f'**{run["label"]}:**\n\n'
 for c in run['createdFolders']:report+=f'- [{c["path"]}]({c["url"]}) — {len(c["children"])} item(ns) atualmente.\n'
report+=f'''
## 3. Nomes parecidos e contagem

Foram conferidas as 20 pastas revisáveis e sete exemplos explícitos de variantes; o conjunto exato dos oito mencionados na reunião não foi enumerado, por isso não foi fabricada uma lista de oito confirmados. Nove pastas têm evidência de associação com a base: Tagsell - SELLBUZZ, Navi Capital, AXS, Celk Sistemas, Dpaschoal (Autocred), Method Informática, Guapeco Tecnologia Pet, Domper Consultoria e Sistemas e Mub.Akquinet. As três últimas foram conferidas por razão social exata (retirando somente sufixo legal) ou mesmos termos em ordem diferente, com ID TiFlux referenciado e CNPJ completo comum. Dpaschoal e Domper já estavam representados por outras pastas: **sete entradas novas**, não nove clientes adicionais.

Com esse conjunto: **{len(new_names)} de 205 entradas históricas ({pt(len(new_names)/205*100,2)}%)**, **{len(new_groups)} grupos operacionais de 194 ({pt(len(new_groups)/194*100,2)}%)**, **{len(new_ids)} arquivos associados**, preservando o recorte anterior de 558. Não são contratos atuais verificados. Os 47 anteriores eram chaves históricas; expandiam para 49 entradas e 48 grupos. É possível informar 55 grupos operacionais (28,35% de 194 grupos da base), mas não 55 contratos atuais. Não são oito novos clientes: são sete entradas adicionais, após evitar duas repetições. O agrupamento por raiz CNPJ não comprova grupo societário e deve ser apresentado com esse critério explícito.

AGR/ECOAGRO e PORTALESCUDO/Sistema Escudo apresentam CNPJs completos iguais nos respectivos pares. 3/Três Corações foi identificado por evidência cadastral. CNPJs divergentes não impedem vínculo operacional, mas não são prova de filial ou mudança de nome: exigem evidência ou aceite humano identificável. 4bus continua sem cadastro destino localizado. Planilha lista candidatos e motivo individual sem cadastrar aliases.

## 4. Suporte

Consultados 432 clientes e 1.860 contas no Triskelion. Campos de contas expõem monitoramento e FinOps; não expõem contrato/tipo de suporte. O teste GET /api/v2/contracts no TiFlux retornou HTTP {permission['httpStatus']} em 04/11. **Não é possível confirmar nem quantificar clientes de suporte excluídos com a permissão/esquema atuais.** Foram listados 14 documentos com menções a suporte/MSP; três estão fora da associação histórica: kickoff de Prover, kickoff de Mestry na pasta IAVA Software e runbook de suporte de V Lab. São candidatos de investigação, não contratos ativos confirmados. Mestry aparece na base histórica; a pasta IAVA ainda não está associada. Necessária fonte contratual ou confirmação do responsável.

## 5. Kiro Pro da empresa

Usuário confirmou Kiro Pro da empresa. [Referência pública](https://kiro.dev/pricing/): US$20/mês e 1.000 créditos; [adicionais](https://kiro.dev/docs/billing/overages/) US$0,04/crédito. Isso não comprova cobrança real da empresa. As quatro capturas somam 1,82 créditos exibidos (1,58 + 0,22 + 0,02 + 0,00), não consumo total do projeto. Rateio hipotético ao preço público: US$0,0364; se todos fossem adicionais, US$0,0728 — cenários, não fatura. **Plano efetivamente cobrado e extras comprados/consumidos permanecem não apurados**, dependentes de extrato e período. 0,00 não garante uso gratuito.

## 6. Tema pela subpasta

No mesmo universo de 558 arquivos da base histórica, sem trocar denominador: título sozinho deixa **190 sem tema (34,05%)**. Acrescentar subpastas só quando o título não tem tema dá contexto a 39 e deixa **151 sem tema (27,06%)**. Mantidas as mesmas regras, excluído o nome da pasta do cliente, registrado “inferido da subpasta; conteúdo não lido”. Subpastas podem abrigar assuntos mistos; é sugestão temática rastreável, não leitura/validação de conteúdo.

## Arquivos

- 03_volumetria_temas_revisados.xlsx: censo de tamanhos, projeção PDF, amostra, detalhe por ID, temas e 609 arquivos após conferência de vínculos.
- 04_auditoria_nomes_suporte_custos.xlsx: 13 movimentos, 21 pastas, plano de retorno, 27 casos, critérios por cadastro, indícios de suporte e custos.
- Fontes e dados técnicos separados em JSON local; pacote de entrega não inclui credenciais nem transcrições.
'''
(OUT/'relatorio-fechamento.md').write_text(report)
# Validate exported totals independently of the printed report.
w=load_workbook(p1,read_only=True,data_only=True);vr=list(w['Volumetria por formato'].values)[1:]
assert sum(r[1] for r in vr)==1500 and sum(r[2] for r in vr)==1499 and sum(r[3] for r in vr)==1
assert sum(r[4] for r in vr)==known_total and sum(r[5] for r in vr)==estimated_total
assert w['39 temas por subpasta'].max_row==40 and w['151 sem tema históricos'].max_row==152
assert w['609 arquivos revisados'].max_row==610
assert len({r[0] for r in list(w['Arquivos com tamanhos'].values)[1:]})==1500
w.close();w=load_workbook(p2,read_only=True,data_only=True);assert w['13 arquivos movidos'].max_row==14 and w['21 pastas criadas'].max_row==22;w.close()
manifest={'generatedAt':datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(),'metrics':metrics,'files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in [p1,p2,OUT/'relatorio-fechamento.md']}}
(OUT/'manifesto-entrega.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
archive=OUT/'fechamento-documenta-works-2026-11-04.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in [p1,p2,OUT/'relatorio-fechamento.md',OUT/'manifesto-entrega.json']:z.write(p,p.name)
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
print(json.dumps(metrics,ensure_ascii=False,indent=2));print('Pacote validado:',archive)
