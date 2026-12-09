const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const { checkUpdate, installUpdateMenu } = require('../packaging/windows/desktop-updates.cjs');

test('desktop update rejects older versions, wrong platforms, unsafe paths and corrupt downloads', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'documenta-updates-'));
  t.after(() => fs.rm(dir, { recursive: true, force: true }));
  const file = 'Documenta-Works-0.6.38-Windows-x64.exe';
  const payload = Buffer.from('fixture');
  const sha256 = createHash('sha256').update(payload).digest('hex');
  const installer = path.join(dir, file);
  await fs.writeFile(installer, payload);
  const update = (entry = { file, sha256 }) => fs.writeFile(path.join(dir, 'latest.json'),
    JSON.stringify({ schemaVersion: 1, version: '0.6.38', installers: { 'win32-x64': entry } }));
  await update();
  assert.deepEqual(await checkUpdate(dir, '0.6.37', 'win32', 'x64'), { version: '0.6.38', installer });
  assert.equal(await checkUpdate(dir, '0.6.38', 'win32', 'x64'), null);
  assert.equal(await checkUpdate(dir, '0.6.39', 'win32', 'x64'), null);
  assert.equal(await checkUpdate(dir, '0.6.37', 'linux', 'x64'), null);
  await update({ file: '../' + file, sha256 });
  await assert.rejects(checkUpdate(dir, '0.6.37', 'win32', 'x64'), /invalid_installer/);
  await update();
  await fs.writeFile(installer, 'tampered');
  await assert.rejects(checkUpdate(dir, '0.6.37', 'win32', 'x64'), /integrity_error/);
});

test('the update menu remembers the chosen folder and reveals the verified installer', async t => {
  if (!['win32', 'linux'].includes(process.platform)) return t.skip('desktop platform');
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'documenta-update-menu-'));
  t.after(() => fs.rm(dir, { recursive: true, force: true }));
  const file = process.platform === 'win32' ? 'fixture.exe' : 'fixture.deb';
  const installer = path.join(dir, file);
  const profile = path.join(dir, 'profile');
  await fs.writeFile(installer, 'fixture');
  await fs.writeFile(path.join(dir, 'latest.json'), JSON.stringify({
    schemaVersion: 1, version: '0.6.39',
    installers: { [process.platform + '-' + process.arch]: {
      file, sha256: createHash('sha256').update('fixture').digest('hex'),
    } },
  }));
  let menu;
  let revealed;
  installUpdateMenu({
    app: { getPath: () => profile, getVersion: () => '0.6.38' },
    Menu: { buildFromTemplate: value => value, setApplicationMenu: value => { menu = value; } },
    dialog: {
      showOpenDialog: async () => ({ canceled: false, filePaths: [dir] }),
      showMessageBox: async (_, options) => {
        assert.match(options.message, /0\.6\.39/);
        return { response: 0 };
      },
      showErrorBox: (_, message) => assert.fail(message),
    },
    shell: { showItemInFolder: item => { revealed = item; } },
    getWindow: () => ({}),
  });
  await menu[0].submenu[0].click();
  assert.equal(revealed, installer);
  assert.equal(await fs.readFile(path.join(profile, 'desktop-update-folder.txt'), 'utf8'), dir);
});
