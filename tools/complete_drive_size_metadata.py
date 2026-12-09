"""Complete current Drive size metadata without overwriting measured PDF exports."""
from pathlib import Path
import json,re,urllib.request,urllib.parse
from email.parser import BytesParser
from email.policy import default
from datetime import datetime,UTC
from smart_folder.drive_organizer import DriveClient
ROOT=Path(__file__).resolve().parents[1];path=ROOT/'reports/fechamento-2026-11-04/volumetria-coleta.json';doc=json.loads(path.read_text());inv=json.loads((ROOT/'src/smart_folder/panel_data/inventory_latest.json').read_text());api=DriveClient()
missing=[f for f in inv['files'] if not doc['items'].get(f['id'],{}).get('metadata',{}).get('name')]
fields='id,name,mimeType,size,quotaBytesUsed,version,modifiedTime,trashed,capabilities(canDownload)'
for start in range(0,len(missing),80):
 batch=missing[start:start+80];boundary='docworks_metadata_only';body=[]
 for i,f in enumerate(batch):
  q=urllib.parse.urlencode({'fields':fields,'supportsAllDrives':'true'});body.append(f'--{boundary}\r\nContent-Type: application/http\r\nContent-ID: <item-{i}>\r\n\r\nGET /drive/v3/files/{f["id"]}?{q} HTTP/1.1\r\n\r\n')
 body.append('--'+boundary+'--\r\n');req=urllib.request.Request('https://www.googleapis.com/batch/drive/v3',data=''.join(body).encode(),headers={**api.headers,'Content-Type':'multipart/mixed; boundary='+boundary},method='POST')
 with urllib.request.urlopen(req,timeout=90) as r:raw=r.read();ct=r.headers['Content-Type']
 msg=BytesParser(policy=default).parsebytes(('Content-Type: '+ct+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+raw)
 for part in msg.iter_parts():
  match=re.search(r'item-(\d+)',str(part.get('Content-ID','')));f=batch[int(match.group(1))];head,data=part.get_payload(decode=True).split(b'\r\n\r\n',1);status=int(head.split(b' ',2)[1]);item=doc['items'].setdefault(f['id'],{'id':f['id'],'status':'metadata_only'})
  if status==200:item['metadata']=json.loads(data);item['metadataCheckedAt']=datetime.now(UTC).isoformat()
  else:item['metadataHttpStatus']=status
 print('Metadados nativos',min(start+80,len(missing)),'/',len(missing),flush=True)
doc['updatedAt']=datetime.now(UTC).isoformat();path.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
print('Censo sizes presentes',sum(x.get('metadata',{}).get('size') is not None for x in doc['items'].values()),'/',len(inv['files']),flush=True)
