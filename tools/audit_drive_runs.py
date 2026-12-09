"""Read-only inspection of actual executed movements and created folders."""
from pathlib import Path
import json,urllib.parse
from datetime import datetime,UTC
from smart_folder.drive_organizer import DriveClient
from smart_folder.client_sources import SourceError
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fechamento-2026-11-04';OUT.mkdir(exist_ok=True)
api=DriveClient();cache={};checks={}; evidence=[]
def get(i):
 if i not in cache:
  try:cache[i]=api.request('/'+urllib.parse.quote(i,safe=''),{'fields':'id,name,mimeType,parents,trashed,version,modifiedTime,capabilities(canEdit,canMoveItemWithinDrive,canAddChildren,canTrash)'})
  except SourceError as ex:cache[i]={'id':i,'inspectionError':str(ex)}
 return cache[i]
def path(i):
 parts=[];seen=set()
 for _ in range(15):
  if i in seen:break
  seen.add(i);m=get(i);parts.append(m.get('name',i));parents=m.get('parents') or []
  if i==api.root or not parents:break
  i=parents[0]
 return ' / '.join(reversed(parts))
for kind,ident,label in [('organizer-runs','a5ba8c852fed4988b97e9e86df5a889a','Softplan'),('drive-runs','650b187fbaef4b14b30b531add4ae293','3 Corações')]:
 p=Path.home()/'.local/share/smart-folder'/kind/(ident+'.json');d=json.loads(p.read_text());planned={m['id']:m for m in d['moves']};moves=[];created=[]
 for item in d['result']['moved']:
  m=planned[item['id']];live=get(item['id']);origin=get(item['from']);dest=get(item['to']);parents=live.get('parents',[])
  safe=not live.get('inspectionError') and not origin.get('inspectionError') and not live.get('trashed') and not origin.get('trashed') and parents==[item['to']]
  capability=bool(live.get('capabilities',{}).get('canMoveItemWithinDrive') and origin.get('capabilities',{}).get('canAddChildren'))
  moves.append({**item,'name':m['name'],'originName':origin.get('name'),'originPath':path(item['from']),'destinationName':dest.get('name'),'destinationPath':path(item['to']),'current':live,'currentPath':path(item['id']),'returnLocationUnchanged':safe,'capabilitiesPermitReturn':capability,'rollbackStatus':'Retorno proposto; validar e aprovar antes de executar' if safe and capability else 'Revisar estado/permissão antes de reverter','url':'https://drive.google.com/file/d/'+item['id']+'/view'})
 for item in d['result']['created']:
  live=get(item['id']);children=[];err=None
  try:children=api.children(item['id'])
  except SourceError as ex:err=str(ex)
  created.append({**item,'path':path(item['id']),'current':live,'children':[{k:x.get(k) for k in ['id','name','mimeType']} for x in children],'listingError':err,'url':'https://drive.google.com/drive/folders/'+item['id']})
 evidence.append({'id':ident,'label':label,'journal':str(p),'createdAt':d['createdAt'],'scopeRoot':d['root'],'plannedCount':len(d['moves']),'executedMoves':moves,'createdFolders':created,'renamed':d['result'].get('renamed',[])})
 doc={'checkedAt':datetime.now(UTC).isoformat(),'readOnly':True,'runs':evidence,'objects':cache}
 (OUT/'auditoria-movimentos.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2))
 print(label,'movidos',len(moves),'pastas',len(created),'retorno sem desvio observado',sum(m['returnLocationUnchanged'] for m in moves),'com permissão',sum(m['capabilitiesPermitReturn'] for m in moves),flush=True)
print('Auditoria concluída. Nenhuma reversão executada.',flush=True)
