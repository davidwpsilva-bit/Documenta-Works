"""Read-only recursive metadata inventory. Never moves or reads document contents."""
import json,time
from pathlib import Path
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,UTC
from smart_folder.drive_organizer import DriveClient
out=Path('/home/davidwp/smart-folder-local-only/src/smart_folder/panel_data');api=DriveClient();q=deque([(api.root,None,[])]);seen=set();files={};errors=[];start=time.monotonic();shortcuts=0
while q and len(seen)<10000 and len(files)<40000 and time.monotonic()-start<900:
 batch=[]
 while q and len(batch)<4:
  entry=q.popleft()
  if entry[0] not in seen:seen.add(entry[0]);batch.append(entry)
 def read(entry):
  try:return entry,api.children(entry[0]),None
  except Exception:return entry,[],"Accès ou API"
 with ThreadPoolExecutor(max_workers=4) as pool:
  for (fid,client,path),children,error in pool.map(read,batch):
   if error:errors.append({'folderId':fid,'reason':error});continue
   for item in children:
    if item['mimeType']=='application/vnd.google-apps.folder':q.append((item['id'],item if fid==api.root else client,path+[item['name']]))
    elif item['mimeType']=='application/vnd.google-apps.shortcut':shortcuts+=1
    else:files[item['id']]={'id':item['id'],'name':item['name'],'clientFolder':client,'path':path,'mimeType':item['mimeType'],'createdTime':item.get('createdTime'),'modifiedTime':item.get('modifiedTime'),'webViewLink':item.get('webViewLink') or 'https://drive.google.com/file/d/'+item['id']+'/view','urlSource':'drive-api' if item.get('webViewLink') else 'derived-from-fileId','version':item.get('version'),'missingFields':[field for field in ('createdTime','modifiedTime') if not item.get(field)]}
 if len(seen)%100<4:print(json.dumps({'folders':len(seen),'files':len(files),'pending':len(q)}),flush=True)
r={'collectedAt':datetime.now(UTC).isoformat(),'rootId':api.root,'scope':'Raiz Clientes - Documentação Técnica e subpastas alcançáveis; outras raízes adiadas pelo solicitante para depois da Fase 2; atalhos não seguidos.','complete':not q and not errors,'folders':len(seen),'files':list(files.values()),'shortcuts':shortcuts,'pendingFolders':len(q),'errors':errors};target=out/'inventory_latest.json';temporary=out/'inventory_latest.json.tmp';temporary.write_text(json.dumps(r,ensure_ascii=False));temporary.replace(target);print(json.dumps({'complete':r['complete'],'folders':len(seen),'files':len(files),'pending':len(q),'errors':len(errors)}),flush=True)
