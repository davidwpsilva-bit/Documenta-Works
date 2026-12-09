// Regression: fullscreen controls must retain their size while slide content scrolls.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || '/home/davidwp/.npm/_npx/9833c18b2d85bc59/node_modules/playwright');
(async () => {
  const browser = await chromium.launch();
  try {
    for (const viewport of [{width:1366,height:768},{width:1280,height:600},{width:390,height:844},{width:844,height:390}]) {
      const page = await browser.newPage({viewport});
      await page.goto('http://127.0.0.1:8886/?module=phase1-slides');
      await page.locator('[data-fullscreen]').click();
      await page.waitForFunction(() => !!document.fullscreenElement);
      for (let slide=0;slide<8;slide++) {
        await page.locator(`[data-slide="${slide}"]`).click();
        const issue = await page.evaluate(() => {
          const deck=document.fullscreenElement,nav=deck.querySelector('.phase1-chapters'),stage=deck.querySelector('.phase1-stage'),footer=deck.querySelector('footer');
          const nr=nav.getBoundingClientRect(),sr=stage.getBoundingClientRect(),fr=footer.getBoundingClientRect();
          const rects=[...nav.querySelectorAll('button')].map(b=>b.getBoundingClientRect());
          if(rects.some(r=>r.height<40 || r.top<nr.top || r.bottom>nr.bottom))return 'Chapter buttons compressed';
          if(sr.bottom>fr.top+1)return 'Content behind footer';
          if(fr.bottom>innerHeight+1)return 'Footer outside viewport';
          if(stage.scrollHeight>stage.clientHeight && !['auto','scroll'].includes(getComputedStyle(stage).overflowY))return 'Content not scrollable';
          if(deck.scrollWidth>innerWidth+1)return 'Horizontal overflow';
          return null;
        });
        assert.equal(issue,null,`${viewport.width}x${viewport.height} slide ${slide+1}: ${issue}`);
        await page.locator('.phase1-stage').evaluate(el=>el.scrollTop=el.scrollHeight);
        await page.locator('[data-next]').isVisible();
      }
      await page.locator('[data-slide="4"]').click();
      await page.screenshot({path:`/tmp/phase1-fullscreen-${viewport.width}.png`});
      await page.locator('[data-fullscreen]').click();
      await page.waitForFunction(() => !document.fullscreenElement);
      await page.close();
    }
    console.log('32 fullscreen slide/viewport checks passed; enter/exit fullscreen passed.');
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exit(1);});
