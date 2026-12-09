const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const { createInterface } = require('node:readline');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const fixture = spawn(process.env.DOCUMENTA_TEST_PYTHON || 'python3',
  [path.join(__dirname, '../tests/chat_ui_fixture.py')], {
    env: { ...process.env, PYTHONPATH: path.join(__dirname, '../src') },
    stdio: ['ignore', 'pipe', 'inherit'],
  });

async function run() {
  const lines = createInterface({ input: fixture.stdout });
  const [chat] = await Promise.race([
    once(lines, 'line'),
    once(fixture, 'exit').then(([code]) => { throw Error('Fixture exited: ' + code); }),
  ]);
  lines.close();
  const root = new URL('../', chat).href;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  try {
    const failures = [];
    page.on('pageerror', error => failures.push(error.message));
    const status = await (await page.request.get(root + 'status')).json();
    let accountSetup = false;
    await page.route(root + 'status', route => route.fulfill({ json: {
        ...status, ...(accountSetup ? {
          configured: false, ready: false, connected: false, oauthReady: true,
          assistants: { codex: true }, setupDefaults: { assistant: 'codex' },
        } : {
          configured: true, ready: true, connected: true, oauthReady: true, reuseRoot: true,
          semanticProgress: { phase: 'partial', indexedDocuments: 1273, pendingDocuments: 79, failures: 6 },
        }),
    } }));
    const sizes = [[320, 480], [360, 500], [390, 844], [540, 430], [700, 500], [768, 600],
      [900, 540], [1099, 650], [1100, 620], [1273, 697], [1280, 720], [1920, 900]];
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height });
      for (const [screen, url, target] of [
        ['overview', root, '#workspace-title'],
        ['account', root + '#configuracao', '#settings-title'],
        ['folders', root + '#configuracao', '#settings-title'],
        ['chat', chat, '#message'],
      ]) {
        await page.goto('about:blank'); // Enter settings through its deep link on a fresh page.
        accountSetup = screen === 'account';
        await page.goto(url);
        await page.locator(target).waitFor();
        if (accountSetup) {
          await page.locator('#runtime-version').filter({ hasText: /Documenta Works 0\./ }).waitFor({ state: 'attached' });
          await page.locator('#tab2').click();
          await page.locator('#panel2').waitFor();
        }
        if (screen === 'folders') await page.locator('#tab3').click();
        await page.evaluate(() => document.fonts.ready);
        const issues = await page.evaluate(({ width, height, screen }) => {
          const issues = [];
          if (document.documentElement.scrollWidth > width) issues.push('horizontal overflow');
          for (const link of document.querySelectorAll('.app-nav .nav-item:not([hidden])')) {
            const rect = link.getBoundingClientRect();
            if (rect.left < 0 || rect.right > width + 1 || link.scrollWidth > rect.width + 2) {
              issues.push('clipped navigation: ' + link.textContent.trim());
            }
          }
          if (screen === 'account' || screen === 'folders') {
            for (const step of document.querySelectorAll('.steps .step')) {
              const button = step.getBoundingClientRect();
              const label = step.querySelector('.step-body').getBoundingClientRect();
              if (label.width < 10 || label.bottom > button.bottom + 1 || label.right > button.right + 1) {
                issues.push('step label does not fit: ' + step.querySelector('strong').textContent);
              }
            }
            const steps = document.querySelector('.steps');
            if (steps.scrollHeight > steps.clientHeight + 1) {
              issues.push('nested scrolling in setup steps');
            }
          }
          if (screen === 'account') {
            const field = document.querySelector('#email').getBoundingClientRect();
            const connect = document.querySelector('#connect').getBoundingClientRect();
            if (connect.top < field.bottom || Math.abs(connect.left - field.left) > 1) {
              issues.push('account action is misaligned with the email field');
            }
          }
          const composer = document.querySelector('.composer')?.getBoundingClientRect();
          const messages = document.querySelector('.conversation')?.getBoundingClientRect();
          if (composer && (composer.bottom > height || messages.height < 100)) {
            issues.push('clipped composer or message list');
          }
          return issues;
        }, { width, height, screen });
        failures.push(...issues.map(issue => `${width}×${height} ${screen}: ${issue}`));
      }
    }
    assert.deepEqual(failures, []);
    console.log(`PASS: overview, settings and chat at ${sizes.length} viewport sizes.`);
  } finally {
    await page.unrouteAll({ behavior: 'wait' });
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
}).finally(() => fixture.kill());
