"""Exact binary census and deterministic random sample of PDF exports per Workspace type."""
from pathlib import Path
import json,hashlib,urllib.request,urllib.parse,urllib.error,time,re
from email.parser import BytesParser
from email.policy import default
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,UTC
from smart_folder.drive_organizer import DriveClient
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fechamento-2026-11-04';path=OUT/'volumetria-coleta.json';doc=json.loads(path.read_text());inv=json.loads((ROOT/'src/smart_folder/panel_data/inventory_latest.json').read_text());api=DriveClient();native={'application/vnd.google-apps.document','application/vnd.google-apps.presentation','application/vnd.google-apps.spreadsheet'};files=inv['files'];lookup={f['id']:f for f in files}
def save():
 doc['updatedAt']=datetime.now(UTC).isoformat();t=path.with_suffix('.tmp');t.write_text(json.dumps(doc,ensure_ascii=False,indent=2));t.replace(path)
# 30 per MIME, selected by salted SHA-256 of fileId independently of sizes and completion order.
samples={mime:sorted([f['id'] for f in files if f['mimeType']==mime],key=lambda i:hashlib.sha256(('documenta-volume-20261104-v1:'+i).encode()).hexdigest())[:30] for mime in sorted(native)}
doc['sampling']={'method':'Deterministic pseudo-random rank by SHA-256(salt + fileId), 30 per MIME','salt':'documenta-volume-20261104-v1:','sampleIds':samples,'targetPerMime':30,'unit':'PDF export bytes','selectedBeforeInspectingSampleSizes':True}
missing=[f for f in files if f['mimeType'] not in native and f['id'] not in doc['items']]
fields='id,name,mimeType,size,quotaBytesUsed,version,modifiedTime,trashed,capabilities(canDownload)'
for start in range(0,len(missing),80):
 batch=missing[start:start+80];boundary='docworks_readonly_batch';body=[]
 for i,f in enumerate(batch):
  query=urllib.parse.urlencode({'fields':fields,'supportsAllDrives':'true'})
  body.append(f'--{boundary}\r\nContent-Type: application/http\r\nContent-ID: <item-{i}>\r\n\r\nGET /drive/v3/files/{f["id"]}?{query} HTTP/1.1\r\n\r\n')
 body.append('--'+boundary+'--\r\n');req=urllib.request.Request('https://www.googleapis.com/batch/drive/v3',data=''.join(body).encode(),headers={**api.headers,'Content-Type':'multipart/mixed; boundary='+boundary},method='POST')
 try:
  with urllib.request.urlopen(req,timeout=90) as r:raw=r.read();ctype=r.headers['Content-Type']
  message=BytesParser(policy=default).parsebytes(('Content-Type: '+ctype+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+raw)
  for part in message.iter_parts():
   idmatch=re.search(r'item-(\d+)',str(part.get('Content-ID','')))
   if not idmatch:raise ValueError('Missing batch ID')
   f=batch[int(idmatch.group(1))];payload=part.get_payload(decode=True);head,content=payload.split(b'\r\n\r\n',1);status=int(head.split(b' ',2)[1]);result={'id':f['id'],'measuredAt':datetime.now(UTC).isoformat()}
   if status==200:
    meta=json.loads(content);result['metadata']=meta
    if meta.get('trashed'):result['status']='trashed'
    elif meta['mimeType'].startswith('application/vnd.google-apps.'):result['status']='unsupported_google_type'
    elif meta.get('size') is not None:result.update(status='measured',bytes=int(meta['size']),method='drive_size')
    else:result['status']='size_missing'
   else:result.update(status='metadata_error',httpStatus=status)
   doc['items'][f['id']]=result
 except (OSError,ValueError,KeyError):
  for f in batch:doc['items'].setdefault(f['id'],{'id':f['id'],'status':'batch_error'})
 save();print('Metadados comuns:',min(start+80,len(missing)),'/',len(missing),flush=True)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect)
def sample(i):
 old=doc['items'].get(i,{})
 if old.get('status')=='measured' and old.get('method')=='export_pdf_census':return old
 result={'id':i,'measuredAt':datetime.now(UTC).isoformat(),'metadata':old.get('metadata',{'id':i,'mimeType':lookup[i]['mimeType']})}
 url='https://www.googleapis.com/drive/v3/files/'+i+'/export?mimeType=application%2Fpdf'
 for attempt in range(3):
  try:
   n=0
   with opener.open(urllib.request.Request(url,headers=api.headers),timeout=65) as r:
    if not r.headers.get('Content-Type','').lower().startswith('application/pdf'):return {**result,'status':'unexpected_export_type'}
    while chunk:=r.read(128*1024):n+=len(chunk)
   return {**result,'status':'measured','bytes':n,'method':'export_pdf_census','exportMimeType':'application/pdf'}
  except urllib.error.HTTPError as e:
   if e.code in {429,500,502,503} and attempt<2:time.sleep(2**attempt);continue
   return {**result,'status':'export_error','httpStatus':e.code}
  except OSError:
   if attempt<2:continue
   return {**result,'status':'export_network_error'}
ids=[i for values in samples.values() for i in values];pending=[i for i in ids if doc['items'].get(i,{}).get('method')!='export_pdf_census']
print('Exports PDF da amostra pendentes:',len(pending),'de',len(ids),flush=True)
with ThreadPoolExecutor(max_workers=6) as pool:
 futures={pool.submit(sample,i):i for i in pending}
 for j,f in enumerate(as_completed(futures),1):
  doc['items'][futures[f]]=f.result()
  if j%10==0:save();print('Amostras processadas',j,'/',len(pending),flush=True)
save();print('Concluído: tamanhos comuns e amostra nativa.',flush=True)
