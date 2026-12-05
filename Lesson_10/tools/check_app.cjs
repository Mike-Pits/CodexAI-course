const {chromium}=require('/home/mike-pi/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const fs=require('fs');const path=require('path');const assert=require('assert');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1100,height:800},deviceScaleFactor:1});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('file://'+root+'/pro/app/index.html');await page.waitForSelector('.message');
 const data=JSON.parse(fs.readFileSync(root+'/pro/experiment.json','utf8'));let states=[];
 for(const run of data.runs){
  await page.selectOption('#scenario',run.scenario_id);await page.selectOption('#version',run.version);
  assert.strictEqual(await page.locator('.message').count(),run.messages.length);
  const actual=await page.locator('.message>span:last-child').allTextContents();assert.deepStrictEqual(actual,run.messages.map(m=>m.text));
  assert.strictEqual((await page.locator('#total').innerText()).replace(/\s/g,''),run.evaluation.total+'/6');
  assert.strictEqual(await page.locator('.criterion-result').count(),3);
  await page.click('#show-prompt');assert.strictEqual(await page.locator('#prompt-text').textContent(),data.prompts[run.version]);await page.keyboard.press('Escape');assert.strictEqual(await page.locator('#prompt-dialog').evaluate(d=>d.open),false);
  if(run.scenario_id==='S3'){assert.strictEqual(await page.locator('#version option[value=initial]').isDisabled(),true);await page.locator('#dialogue').evaluate(e=>e.scrollTop=e.scrollHeight);}
  await page.screenshot({path:root+`/pro/screenshots/${run.scenario_id}_${run.version}.png`});
  const desktop=await page.evaluate(()=>({width:document.documentElement.scrollWidth,viewport:innerWidth,height:document.documentElement.scrollHeight,viewportHeight:innerHeight}));assert(desktop.width<=desktop.viewport,'desktop horizontal overflow');assert(desktop.height<=desktop.viewportHeight+1,'desktop must fit one screen');
  states.push({scenario:run.scenario_id,version:run.version,messages:run.messages.length,score:run.evaluation.total,desktop});
 }
 await page.selectOption('#scenario','S1');await page.selectOption('#version','initial');assert.strictEqual(await page.locator('#version option[value=initial]').isDisabled(),false);
 await page.setViewportSize({width:1366,height:720});const laptop=await page.evaluate(()=>({width:document.documentElement.scrollWidth,viewport:innerWidth,height:document.documentElement.scrollHeight,viewportHeight:innerHeight}));assert(laptop.width<=laptop.viewport);assert(laptop.height<=laptop.viewportHeight+1,'720px laptop must fit one screen');await page.screenshot({path:root+'/pro/screenshots/laptop-720.png'});
 await page.setViewportSize({width:390,height:844});const mobile=await page.evaluate(()=>({width:document.documentElement.scrollWidth,viewport:innerWidth}));assert(mobile.width<=mobile.viewport,'mobile horizontal overflow');await page.screenshot({path:root+'/pro/screenshots/mobile.png',fullPage:true});
 assert.deepStrictEqual(errors,[]);fs.writeFileSync(root+'/pro/browser-verification.json',JSON.stringify({browser:'Google Chrome via Playwright',states,laptop,mobile,page_errors:errors,checks:['all five scenario/version states','full dialogue text equality','score equality','three criteria per state','correct prompt in modal','Escape closes modal','no initial version on holdout','initial re-enabled when leaving holdout','desktop and 720px laptop one screen without overflow','mobile no horizontal overflow']},null,2));
 await browser.close();console.log('PASS: five states, exact dialogue data, scores, prompt modal, holdout guard, desktop/mobile layout');
})().catch(e=>{console.error(e);process.exit(1);});
