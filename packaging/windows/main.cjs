const { app, BrowserWindow, dialog, Menu, shell } = require('electron');
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const { createInterface } = require('node:readline');
const path = require('node:path');
const { installUpdateMenu } = require('./desktop-updates.cjs');

let server;
let window;
let quitting = false;
const isWindows = process.platform === 'win32';

function fail(message) {
  if (quitting) return;
  dialog.showErrorBox('Documenta Works', message);
  app.quit();
}

function requestLocalJson(method, url, { headers = {}, body = null, timeout = 2000 } = {}) {
  return new Promise((resolve, reject) => {
    const payload = body === null ? null : JSON.stringify(body);
    const reqHeaders = { ...headers };
    if (payload !== null) {
      reqHeaders['Content-Type'] = 'application/json';
      reqHeaders['Content-Length'] = Buffer.byteLength(payload, 'utf8');
    }
    const req = http.request(url, { method, headers: reqHeaders, timeout }, res => {
      let data = '';
      res.setEncoding('utf8');
      res.on('data', chunk => { data += chunk; });
      res.on('end', () => {
        try {
          resolve({ status: res.statusCode || 0, body: data ? JSON.parse(data) : null });
        } catch {
          resolve({ status: res.statusCode || 0, body: null });
        }
      });
    });
    req.on('timeout', () => { req.destroy(new Error('timeout')); });
    req.on('error', reject);
    if (payload !== null) req.write(payload);
    req.end();
  });
}

function showApp(url, chatApi = null) {
  const origin = url.origin;
  let allowClose = false;
  let checkingClose = false;
  window = new BrowserWindow({
    title: 'Documenta Works',
    icon: path.join(process.resourcesPath, 'app', 'documenta-works.png'),
    width: 1200,
    height: 840,
    minWidth: 360,
    minHeight: 500,
    show: false,
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false },
  });
  window.webContents.session.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
  window.webContents.session.setPermissionCheckHandler(() => false);

  function openExternal(address) {
    if (new URL(address).protocol === 'https:') {
      shell.openExternal(address).catch(() => {
        dialog.showErrorBox('Documenta Works', 'Não foi possível abrir o link no navegador.');
      });
    }
  }

  window.webContents.on('will-frame-navigate', event => {
    if (new URL(event.url).origin === origin) return;
    event.preventDefault();
    if (event.isMainFrame) openExternal(event.url);
  });
  window.webContents.on('will-redirect', event => {
    if (new URL(event.url).origin !== origin) event.preventDefault();
  });
  window.webContents.setWindowOpenHandler(({ url: address }) => {
    if (new URL(address).origin === origin) {
      window.loadURL(address).catch(() => fail('A página local não respondeu.'));
    } else {
      openExternal(address);
    }
    return { action: 'deny' };
  });
  window.on('close', event => {
    if (quitting || allowClose || !chatApi) return;
    event.preventDefault();
    if (checkingClose) return;
    checkingClose = true;
    (async () => {
      try {
        const res = await requestLocalJson('GET', chatApi.statusUrl, { timeout: 1500 });
        const st = res.status === 200 ? res.body : null;
        if (!st || !st.hasUnsavedChanges) {
          allowClose = true;
          window.close();
          return;
        }
        const choice = await dialog.showMessageBox(window, {
          type: 'question',
          buttons: ['Salvar e sair', 'Sair sem salvar', 'Cancelar'],
          defaultId: 0,
          cancelId: 2,
          noLink: true,
          title: 'Documenta Works',
          message: 'Deseja salvar o chat atual antes de sair?',
          detail: st.busy
            ? 'O assistente ainda está respondendo. Para salvar com a resposta completa, cancele e aguarde concluir.'
            : 'Se você não salvar, esta conversa será descartada ao fechar o aplicativo.',
        });
        if (choice.response === 0) {
          const saved = await requestLocalJson('POST', chatApi.saveUrl, {
            headers: {
              Origin: origin,
              'X-Documenta-Session': chatApi.sessionToken,
            },
            body: {},
            timeout: 4000,
          });
          if (saved.status === 200 && saved.body?.saved) {
            allowClose = true;
            window.close();
          } else {
            const msg = saved.body?.error === 'busy'
              ? 'O assistente ainda está respondendo. Aguarde concluir ou interrompa antes de salvar.'
              : 'Não foi possível salvar o chat atual. A janela foi mantida aberta.';
            dialog.showErrorBox('Documenta Works', msg);
          }
        } else if (choice.response === 1) {
          allowClose = true;
          window.close();
        }
      } catch {
        allowClose = true;
        window.close();
      } finally {
        checkingClose = false;
      }
    })();
  });
  window.once('ready-to-show', () => window.show());
  installUpdateMenu({ app, Menu, dialog, shell, getWindow: () => window });
  window.loadURL(url.href).catch(() => fail('O servidor local não respondeu.'));
}

function resolveCaBundle(runtime) {
  const candidates = [
    '/etc/ssl/certs/ca-certificates.crt',
    '/etc/pki/tls/certs/ca-bundle.crt',
    '/etc/ssl/ca-bundle.pem',
    '/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem',
    path.join(runtime, 'lib', 'python3.12', 'site-packages', 'certifi', 'cacert.pem'),
  ];
  return candidates.find(candidate => fs.existsSync(candidate)) || null;
}

function startServer() {
  const runtime = path.join(process.resourcesPath, 'python');
  const embeddedLinuxPython = path.join(runtime, 'bin', 'python3.12');
  const useEmbeddedLinux = !isWindows && fs.existsSync(embeddedLinuxPython);
  const python = isWindows
    ? path.join(runtime, 'python.exe')
    : (useEmbeddedLinux ? embeddedLinuxPython : '/usr/bin/python3.12');
  const entryPoint = (isWindows || useEmbeddedLinux)
    ? ['-m', 'documenta_works.cli']
    : [path.join(runtime, 'run.py')];
  const env = { ...process.env, DOCUMENTA_DESKTOP_APP: '1' };
  if (useEmbeddedLinux && !env.SSL_CERT_FILE) {
    const caBundle = resolveCaBundle(runtime);
    if (caBundle) env.SSL_CERT_FILE = caBundle;
  }
  server = spawn(python, ['-X', 'utf8', '-u', '-I', ...entryPoint, 'chat-web', '--no-browser'], {
    cwd: app.getPath('userData'),
    env,
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const deadline = setTimeout(() => fail('O servidor local demorou para iniciar.'), 45000);
  const errorLog = fs.createWriteStream(path.join(app.getPath('userData'), 'python-stderr.log'), {
    flags: 'a',
    mode: 0o600,
  });
  errorLog.on('error', () => {
    server.stderr.unpipe(errorLog);
    server.stderr.resume();
  });
  server.stderr.pipe(errorLog);
  server.once('error', () => {
    clearTimeout(deadline);
    fail('Não foi possível iniciar o runtime incluído.');
  });
  server.once('exit', () => {
    clearTimeout(deadline);
    fail('O servidor local encerrou. Abra o Documenta Works novamente.');
  });
  const lines = createInterface({ input: server.stdout });
  lines.on('line', line => {
    const address = line.match(/^Configuração local: (http:\/\/127\.0\.0\.1:\d+\/[\w-]+\/chat\/)$/);
    if (!address || window || quitting) return;
    clearTimeout(deadline);
    const chatUrl = new URL(address[1]);
    const overviewUrl = new URL('../', chatUrl);
    const statusUrl = new URL('../status', chatUrl);
    const sessionToken = chatUrl.pathname.split('/').filter(Boolean)[0] || '';
    const chatApi = {
      statusUrl: new URL('close-check', chatUrl),
      saveUrl: new URL('save', chatUrl),
      sessionToken,
    };
    let opened = false;
    const open = target => {
      if (opened || window || quitting) return;
      opened = true;
      showApp(target, chatApi);
    };
    const req = http.get(statusUrl, { timeout: 2500 }, res => {
      let body = '';
      res.setEncoding('utf8');
      res.on('data', chunk => { body += chunk; });
      res.on('end', () => {
        try {
          const st = JSON.parse(body);
          open(st.readyForChat ? chatUrl : overviewUrl);
        } catch {
          open(overviewUrl);
        }
      });
    });
    req.on('timeout', () => { req.destroy(); open(overviewUrl); });
    req.on('error', () => open(overviewUrl));
  });
}

if (app.requestSingleInstanceLock()) {
  app.on('second-instance', () => {
    if (window?.isMinimized()) window.restore();
    window?.focus();
  });
  app.on('before-quit', () => {
    quitting = true;
    if (isWindows && server?.pid && server.exitCode === null && server.signalCode === null) {
      const taskkill = path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'taskkill.exe');
      spawnSync(taskkill, ['/pid', String(server.pid), '/t', '/f'], {
        windowsHide: true, timeout: 4000,
      });
    }
    if (server?.pid && server.exitCode === null && server.signalCode === null) {
      server.kill();
    }
  });
  app.on('window-all-closed', () => app.quit());
  app.whenReady().then(() => {
    Menu.setApplicationMenu(null);
    startServer();
  });
} else {
  app.quit();
}
