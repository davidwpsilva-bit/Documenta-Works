"""Inspect every pending historical folder plus explicit meeting name variants."""
import json,os,re,urllib.parse
from pathlib import Path
from datetime import datetime,UTC
from smart_folder.client_sources import config,request_json,SourceError
from smart_folder.client_registry import normalize
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fechamento-2026-11-04'
s=json.loads((ROOT/'reports/insumos-planilhas-2026-11-04.json').read_text())['sources'];m=json.loads((ROOT/'src/smart_folder/panel_data/folder_associations.json').read_text());current=json.loads((OUT/'reconciliacao-decisoes-atuais.json').read_text());byfolder={f['id']:r for r in current['rows'] for f in r['gdrive']}
key=os.environ.get('TRISK_KEY')
if not key:
 p=Path(config().get('triskelionKeyFile','/mnt/c/Users/Dati - 104/Desktop/Novo(a) Documento de Texto (2).txt'));keys=set(re.findall(r'(?<![A-Za-z0-9])[A-Za-z0-9_-]{20,200}(?![A-Za-z0-9])',p.read_text(encoding='utf-8-sig')))
 if len(keys)!=1:raise SystemExit('Chave não identificada, valor omitido.')
 key=keys.pop()
headers={'x-api-key':key};tr=s['triskelion']['records'];tf=s['tiflux']['records'];base=json.loads((ROOT/'src/smart_folder/panel_data/base.json').read_text());b={normalize(n):n for n in base};out=[]
names=[(f['name'],f['id']) for f in s['gdrive']['records'] if m.get(f['id'],{}).get('review')]+[(n,None) for n in ['AGR','Ecoagro','3 Corações','Três Corações','PORTALESCUDO','Sistema Escudo','4bus']]
for name,fid in names:
 data={};error=None
 try:data,_=request_json('https://triskelion-core.api.dati.ninja/v1/clientes/buscar/?'+urllib.parse.urlencode({'q':name,'limite':2000}),headers)
 except SourceError as e:error=str(e)
 hits=[]
 for h in data.get('dados',[]):
  c=h.get('cliente') or {};ref=c.get('referencias') or {};hits.append({'id':c.get('id'),'name':c.get('nome'),'cnpj':ref.get('cnpj'),'aliases':c.get('apelidos',[]),'score':h.get('pontuacao'),'matchedBy':h.get('casou_por')})
 row=byfolder.get(fid,{});manual=[r for r in row.get('triskelion',[]) if normalize(r['name']) in b] if row.get('manualAccepted') else []
 exact=[h for h in hits if h.get('score')==1 and h.get('matchedBy') in {'nome','apelido','referencia','cnpj'}]
 # A folder's exact TiFlux name + matching full CNPJ gives a separate identity chain.
 tfexact=[r for r in tf if normalize(name) in {normalize(r['name']),normalize(r.get('social',''))}]
 cnpjs={r['cnpj'] for r in tfexact if r.get('cnpj')};cnpjrecords=[r for r in tr if r.get('cnpj') in cnpjs]
 confirmed={r['id']:r for r in manual}
 evidence=[]
 if manual:evidence.append('Decisão humana aceita e vigente no portal, com cadastro Triskelion presente')
 if cnpjrecords:
  evidence.append('Nome exato normalizado no TiFlux e CNPJ completo coincidente no Triskelion')
  for r in cnpjrecords:confirmed[r['id']]=r
 for h in exact:
  r=next((r for r in tr if r['id']==h['id']),None)
  if r:confirmed[r['id']]=r
 if exact:evidence.append('Busca Triskelion por nome/apelido/referência exata')
 base_matches=sorted({b[normalize(r['name'])] for r in confirmed.values() if normalize(r['name']) in b})
 out.append({'input':name,'folderId':fid,'historicalProposal':m.get(fid,{}).get('name'),'status':'Correspondência confirmada por evidência cadastral/aceite existente' if confirmed else 'Pendente: sem evidência suficiente','confirmedRecords':list(confirmed.values()),'baseMatches':base_matches,'evidence':evidence,'candidates':hits,'tifluxExact':tfexact,'searchError':error,'requestId':data.get('request_id')})
 print(name,'=>',base_matches or ('confirmado fora da base' if confirmed else 'pendente'),flush=True)
(OUT/'conferencia-nomes.json').write_text(json.dumps({'checkedAt':datetime.now(UTC).isoformat(),'cases':out,'requestedEightNotIndividuallyEnumerated':True},ensure_ascii=False,indent=2))
