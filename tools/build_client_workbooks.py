"""Exportações rastreáveis, sem chamadas remotas ou alterações nas fontes."""
from pathlib import Path
import json,re,unicodedata,difflib,hashlib
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.utils import get_column_letter

ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'src/smart_folder/panel_data'; OUT=ROOT/'reports/planilhas-yasmin-2026-11-04'; OUT.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def norm(v):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',str(v).casefold()).encode('ascii','ignore').decode())
def text(v):return re.sub('[^a-z0-9]+',' ',unicodedata.normalize('NFKD',v.casefold()).encode('ascii','ignore').decode())
def iso(v):return datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(ZoneInfo('America/Sao_Paulo')).replace(tzinfo=None) if v else None
def joined(v):return ' | '.join(sorted(set(str(x) for x in v if x is not None and str(x))))
base=read(DATA/'base.json'); inv=read(DATA/'inventory_latest.json'); mapping=read(DATA/'folder_associations.json'); snap=read(ROOT/'reports/insumos-planilhas-2026-11-04.json'); src=snap['sources']; tr=src['triskelion']['records']; tf=src['tiflux']['records']; folders=src['gdrive']['records']; rules=read(DATA/'topicos_documentacao_tecnica_2026-10-30.json')['temas']
now=datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(timespec='seconds')
byname=defaultdict(list)
for r in tr:
 for n in {r['name'],*r.get('aliases',[])}:byname[norm(n)].append(r)
base_index={norm(n):n for n in base}
client={}
for name in base:
 records=list({r['id']:r for r in byname[norm(name)]}.values()); cnpjs={r['cnpj'] for r in records if r.get('cnpj')}; roots={v[:8] for v in cnpjs}
 group='cnpj-raiz:'+next(iter(roots)) if len(roots)==1 else 'base:'+norm(name)
 client[name]={'records':records,'cnpjs':cnpjs,'group':group,'match':'Nome/apelido exato normalizado' if records else 'Cadastro atual não localizado por nome/apelido'}
groups=defaultdict(list)
for name,c in client.items():groups[c['group']].append(name)
folder_map={f['id']:f for f in folders}
for f in inv['files']:
 if f.get('clientFolder'):folder_map.setdefault(f['clientFolder']['id'],f['clientFolder'])

def association(folder):
 if not folder:return [],'Sem pasta de cliente','Arquivo sem pasta de cliente identificada; título não concede associação'
 a=mapping.get(folder['id'],{})
 if a.get('confirmed'):
  names=[base_index[norm(n)] for n in (a.get('name') or '').split(';') if norm(n) in base_index]
  return names,'Confirmado no mapa histórico','Mapa por ID da pasta; associação compartilhada quando houver mais de um cliente'
 if norm(folder['name']) in base_index:return [base_index[norm(folder['name'])]],'Nome normalizado da base','Nome da pasta igual ao nome da base após normalização'
 return [],'Revisar associação' if a.get('review') else 'Não associado à base',a.get('name') or 'Sem associação confirmada'

def fmt(f):
 mime=f.get('mimeType',''); ext=f['name'].rsplit('.',1)[-1].lower() if '.' in f['name'] else ''
 if mime=='application/pdf' or ext=='pdf':return 'PDF'
 if mime=='application/vnd.google-apps.presentation':return 'Google Slides'
 if 'presentation' in mime or 'powerpoint' in mime or ext in {'ppt','pptx','pps','ppsx'}:return 'PowerPoint'
 if mime=='application/vnd.google-apps.spreadsheet':return 'Google Sheets'
 if 'spreadsheet' in mime or 'excel' in mime or ext in {'xls','xlsx','xlsm','ods'}:return 'Planilha Excel/ODS'
 if ext=='csv' or mime=='text/csv':return 'CSV'
 if mime=='application/vnd.google-apps.document':return 'Google Docs'
 if 'word' in mime or ext in {'doc','docx','odt'}:return 'Word/ODT'
 if mime=='application/vnd.google-apps.form':return 'Google Forms'
 if mime=='application/vnd.jgraph.mxfile' or ext=='drawio':return 'Diagrama Draw.io'
 if 'zip' in mime or ext in {'zip','7z','rar'}:return 'Arquivo compactado'
 if mime=='application/json' or ext=='json':return 'JSON'
 if mime in {'application/x-shellscript','text/x-sh','text/x-python','application/x-yaml'} or ext in {'ps1','tf','yaml','yml','sh','py'}:return 'Scripts e configuração'
 if mime=='application/x-msdownload':return 'Executável Windows'
 if mime=='application/octet-stream':return 'Formato não identificado (MIME genérico)'
 if mime.startswith('image/'):return 'Imagem'
 if mime.startswith('video/'):return 'Vídeo'
 if mime.startswith('audio/'):return 'Áudio'
 if mime.startswith('text/'):return 'Texto'
 return 'Outros / formato não mapeado'

files=[]; byclient=defaultdict(set); bygroup=defaultdict(set); confirmed_ids=set(); historical_keys=set()
for f in inv['files']:
 names,status,basis=association(f.get('clientFolder')); gs={client[n]['group'] for n in names}
 themes=[r['tema'] for r in rules if re.search(r['regra'],text(f['name']))]
 row={**f,'baseNames':names,'groups':gs,'association':status,'basis':basis,'format':fmt(f),'themes':themes,'primary':themes[0] if themes else 'Sem tema identificado'};files.append(row)
 for n in names:byclient[n].add(f['id'])
 for g in gs:bygroup[g].add(f['id'])
 if names:
  confirmed_ids.add(f['id']);historical_keys.add(norm(mapping.get((f.get('clientFolder') or {}).get('id'),{}).get('name') or (f.get('clientFolder') or {}).get('name')))
lookup={f['id']:f for f in files};formats=sorted({f['format'] for f in files}); allids=set(lookup)
assert len(allids)==len(files)==1500 and len(base)==205
assert len(confirmed_ids)==558 and len(historical_keys)==47
# Multiple clients can share a folder; every global total always uses unique file IDs.
assert set().union(*byclient.values())==confirmed_ids

class Book:
 def __init__(self):self.w=Workbook();self.w.remove(self.w.active);self.idx=0
 def sheet(self,name,headers,rows,widths=None):
  ws=self.w.create_sheet(name);ws.append(headers)
  for row in rows:
   ws.append(list(row))
   for c in ws[ws.max_row]:
    if isinstance(c.value,str):c.data_type='s'
    if isinstance(c.value,datetime):c.number_format='dd/mm/yyyy hh:mm:ss'
    if isinstance(c.value,str) and c.value.startswith(('https://drive.google.com/','https://docs.google.com/','https://triskelion.dati.ninja/')) and ' | ' not in c.value:
     c.hyperlink=c.value;c.font=Font(color='2563EB',underline='single')
    c.alignment=Alignment(vertical='top',wrap_text=True)
  for c in ws[1]:c.fill=PatternFill('solid',fgColor='10213A');c.font=Font(color='FFFFFF',bold=True);c.alignment=Alignment(wrap_text=True,vertical='center')
  ws.row_dimensions[1].height=34;ws.freeze_panes='B2';ws.sheet_view.showGridLines=False
  ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.print_options.horizontalCentered=True
  for j,h in enumerate(headers,1):ws.column_dimensions[get_column_letter(j)].width=(widths or {}).get(j,min(55,max(19,len(h)*.85)))
  if ws.max_row>1:
   self.idx+=1;t=Table(displayName='Tabela'+str(self.idx),ref=f'A1:{get_column_letter(len(headers))}{ws.max_row}');t.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True);ws.add_table(t)
  return ws
 def save(self,name):
  p=OUT/name;self.w.save(p)
  r=load_workbook(p,read_only=False,data_only=False)
  for ws in r:
   for row in ws:
    for c in row:assert c.data_type!='f',f'Unexpected formula {ws.title}!{c.coordinate}'
  print(p.name,[(s.title,s.max_row-1) for s in r]);r.close();return p

meta=[('Gerado em',now),('Coleta documental',inv['collectedAt']),('Raiz',inv['rootId']),('Escopo','Clientes - Documentação Técnica e subpastas acessíveis; 9 atalhos não seguidos; não é declaração de todo o Drive.'),('Base histórica','205 entradas de 26/10/2026: ao menos uma conta AWS com monitoramento=true OU finops=true. Não comprova contratos atuais nem inclui automaticamente todo suporte.'),('Fontes cadastrais',joined(k+': '+v['updatedAt']+' ['+v['status']+']' for k,v in src.items())),('Contrato TiFlux','Status cadastral ativo não significa contrato ativo. Contratos não validados nesta exportação.'),('Associações','ID da pasta confirmado no mapa histórico OU nome exato normalizado da base. Casos apenas parecidos não são associados automaticamente.'),('Reconciliação 47 / 49 / 48','47 chaves históricas; a chave compartilhada Escudo expande para ICONDEV, PORTALESCUDO e Sistema Escudo: 49 entradas. PORTALESCUDO e Sistema Escudo compartilham raiz de CNPJ e são agrupados: 48 grupos com documentos. ICONDEV mantém raiz própria.'),('47 históricos','47 chaves históricas de associação de pasta; uma chave contém ICONDEV; PORTALESCUDO; Sistema Escudo. Não são necessariamente 47 empresas únicas.'),('Empresas operacionais','Agrupamento por raiz CNPJ única identificada nas APIs; sem CNPJ unívoco preserva chave da base. Filiais agregadas operacionalmente, sem comprovar grupo societário. ICONDEV mantém raiz própria; PORTALESCUDO e Sistema Escudo compartilham raiz.'),('Não encontrado','Sem arquivo associado com segurança neste escopo e coleta. Não significa cliente inativo, inexistente ou ausência de documento em outros locais.'),('Formatos x temas','Formato: PDF, Slides, planilha etc. Tema: regra lexical no título, sem ler conteúdo. Tema principal usa primeira regra na ordem documentada; temas múltiplos podem sobrepor.'),('Totais','Totais globais por fileId único. Somar clientes pode duplicar arquivos de pastas compartilhadas; grupos também podem compartilhar documento.'),('GB e custo','Nenhum dos 1.500 registros tem size. Tamanho desconhecido, não zero. Google Docs/Slides/Sheets exigem definir formato de exportação para estimar volume de conteúdo.'),('Escrita externa','Nenhum alias cadastrado e nenhum arquivo movido por esta exportação. Acesso de escrita será usado apenas após validação da fila.'),('Insumos','inventory_latest.json, folder_associations.json, base.json e reports/insumos-planilhas-2026-11-04.json. Snapshot original preservado.'),('Evidência histórica','Base de Conhecimento/Conhecimento/2026-10-26-150300-kiro-clientes-contrato-ativo.md')]

b=Book();summary=[('Entradas na referência histórica',len(base)),('Grupos operacionais na referência',len(groups)),('Arquivos únicos inventariados',len(files)),('Arquivos em pastas associadas à base',len(confirmed_ids)),('Chaves históricas identificadas (indicador anterior)',len(historical_keys)),('Entradas da base com arquivo associado',sum(bool(byclient[n]) for n in base)),('Grupos operacionais com arquivo associado',len(bygroup)),('Entradas da base não encontradas',sum(not byclient[n] for n in base)),('Arquivos sem tema identificado',sum(not f['themes'] for f in files)),('Arquivos com formato não identificado',sum(f['format']=='Formato não identificado (MIME genérico)' for f in files)),('Arquivos sem associação confirmada',len(files)-len(confirmed_ids)),('Arquivos com tamanho coletado',0)]
b.sheet('LEIA-ME',['Item','Valor / explicação'],summary+meta,{1:49,2:115})
base_rows=[]
for n,c in client.items():
 records=c['records'];tids={v for r in records for v in r.get('tifluxIds',[])}; related=[t for t in tf if t['id'] in tids or (t.get('cnpj') and t['cnpj'] in c['cnpjs'])]
 fs=byclient[n];folderids={(lookup[x].get('clientFolder') or {}).get('id') for x in fs}
 base_rows.append([n,c['group'],joined(groups[c['group']]),joined(r['name'] for r in records),joined(r['id'] for r in records),joined(c['cnpjs']),joined(t['name'] for t in related),joined(t['id'] for t in related),joined(str(t.get('active')) for t in related),len(fs),len(folderids),'Encontrado' if fs else 'Não encontrado',c['match'],'Não validado nesta exportação'])
headers=['Cliente na base histórica','Grupo operacional','Entradas da base no mesmo grupo','Nome oficial Triskelion','ID Triskelion','CNPJ Triskelion','Nome TiFlux','ID TiFlux','Status cadastral TiFlux (não contrato)','Arquivos associados','Pastas com arquivos','Resultado no inventário','Método cadastral','Contrato atual']
b.sheet('Clientes da base',headers,base_rows)
b.sheet('Não encontrados',headers,[r for r in base_rows if r[11]=='Não encontrado'])
group_rows=[]
for g,names in sorted(groups.items()):
 fs=bygroup[g];group_rows.append([g,joined(names),joined(r['name'] for n in names for r in client[n]['records']),joined(c for n in names for c in client[n]['cnpjs']),len(fs),'Encontrado' if fs else 'Não encontrado',* [sum(lookup[x]['format']==k for x in fs) for k in formats],sum(not lookup[x]['themes'] for x in fs)])
b.sheet('Empresas operacionais',['Grupo operacional','Nomes da base agrupados','Nomes Triskelion','CNPJs originais','Arquivos únicos','Situação',*formats,'Sem tema'],group_rows)
file_headers=['ID arquivo','Nome do arquivo','Formato','MIME','Tema principal','Todos os temas','Cliente(s) na base','Grupo(s) operacional(is)','Status associação','Método / observação','Pasta de cliente','ID pasta cliente','Caminho inventariado','Criação (São Paulo)','Alteração (São Paulo)','Versão','URL do documento','URL da pasta','Tamanho em bytes','Coleta documental (UTC)']
def frow(f):
 folder=f.get('clientFolder') or {};return [f['id'],f['name'],f['format'],f.get('mimeType'),f['primary'],joined(f['themes']),joined(f['baseNames']),joined(f['groups']),f['association'],f['basis'],folder.get('name'),folder.get('id'),' / '.join(f.get('path') or []),iso(f.get('createdTime')),iso(f.get('modifiedTime')),str(f.get('version','')),f.get('webViewLink'),'https://drive.google.com/drive/folders/'+folder['id'] if folder.get('id') else '',None,inv['collectedAt']]
b.sheet('Arquivos da base',file_headers,[frow(f) for f in files if f['baseNames']])
b.sheet('Inventário completo',file_headers,[frow(f) for f in files])
format_rows=[]
for k in formats:
 hits=[f for f in files if f['format']==k]; known=[f for f in hits if f['baseNames']];format_rows.append([k,len(hits),len(hits)/len(files),len(known),len(set().union(*(f['groups'] for f in known))) if known else 0,'Não coletado','Não coletado'])
ws=b.sheet('Indicadores por formato',['Formato','Arquivos únicos','% dos 1500','Arquivos associados à base','Grupos com arquivos','Bytes','GB decimal'],format_rows)
for row in ws.iter_rows(min_row=2):row[2].number_format='0.00%'
theme_rows=[]
for theme in [r['tema'] for r in rules]+['Sem tema identificado']:
 hits=[f for f in files if (theme in f['themes'] if theme!='Sem tema identificado' else not f['themes'])];known=[f for f in hits if f['baseNames']];gs=set().union(*(f['groups'] for f in known)) if known else set();ns=set().union(*(set(f['baseNames']) for f in known)) if known else set()
 theme_rows.append([theme,len(hits),len(hits)/len(files),len(known),len(ns),len(gs),len(ns)/len(base)])
ws=b.sheet('Indicadores por tema',['Tema (título)','Arquivos únicos','% dos 1500','Arquivos associados à base','Entradas da base distintas','Grupos distintos','% das 205 entradas'],theme_rows)
for row in ws.iter_rows(min_row=2):row[2].number_format=row[6].number_format='0.00%'
b.sheet('Cliente por tema',['Grupo operacional','Clientes na base','Tema','Arquivos únicos'],[[g,joined(groups[g]),t,sum(t in lookup[x]['themes'] if t!='Sem tema identificado' else not lookup[x]['themes'] for x in ids)] for g,ids in sorted(bygroup.items()) if ids for t in [r['tema'] for r in rules]+['Sem tema identificado']])
b.sheet('Regras de temas',['Ordem','Tema','Expressão regular no título'],[[i+1,r['tema'],r['regra']] for i,r in enumerate(rules)])
p1=b.save('01_clientes_documentos_indicadores.xlsx')

# Alias destination must be unambiguous; similar names remain proposals.
a=Book();a.sheet('LEIA-ME',['Item','Valor / explicação'],meta+[('Prontos para validação','Associação de pasta confirmada e exatamente um ID Triskelion identificado. Ainda requer aceite humano e permissão de escrita; não é cadastro já executado.'),('Oito nomes da reunião','Não há relação inequívoca dos oito no material disponível. A fila contém todos os casos atuais; não apresenta oito validações como concluídas.'),('4bus','Não localizado pelo nome/apelido no snapshot Triskelion. Destino precisa ser identificado antes de cadastrar.'),('Três Corações','Variação solicitada na reunião; proposta explícita separada da grafia efetivamente observada no Drive.')],{1:43,2:115})
alias_rows=[]
for fid,folder in sorted(folder_map.items(),key=lambda kv:norm(kv[1]['name'])):
 names,status,basis=association(folder); rule=mapping.get(fid,{})
 proposed=names or [base_index[norm(n)] for n in str(rule.get('name') or '').split(';') if norm(n) in base_index]
 records={r['id']:r for n in proposed for r in client[n]['records']}
 if not proposed and norm(folder['name']) in byname:records={r['id']:r for r in byname[norm(folder['name'])]}
 exact_current=norm(folder['name']) in byname
 if not records:
  suggestions=difflib.get_close_matches(norm(folder['name']),list(base_index),n=3,cutoff=.64)
  proposed=[base_index[n] for n in suggestions]; records={r['id']:r for n in proposed for r in client[n]['records']};status='Sugestão lexical; NÃO confirmada' if records else status
 validated=bool(names) or exact_current
 candidates=list(records.values());already=any(norm(folder['name'])==norm(v) for r in candidates for v in [r['name'],*r.get('aliases',[])])
 decision='Sem cadastro destino identificado' if not candidates else ('Revisar cadastro destino (múltiplos IDs)' if len(candidates)>1 else ('Já representado por nome/apelido' if validated and already else ('Pronto para validação humana' if validated else 'Revisar associação')))
 alias_rows.append([decision,joined(r['name'] for r in candidates),joined(r['id'] for r in candidates),joined(r.get('cnpj') for r in candidates),folder['name'],fid,folder.get('link') or 'https://drive.google.com/drive/folders/'+fid,joined(proposed),status,basis,joined(v for r in candidates for v in r.get('aliases',[])),folder['name'] if decision=='Pronto para validação humana' else '', 'Pendente; nenhuma escrita executada'])
# Explicit meeting example must not be presented as an observed folder or approved alias.
records=byname[norm('3 Corações')]
alias_rows.append(['Proposta da reunião — validar',joined(r['name'] for r in records),joined(r['id'] for r in records),joined(r.get('cnpj') for r in records),'Três Corações','','','3 Corações','Exemplo fornecido na reunião','Não comprovado como grafia de pasta nesta coleta',joined(v for r in records for v in r.get('aliases',[])),'Três Corações','Pendente'])
alias_rows.append(['Sem cadastro destino identificado','','','','4bus','','','','Exemplo fornecido na reunião','Não localizado por nome/apelido exato no snapshot Triskelion','','','Pendente'])
ah=['Situação da proposta','Nome oficial Triskelion','ID Triskelion destino','CNPJ destino','Nome alternativo / pasta','ID pasta Drive','Link pasta Drive','Correspondência / candidato na base','Estado da associação','Evidência / motivo','Apelidos já cadastrados','Apelido proposto para cadastro','Decisão humana / execução']
a.sheet('Todos os nomes',ah,alias_rows)
a.sheet('Prontos para validar',ah,[r for r in alias_rows if r[0]=='Pronto para validação humana'])
a.sheet('Revisar e identificar',ah,[r for r in alias_rows if r[0] not in {'Pronto para validação humana','Já representado por nome/apelido'}])
a.sheet('Já representados',ah,[r for r in alias_rows if r[0]=='Já representado por nome/apelido'])
a.sheet('Duplicados cadastrais',['CNPJ completo','IDs Triskelion','Nomes Triskelion','Observação'],[[cnpj,joined(r['id'] for r in tr if r.get('cnpj')==cnpj),joined(r['name'] for r in tr if r.get('cnpj')==cnpj),'Mesmo CNPJ em múltiplos cadastros; escolher ID destino, não excluir automaticamente'] for cnpj,n in Counter(r['cnpj'] for r in tr if r.get('cnpj')).items() if n>1])
p2=a.save('02_apelidos_triskelion_revisao.xlsx')
manifest={'generatedAt':now,'inventoryCollectedAt':inv['collectedAt'],'metrics':dict(summary),'aliasStatuses':dict(Counter(r[0] for r in alias_rows)),'files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in [p1,p2]}}
(OUT/'manifesto-validacao.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print(json.dumps(manifest,ensure_ascii=False,indent=2))

# Final independent reconciliation of the exported cells, then package only deliverables.
from zipfile import ZipFile, ZIP_DEFLATED
w=load_workbook(p1,data_only=True)
exported=list(w["Inventário completo"].values)[1:]
active=list(w["Arquivos da base"].values)[1:]
assert len({r[0] for r in exported})==1500 and len({r[0] for r in active})==558
formats_export=list(w["Indicadores por formato"].values)[1:]
assert sum(r[1] for r in formats_export)==1500 and sum(r[3] for r in formats_export)==558
assert sum(r[4]=="Sem tema identificado" for r in exported)==814
assert sum(r[2]=="Formato não identificado (MIME genérico)" for r in exported)==419
assert all(r[18] is None for r in exported)
assert all(r[16].startswith(("https://drive.google.com/","https://docs.google.com/")) for r in exported)
base_export=list(w["Clientes da base"].values)[1:]
assert sum(r[11]=="Encontrado" for r in base_export)==49
assert sum(r[11]=="Não encontrado" for r in base_export)==156
assert len({r[1] for r in base_export if r[9]>0})==48
w.close()
readme=OUT/"LEIA-ME.txt"
readme.write_text("""PLANILHAS DOCUMENTA WORKS — ETAPA 1
Geradas em 04/11/2026. Coleta documental: 03/11/2026, 14:02 (São Paulo).
Cadastros: consulta das APIs em 04/11/2026, 13:22 (São Paulo).

01_clientes_documentos_indicadores.xlsx:
205 entradas da base histórica, agrupamento operacional, não encontrados,
558 arquivos associados, inventário de 1.500 arquivos e indicadores.
47 chaves históricas de pastas expandem para 49 entradas da base.
48 grupos operacionais com documentos após agrupamento pela raiz do CNPJ.
156 entradas não encontradas no escopo. Não são 156 empresas inativas.
814 arquivos sem tema identificado pelo título; 419 com formato desconhecido
(MIME genérico). Tema e formato são dimensões diferentes.

02_apelidos_triskelion_revisao.xlsx:
Nomes oficiais, IDs, nomes das pastas, links e fila de propostas.
77 nomes já representados por nome/apelido normalizado; 82 pendências.
Nenhuma proposta adicional está comprovada como pronta para escrita:
57 sem ID destino, 18 associações a revisar, 6 com múltiplos IDs e 1 exemplo
explícito da reunião. Isso não valida os oito casos citados individualmente.
Nenhum apelido foi cadastrado. 4bus ainda sem cadastro destino identificado.

Leia as abas LEIA-ME antes de utilizar os números.
Base histórica de 26/10: monitoramento OU FinOps, não contratos atuais.
Pastas compartilhadas podem repetir arquivos por cliente; totais globais por
ID único. Nove atalhos não seguidos. Conteúdo dos arquivos não foi aberto.
GB/bytes não coletados: desconhecido, não zero.
O manifesto registra métricas e SHA-256 dos arquivos finais.
""")
archive=OUT/"planilhas-clientes-documenta-works-2026-11-04.zip"
with ZipFile(archive,"w",ZIP_DEFLATED) as z:
 for path in [p1,p2,readme,OUT/"manifesto-validacao.json"]:z.write(path,path.name)
with ZipFile(archive) as z:assert z.testzip() is None
print("Exportações e pacote final conciliados:",archive)
