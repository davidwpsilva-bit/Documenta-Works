const fs = require('node:fs/promises');
const { createReadStream } = require('node:fs');
const { createHash } = require('node:crypto');
const path = require('node:path');

function parts(version) {
  if (typeof version !== 'string' || !/^(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})$/.test(version)) {
    throw new Error('invalid_version');
  }
  return version.split('.').map(Number);
}

async function checkUpdate(directory, current, platform, arch) {
  const handle = await fs.open(path.join(directory, 'latest.json'), 'r');
  let feed;
  try {
    const buffer = Buffer.alloc(16385);
    const { bytesRead } = await handle.read(buffer);
    if (bytesRead >= buffer.length) throw new Error('invalid_feed');
    feed = JSON.parse(buffer.subarray(0, bytesRead).toString('utf8'));
  } finally {
    await handle.close();
  }
  if (feed?.schemaVersion !== 1) throw new Error('invalid_feed');
  const installed = parts(current);
  const available = parts(feed.version);
  const difference = available.map((value, index) => value - installed[index]).find(value => value !== 0);
  if (!difference || difference < 0) return null;
  const entry = feed.installers?.[platform + '-' + arch];
  if (!entry) return null;
  const suffix = { win32: '.exe', linux: '.deb' }[platform];
  if (!suffix || typeof entry.file !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$/.test(entry.file)
      || !entry.file.endsWith(suffix) || typeof entry.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(entry.sha256)) {
    throw new Error('invalid_installer');
  }
  const installer = path.join(directory, entry.file);
  if (!(await fs.lstat(installer)).isFile()) throw new Error('invalid_installer');
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(installer)) hash.update(chunk);
  if (hash.digest('hex') !== entry.sha256) throw new Error('integrity_error');
  return { version: feed.version, installer };
}

function installUpdateMenu({ app, Menu, dialog, shell, getWindow }) {
  const config = path.join(app.getPath('userData'), 'desktop-update-folder.txt');
  let checking = false;
  async function selectFolder() {
    const result = await dialog.showOpenDialog(getWindow(), {
      title: 'Selecione a pasta oficial de atualizações do Documenta Works',
      properties: ['openDirectory'],
    });
    if (result.canceled) return null;
    const folder = result.filePaths[0];
    await fs.mkdir(path.dirname(config), { recursive: true });
    await fs.writeFile(config, folder, { mode: 0o600 });
    return folder;
  }

  async function check() {
    if (checking) return;
    checking = true;
    try {
      let folder;
      try {
        folder = await fs.readFile(config, 'utf8');
      } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        folder = await selectFolder();
      }
      if (!folder) return;
      const version = app.getVersion();
      const update = await checkUpdate(folder, version, process.platform, process.arch);
      if (!update) {
        await dialog.showMessageBox(getWindow(), {
          type: 'info', title: 'Atualizações', message: 'Nenhuma versão mais nova para este computador.',
          detail: 'Versão instalada: ' + version,
        });
        return;
      }
      const result = await dialog.showMessageBox(getWindow(), {
        type: 'info', title: 'Atualização do Documenta Works',
        message: 'Versão ' + update.version + ' disponível',
        detail: 'Versão instalada: ' + version + '. Quando o preparo atual terminar, feche o app e instale a nova versão sobre a atual.',
        buttons: ['Mostrar instalador', 'Agora não'], defaultId: 0, cancelId: 1,
      });
      if (result.response === 0) shell.showItemInFolder(update.installer);
    } catch (error) {
      const message = error.message === 'integrity_error'
        ? 'O instalador não corresponde ao arquivo publicado. Aguarde a TI republicar o pacote.'
        : 'Confira a pasta oficial de atualizações e se ela contém o arquivo latest.json.';
      dialog.showErrorBox('Não foi possível verificar a atualização', message);
    } finally {
      checking = false;
    }
  }

  Menu.setApplicationMenu(Menu.buildFromTemplate([{
    label: 'Atualizações',
    submenu: [
      { label: 'Verificar atualização do app', click: check },
      { label: 'Selecionar pasta de atualizações…', click: () => selectFolder().catch(() =>
        dialog.showErrorBox('Atualizações', 'Não foi possível salvar a pasta de atualizações.')) },
    ],
  }]));
}

module.exports = { checkUpdate, installUpdateMenu };
