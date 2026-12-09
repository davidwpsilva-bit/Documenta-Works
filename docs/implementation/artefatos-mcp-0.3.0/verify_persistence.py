import json, os, subprocess, hashlib, tomllib
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
from urllib.parse import urlsplit
root=Path('/home/davidwp/smart-folder-local-only');out=root/'docs/implementation/artefatos-mcp-0.3.0';home=Path((out/'test-home-reference.txt').read_text());config=home/'.config/documenta-works';receipt=json.loads((config/'install.json').read_text());python=Path(receipt['runtime'])/'bin/python'
env={k:v for k,v in os.environ.items() if k not in {'CODEX_HOME','KIRO_HOME','CLAUDE_CONFIG_DIR','BROWSER','PYTHONPATH'}};env.update(HOME=str(home),USERPROFILE=str(home),PYTHONDONTWRITEBYTECODE='1')
context={'schemaVersion':1,'account_id':'synthetic','root_id':'synthetic-root','credential_ref':'synthetic-unavailable','assistant':'codex','assistant_mode':'cli','integration_scope':'user'}
(config/'config.json').write_text(json.dumps(context)); key=hashlib.sha256(json.dumps(['synthetic','synthetic-root']).encode()).hexdigest();inventory=home/'.local/share/documenta-works/contexts'/key/'inventory_latest.json';inventory.parent.mkdir(parents=True);inventory.write_text(json.dumps({'schemaVersion':1,'complete':True,'collectedAt':'2026-11-10T10:00:00Z','files':[{'name':'SYNTHETIC_NEVER_RETURN'}]}));before=[(config/'config.json').read_bytes(),inventory.read_bytes()]
server=subprocess.Popen([str(python),'-I','-m','documenta_works.cli','open','--no-browser'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
try:
 url=server.stdout.readline().strip().split(' ',2)[-1];opener=build_opener(ProxyHandler({}));status=json.load(opener.open(url+'status',timeout=10));assert status['configured'] and status['lastCollection']['collectedAt']=='2026-11-10T10:00:00Z';assert not status['connected'] and not status['lastCollection']['accessChecked'];assert 'SYNTHETIC_NEVER_RETURN' not in str(status)
 parsed=urlsplit(url);req=Request(url+'close',data=b'{}',headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{parsed.port}','X-Documenta-Session':parsed.path.strip('/')});assert json.load(opener.open(req,timeout=10))['accepted'];assert server.wait(timeout=10)==130
finally:
 if server.poll() is None:server.terminate();server.wait(timeout=10)
assert before==[(config/'config.json').read_bytes(),inventory.read_bytes()]
# Installed uninstaller must remove only its global registration and shortcut.
removed=subprocess.run([str(python),'-I','-m','documenta_works.cli','uninstall','--yes'],env=env,capture_output=True,text=True,timeout=30);assert removed.returncode==0
remaining=tomllib.loads((home/'.codex/config.toml').read_text());assert remaining['model']=='synthetic-personal' and remaining['mcp_servers']['other']['command']=='synthetic-other';assert 'documenta_works' not in remaining['mcp_servers'];assert not (home/'.codex/agents/documenta-works.toml').exists();assert not (home/'.local/share/applications/documenta-works.desktop').exists();assert before==[(config/'config.json').read_bytes(),inventory.read_bytes()]
result={'version':'0.3.0','installedRuntimeNewProcessLoadsSavedState':True,'noAutomaticGoogleLoginOrScan':True,'closeResponseComplete':True,'uninstallRemovesOwnGlobalEntryAgentShortcut':True,'personalSettingsAndOtherMcpPreserved':True,'savedContextAndInventoryByteIdentical':True,'runtimeRetained':python.exists(),'realReboot':False,'googleOAuth':False,'nativeWindows':False}
(out/'persistence-results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
