import json, os, subprocess, sys, tempfile, tomllib
from pathlib import Path
root=Path('/home/davidwp/smart-folder-local-only');home=Path(tempfile.mkdtemp(prefix='dw real instalação á '));bundle=Path('/tmp/documenta-global-final-installer');out=root/'docs/implementation/artefatos-mcp-0.3.0';out.mkdir(parents=True,exist_ok=True)
env={k:v for k,v in os.environ.items() if k not in {'CODEX_HOME','KIRO_HOME','CLAUDE_CONFIG_DIR','BROWSER','PYTHONPATH','PIP_EXTRA_INDEX_URL','PIP_INDEX_URL','PIP_TRUSTED_HOST'}};env.update(HOME=str(home),USERPROFILE=str(home),PYTHONDONTWRITEBYTECODE='1',PIP_CONFIG_FILE=os.devnull)
(home/'.codex').mkdir();personal='model="synthetic-personal"\n[mcp_servers.other]\ncommand="synthetic-other"\n';(home/'.codex/config.toml').write_text(personal)
log=out/'install-smoke.log'
with log.open('w') as file:
 result=subprocess.run([str(root/'.venv-agent/bin/python'),str(bundle/'bootstrap_install.py'),'--no-ui'],input='s\n',env=env,text=True,stdout=file,stderr=subprocess.STDOUT,timeout=240)
# EOF at the first Google wizard menu means components stay installed.
assert result.returncode==130, 'See sanitized install-smoke.log; no OAuth was supplied'
receipt=json.loads((home/'.config/documenta-works/install.json').read_text());runtime=Path(receipt['runtime']);python=runtime/'bin/python';assert python.exists()
config=tomllib.loads((home/'.codex/config.toml').read_text());assert config['model']=='synthetic-personal' and config['mcp_servers']['other']['command']=='synthetic-other'
entry=config['mcp_servers']['documenta_works'];assert entry['command']==str(python)
assert (home/'.codex/agents/documenta-works.toml').exists();assert (home/'.local/share/applications/documenta-works.desktop').exists()
# Verify the exact installed MCP process via its user-global configuration.
probe="""import anyio,json,sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def go():
 entry=json.loads(sys.argv[1])
 async with stdio_client(StdioServerParameters(command=entry['command'],args=entry['args'])) as (r,w):
  async with ClientSession(r,w) as s:
   await s.initialize()
   tools=(await s.list_tools()).tools
   assert {t.name for t in tools}=={'find_documents','list_clients','inventory_status'}
   result=await s.call_tool('find_documents',{'client':'Synthetic','topic':'kickoff'})
   assert 'access_unverified' in str(result)
 print('installed_stdio_three_tools_fail_closed')
anyio.run(go)
"""
for project in ['Projeto A', 'Projeto B á']:
 folder=home/project;folder.mkdir()
 p=subprocess.run([str(python),'-I','-c',probe,json.dumps(entry)],env=env,cwd=folder,capture_output=True,text=True,timeout=30)
 assert p.returncode==0

# Reopening runs the installed module without pip/setup/OAuth.
server=subprocess.Popen([str(python),'-I','-m','documenta_works.cli','open','--no-browser'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
try:
 from urllib.request import build_opener,ProxyHandler,Request
 url=server.stdout.readline().strip().split(' ',2)[-1];opener=build_opener(ProxyHandler({}));page=opener.open(url,timeout=10).read().decode();assert 'Continuar com minha configuração' in page
 from urllib.parse import urlsplit
 parsed=urlsplit(url);token=parsed.path.strip('/');req=Request(url+'close',data=b'{}',headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{parsed.port}','X-Documenta-Session':token});opener.open(req,timeout=10).read();assert server.wait(timeout=10)==130
finally:
 if server.poll() is None:server.terminate();server.wait(timeout=10)
# The same version must retain runtime/receipt and not reinstall.
before=(home/'.config/documenta-works/install.json').read_bytes()
with log.open('a') as file:
 second=subprocess.run([str(root/'.venv-agent/bin/python'),str(bundle/'bootstrap_install.py'),'--no-ui'],input='s\n',env=env,text=True,stdout=file,stderr=subprocess.STDOUT,timeout=60)
assert second.returncode in {0,2};assert before==(home/'.config/documenta-works/install.json').read_bytes()
summary={'version':'0.3.0','platform':'Linux/WSL2','realPipInstall':True,'firstExit':result.returncode,'sameVersionExit':second.returncode,'globalCodexMcpAndAgent':True,'personalServerPreserved':True,'persistentShortcut':True,'installedMcpThreeTools':True,'noGoogleFailClosed':True,'openUsesInstalledRuntime':True,'sameVersionRuntimePreserved':True,'twoUnrelatedProjectDirectories':True,'googleOAuth':False,'nativeWindows':False}
(out/'installed-results.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));(out/'test-home-reference.txt').write_text(str(home))
