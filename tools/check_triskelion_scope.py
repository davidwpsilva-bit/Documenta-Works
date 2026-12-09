"""Read-only inspection of public API schema and minimal client/account service flags."""
import json,os,re,urllib.parse
from pathlib import Path
from datetime import datetime,UTC
from smart_folder.client_sources import config,request_json,SourceError
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fechamento-2026-11-04';OUT.mkdir(exist_ok=True)
key=os.environ.get('TRISK_KEY')
if not key:
 path=Path(config().get('triskelionKeyFile','/mnt/c/Users/Dati - 104/Desktop/Novo(a) Documento de Texto (2).txt'))
 keys=set(re.findall(r'(?<![A-Za-z0-9])[A-Za-z0-9_-]{20,200}(?![A-Za-z0-9])',path.read_text(encoding='utf-8-sig')))
 if len(keys)!=1:raise SystemExit('Credencial não identificada; valor omitido.')
 key=keys.pop()
headers={'x-api-key':key};base='https://triskelion-core.api.dati.ninja/v1/'
report={'checkedAt':datetime.now(UTC).isoformat(),'readOnly':True,'sources':[]}
def page(endpoint,params=None):
 rows=[];cursor=None;seen=set()
 for _ in range(100):
  q={'limite':2000,**(params or {})}
  if cursor:q['cursor']=cursor
  d,_=request_json(base+endpoint+'?'+urllib.parse.urlencode(q),headers)
  rows.extend(d['dados']);p=d.get('paginacao') or {}
  report['sources'].append({'endpoint':endpoint,'requestId':d.get('request_id'),'generatedAt':d.get('gerado_em')})
  if not p.get('tem_mais'):return rows
  cursor=p.get('cursor_proximo')
  if not cursor or cursor in seen:raise SourceError('Paginação incompleta.')
  seen.add(cursor)
 raise SourceError('Paginação excedida.')
try:
 schema,_=request_json(base+'openapi.json',headers)
 report['schemaPaths']=list(schema.get('paths',{}))
 # Schema contains no account data or credentials; keep relevant model definitions only.
 report['supportSchemaFields']=[{'schema':k,'fields':[p for p in v.get('properties',{}) if any(t in p.lower() for t in ['suport','support','contrat','monitor','finops'])]} for k,v in schema.get('components',{}).get('schemas',{}).items() if any(any(t in p.lower() for t in ['suport','support','contrat']) for p in v.get('properties',{}))]
except SourceError as e:report['schemaError']=str(e)
clients=page('clientes/');accounts=page('contas/',{'ativa':'0'})
report['clientFields']=sorted(set().union(*(set(r) for r in clients)))
report['accountFields']=sorted(set().union(*(set(r) for r in accounts)))
allowed={'id','nome','referencias','apelidos','suporte','support','contrato','contratos','monitoramento','finops','ativo','ativa','status','servicos','serviços'}
report['clients']=[{k:v for k,v in r.items() if k in allowed} for r in clients]
# Omit AWS account IDs and owners; retain only service flags and identity.
report['accounts']=[{k:v for k,v in r.items() if k in {'cliente','ativa','monitoramento','finops','suporte','support','contrato','contratos','servicos'}} for r in accounts]
(OUT/'triskelion-escopo-suporte.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:report.get(k) for k in ['clientFields','accountFields','supportSchemaFields','schemaError']},ensure_ascii=False));print('Clientes',len(clients),'contas',len(accounts),'consultados sem escrita.')
