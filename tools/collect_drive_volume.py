"""Read-only size census; exported PDF bytes are counted and discarded, never persisted."""
from pathlib import Path
import json,time,urllib.request,urllib.parse,urllib.error
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,UTC
from smart_folder.drive_organizer import DriveClient
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'reports/fechamento-2026-11-04';OUT.mkdir(exist_ok=True)
INV=ROOT/'src/smart_folder/panel_data/inventory_latest.json'; inv=json.loads(INV.read_text()); target=OUT/'volumetria-coleta.json'
doc=json.loads(target.read_text()) if target.exists() else {'inventoryCollectedAt':inv['collectedAt'],'startedAt':datetime.now(UTC).isoformat(),'items':{}}
api=DriveClient()
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect)
def stamp():return datetime.now(UTC).isoformat()
def save():
 doc['updatedAt']=stamp(); tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=2));tmp.replace(target)
def collect(f):
 identity=f['id'];q=urllib.parse.urlencode({'fields':'id,name,mimeType,size,quotaBytesUsed,version,modifiedTime,trashed,capabilities(canDownload)','supportsAllDrives':'true'});url='https://www.googleapis.com/drive/v3/files/'+urllib.parse.quote(identity,safe='')+'?'+q
 result={'id':identity,'measuredAt':stamp()}
 for attempt in range(3):
  try:
   with opener.open(urllib.request.Request(url,headers=api.headers),timeout=40) as r:meta=json.load(r)
   result['metadata']=meta;break
  except urllib.error.HTTPError as ex:
   if ex.code in {429,500,502,503} and attempt<2:time.sleep(2**attempt);continue
   return {**result,'status':'metadata_error','httpStatus':ex.code}
  except (OSError,ValueError):
   if attempt<2:continue
   return {**result,'status':'metadata_network_error'}
 if meta.get('trashed'):return {**result,'status':'trashed'}
 mime=meta.get('mimeType','')
 if mime in {'application/vnd.google-apps.document','application/vnd.google-apps.presentation','application/vnd.google-apps.spreadsheet'}:
  export='https://www.googleapis.com/drive/v3/files/'+urllib.parse.quote(identity,safe='')+'/export?mimeType=application%2Fpdf'
  for attempt in range(3):
   try:
    count=0
    with opener.open(urllib.request.Request(export,headers=api.headers),timeout=65) as r:
     contenttype=r.headers.get('Content-Type','')
     if not contenttype.lower().startswith('application/pdf'):return {**result,'status':'unexpected_export_type'}
     while chunk:=r.read(128*1024):count+=len(chunk)
    return {**result,'status':'measured','bytes':count,'method':'export_pdf_census','exportMimeType':'application/pdf'}
   except urllib.error.HTTPError as ex:
    if ex.code in {429,500,502,503} and attempt<2:time.sleep(2**attempt);continue
    return {**result,'status':'export_error','httpStatus':ex.code}
   except OSError:
    if attempt<2:continue
    return {**result,'status':'export_network_error'}
 if mime.startswith('application/vnd.google-apps.'):
  return {**result,'status':'unsupported_google_type'}
 if meta.get('size') is not None:return {**result,'status':'measured','bytes':int(meta['size']),'method':'drive_size'}
 return {**result,'status':'size_missing'}
files=[f for f in inv['files'] if f['id'] not in doc['items']]
print('Coleta pendente:',len(files),'de',len(inv['files']),flush=True)
with ThreadPoolExecutor(max_workers=6) as pool:
 futures={pool.submit(collect,f):f['id'] for f in files}
 for i,future in enumerate(as_completed(futures),1):
  key=futures[future]
  try:doc['items'][key]=future.result()
  except Exception:doc['items'][key]={'id':key,'status':'unexpected_error','measuredAt':stamp()}
  if i%25==0:save();print('Processados',len(doc['items']),'/',len(inv['files']),flush=True)
save();print('Coleta concluída; medidos',sum(x.get('status')=='measured' for x in doc['items'].values()),flush=True)
