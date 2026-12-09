import json
import os
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

root = Path('/home/davidwp/smart-folder-local-only')
home = Path(tempfile.mkdtemp(prefix='dw tela teste '))
out = root / 'docs/implementation/artefatos-mcp-0.2.12'
out.mkdir(parents=True, exist_ok=True)
env = {'HOME': str(home), 'PATH': '/home/davidwp/.local/bin:/usr/bin:/bin',
       'PYTHONPATH': str(root / 'src'), 'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'}
context_file = home / 'documenta-works-setup.json'
context_file.write_text(json.dumps({'schemaVersion':1,'assistant':'codex','expectedEmail':'synthetic@example.invalid','driveRoot':'synthetic-root'}))
server = subprocess.Popen([str(root / '.venv-agent/bin/python'), '-m', 'documenta_works.browser_setup', '--no-browser', '--context', str(context_file), '--consume-context'],
                          env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
errors = []
try:
    url = server.stdout.readline().strip().split(' ', 2)[-1]
    assert url.startswith('http://127.0.0.1:')
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path='/home/davidwp/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome')
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        page.wait_for_selector('#company-form:not([hidden])')
        page.locator('#context-notice:not([hidden])').wait_for()
        assert page.locator('#email').input_value() == 'synthetic@example.invalid'
        assert page.locator('#root').input_value() == 'synthetic-root'
        assert page.locator('#assistant').input_value() == 'codex'
        assert not context_file.exists()
        page.locator('#email').fill('edited@example.invalid')
        config = {'installed': {'client_id': 'synthetic', 'client_secret': 'SYNTHETIC_PUBLIC_CONFIG',
                               'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                               'token_uri': 'https://oauth2.googleapis.com/token'}}
        page.locator('#company-file').set_input_files({'name': 'configuracao-sintetica.json', 'mimeType': 'application/json', 'buffer': json.dumps(config).encode()})
        page.get_by_role('button', name='Preparar configuração').click()
        page.locator('#company-form').wait_for(state='hidden')
        page.locator('#company-status').filter(has_text='encontrada').wait_for()
        assert page.locator('#sync').is_disabled()
        assert page.locator('#company-status').text_content().startswith('Configuração encontrada')
        assert page.locator('#email').input_value() == 'edited@example.invalid'
        page.screenshot(path=str(out / 'setup-desktop.png'), full_page=True)
        metrics = page.context.new_cdp_session(page).send('Page.getLayoutMetrics')
        assert metrics['cssContentSize']['width'] <= metrics['cssLayoutViewport']['clientWidth']
        page.route('**/status', lambda route: route.fulfill(json={'busy': True, 'connected': True, 'configured': False, 'oauthReady': True, 'oauthUrl': 'https://accounts.google.com/o/oauth2/auth?state=SYNTHETIC', 'appVersion':'0.2.12', 'ready': False, 'reuseRoot': False, 'error': False, 'message': 'Estamos preparando a busca na pasta escolhida. Seus arquivos continuam no mesmo lugar.', 'command': '', 'assistants': {'claude-code': True, 'kiro': False, 'codex': False}}))
        page.locator('#status-box[data-busy=true]').wait_for()
        page.locator('#wait-tip:not([hidden])').wait_for()
        page.locator('#google-login:not([hidden])').wait_for()
        page.context.route('https://accounts.google.com/**', lambda route: route.fulfill(status=200, content_type='text/html', body='<p>Google simulado para QA; sem login real.</p>'))
        with page.expect_popup() as opened:
            page.locator('#google-login').click()
        popup = opened.value
        popup.wait_for_load_state()
        assert popup.context is page.context
        popup.close()
        page.screenshot(path=str(out / 'setup-loading.png'), full_page=True)
        page.unroute('**/status')
        page.locator('#status-box[data-busy=false]').wait_for()
        page.set_viewport_size({'width': 390, 'height': 844})
        page.screenshot(path=str(out / 'setup-mobile.png'), full_page=True)
        metrics = page.context.new_cdp_session(page).send('Page.getLayoutMetrics')
        assert metrics['cssContentSize']['width'] <= metrics['cssLayoutViewport']['clientWidth']
        page.get_by_role('button', name='Encerrar configuração').click()
        page.locator('#status').filter(has_text='encerrada').wait_for()
        browser.close()
    code = server.wait(timeout=10)
    assert code == 130 and not errors
    records = list((home / '.local/state/documenta-works/requests').rglob('*.json'))
    assert records and json.loads(records[0].read_text())['source'] == 'setup-ui'
    assert 'SYNTHETIC_PUBLIC_CONFIG' not in ''.join(file.read_text() for file in records)
    result = {'uiVersion': '0.2.12', 'browser': 'Chromium headless on WSL2', 'desktop': '1440x1000',
              'mobile': '390x844', 'horizontalOverflow': False, 'pageErrors': errors,
              'agentDefaultsEditable':True,'contextConsumed':True,'syntheticConfigUpload': True, 'requestLoggedWithoutConfigValues': True,
              'googleLinkReusesBrowserContext': True, 'syntheticLoadingState': True, 'googleOAuth': False, 'nativeWindows': False, 'closeExit': code}
    (out / 'results.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
finally:
    if server.poll() is None:
        server.terminate()
        server.wait(timeout=10)
