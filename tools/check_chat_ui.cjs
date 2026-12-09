const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {spawn}=require('node:child_process');
const path=require('node:path');
const fs=require('node:fs');
const readline=require('node:readline');
const out=process.env.DOCUMENTA_UI_OUTPUT || path.resolve(__dirname,'../docs/implementation/chat-0.5.0');
fs.mkdirSync(out,{recursive:true});
const fixture=spawn(process.env.DOCUMENTA_TEST_PYTHON||'python3',[path.join(__dirname,'../tests/chat_ui_fixture.py')],
 {stdio:['ignore','pipe','inherit'],env:{...process.env,PYTHONPATH:path.resolve(__dirname,'../src')}});
const ready=new Promise((resolve,reject)=>{const lines=readline.createInterface({input:fixture.stdout});
 lines.once('line',line=>{lines.close();resolve(line)});fixture.once('error',reject);
 fixture.once('exit',code=>reject(Error('fixture exited '+code)));});
(async()=>{
 let browser;
 try{
  const url=await ready;
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  const external=[];page.on('request',req=>{if(!req.url().startsWith(new URL(url).origin))external.push(req.url())});
  await page.goto(url);await page.locator('#send').waitFor();
  await page.waitForFunction(()=>!document.querySelector('textarea').disabled);
  const input=page.locator('textarea');
  await page.locator('.suggestions button').first().click();
  if(!(await input.inputValue()))throw Error('suggestion did not fill composer');
  if(await page.locator('.message.user').count())throw Error('suggestion unexpectedly sent a prompt');
  await input.fill('Como recuperar os dados depois de apagar uma tabela?');
  await page.locator('#send').click();
  await page.locator('.sources .source').first().waitFor();
  await page.waitForFunction(()=>document.querySelector('#clear') && !document.querySelector('#clear').disabled);
  await page.waitForFunction(()=>document.querySelector('.message.assistant .message-text')?.textContent.toLowerCase().includes('restaure'));
  await page.locator('.sources a.source[href="https://docs.google.com/document/d/synthetic-doc/edit"]').first().waitFor();
  await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true});
  const desktop=await page.evaluate(()=>({width:innerWidth,document:document.documentElement.scrollWidth}));
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:path.join(out,'mobile.png'),fullPage:true});
  const mobile=await page.evaluate(()=>({width:innerWidth,document:document.documentElement.scrollWidth,
    composerBottom:document.querySelector('form').getBoundingClientRect().bottom,height:innerHeight}));
  if(desktop.document>desktop.width||mobile.document>mobile.width)throw Error('horizontal overflow');
  if(mobile.composerBottom>mobile.height)throw Error('composer outside viewport');
  await page.locator('#clear').click();
  await page.waitForFunction(()=>document.querySelectorAll('.message').length===0);
  await input.fill('<img src=x onerror="window.CHAT_XSS=1"> Como recuperar dados?');
  await page.locator('#send').click();
  await page.locator('.message.user').waitFor();
  if(await page.locator('.message.user img').count() || await page.evaluate(()=>window.CHAT_XSS))throw Error('user HTML executed');
  await page.locator('#cancel').click();
  await page.waitForFunction(()=>!document.querySelector('#clear').disabled);
  if(errors.length)throw Error('page errors: '+errors.join('; '));
  if(external.length)throw Error('unexpected external requests');
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({desktop,mobile,errors,externalRequests:external.length,
   verifiedSource:true,suggestionsDoNotSend:true,xssBlocked:true,cancellation:true,syntheticOnly:true},null,2));
  console.log('Chat UI synthetic checks passed (desktop/mobile, source, no auto-send, XSS, cancellation).');
 }finally{if(browser)await browser.close();fixture.kill('SIGTERM');}
})().catch(error=>{console.error(error.message);process.exitCode=1;fixture.kill('SIGTERM');});
