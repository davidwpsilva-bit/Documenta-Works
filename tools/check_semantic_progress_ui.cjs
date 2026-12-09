const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const {spawn}=require('node:child_process');const path=require('node:path');const readline=require('node:readline');
const fixture=spawn(process.env.DOCUMENTA_TEST_PYTHON||'python3',[path.join(__dirname,'../tests/chat_ui_fixture.py')],{stdio:['ignore','pipe','inherit'],env:{...process.env,PYTHONPATH:path.resolve(__dirname,'../src')}});
(async()=>{let browser;try{
 const url=await new Promise(resolve=>readline.createInterface({input:fixture.stdout}).once('line',s=>resolve(s.replace(/chat\/$/,''))));
 browser=await chromium.launch();const p=await browser.newPage({viewport:{width:1280,height:900}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 let progress={active:true,phase:'model',elapsedSeconds:3,secondsSinceUpdate:0,processed:0,total:20};
 await p.route('**/status',async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,semanticProgress:progress}})});
 await p.goto(url);await p.locator('#semantic-progress').waitFor();
 if(await p.locator('#semantic-bar').getAttribute('value')!==null)throw Error('invented progress');
 progress={...progress,phase:'embedding',processed:3,chunksDone:16,chunksTotal:48,elapsedSeconds:80,secondsSinceUpdate:50};
 await p.waitForFunction(()=>document.querySelector('#semantic-chunks').textContent.includes('16 de 48'));
 await p.locator('#semantic-progress .prep-details summary').click();
 await p.waitForFunction(()=>document.getElementById('semantic-wait').textContent.includes('Sem novo avanço'));
 await p.screenshot({path:'/tmp/documenta-progress-desktop.png',fullPage:true});
 await p.setViewportSize({width:390,height:844});
 await p.screenshot({path:'/tmp/documenta-progress-mobile.png',fullPage:true});
 if(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('overflow');
 for(const phase of ['partial','error','complete']){
  progress={...progress,active:false,phase};
  await p.waitForFunction(phase=>document.querySelector('#semantic-title').textContent===(phase==='partial'?'Continue o preparo':phase==='error'?'Preparo interrompido':'Busca pronta'),phase);
  if(await p.locator('#semantic-spinner').isVisible())throw Error('spinner never finishes');
 }
 if(errors.length)throw Error(errors.join(';'));
 console.log('PASS semantic progress: real HTTP/CSP, indeterminate model, chunk counts, stalled indication, partial/error/complete, mobile layout. Synthetic only.');
 }finally{if(browser)await browser.close();fixture.kill();}
})().catch(e=>{console.error(e);process.exitCode=1});
