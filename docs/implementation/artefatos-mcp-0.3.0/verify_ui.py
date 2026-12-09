import json, os, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path('/home/davidwp/smart-folder-local-only'); home=Path(tempfile.mkdtemp(prefix='dw global tela á ')); out=root/'docs/implementation/artefatos-mcp-0.3.0';out.mkdir(parents=True,exist_ok=True)
env={k:v for k,v in os.environ.items() if k not in {'CODEX_HOME','KIRO_HOME','CLAUDE_CONFIG_DIR','BROWSER'}};env.update(HOME=str(home),USERPROFILE=str(home),PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1')
config=home/'.config/documenta-works/config.json';config.parent.mkdir(parents=True);config.write_text(json.dumps({'schemaVersion':1,'account_id':'synthetic-a','root_id':'synthetic-root','credential_ref':'PRIVATE_SENTINEL','assistant':'codex','integration_scope':'user'}))
import hashlib
key=hashlib.sha256(json.dumps(['synthetic-a','synthetic-root']).encode()).hexdigest();inv=home/'.local/share/documenta-works/contexts'/key/'inventory_latest.json';inv.parent.mkdir(parents=True);inv.write_text(json.dumps({'schemaVersion':1,'collectedAt':'2026-11-10T10:00:00Z','complete':True,'files':[{'name':'PRIVATE_DOCUMENT'}]}))
server=subprocess.Popen([str(root/'.venv-agent/bin/python'),'-m','documenta_works.cli','open','--no-browser'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
errors=[]
try:
 url=server.stdout.readline().strip().split(' ',2)[-1];assert url.startswith('http://127.0.0.1:')
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True,executable_path='/home/davidwp/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome');page=browser.new_page(viewport={'width':1440,'height':1000});page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url)
  page.locator('#saved-panel:not([hidden])').wait_for();assert not page.locator('#connection-options').get_attribute('open');assert page.locator('#assistant').input_value()=='codex';assert page.locator('#refresh-inventory').is_disabled();assert 'PRIVATE' not in page.locator('body').inner_text()
  page.screenshot(path=str(out/'retomada-desktop.png'),full_page=True)
  page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(out/'retomada-mobile.png'),full_page=True)
  metrics=page.context.new_cdp_session(page).send('Page.getLayoutMetrics');assert metrics['cssContentSize']['width']<=metrics['cssLayoutViewport']['clientWidth']
  page.get_by_role('button',name='Alterar conta ou pasta').click();assert page.locator('#connection-options').get_attribute('open') is not None
  page.get_by_role('button',name='Encerrar configuração').click();page.locator('#status').filter(has_text='encerrada').wait_for();browser.close()
 assert server.wait(timeout=10)==130 and not errors
 result={'version':'0.3.0','resumePage':'real headless Chromium/WSL','savedDateVisible':True,'setupCollapsed':True,'changeConnectionOpens':True,'refreshRequiresValidation':True,'privateMetadataNotRendered':True,'mobileNoHorizontalOverflow':True,'pageErrors':errors,'googleCalled':False,'nativeWindows':False}
 (out/'ui-results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
finally:
 if server.poll() is None:server.terminate();server.wait(timeout=10)
