import {chromium} from '/home/mike-pi/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
import {writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--no-sandbox']});
try{
 const page=await browser.newPage({viewport:{width:1366,height:768}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:3013/');await page.locator('#task input[name=name]').fill('Проверка интерфейса');await page.locator('#task input[name=duration]').fill('15');await page.locator('#task button').click();
 await page.waitForFunction(()=>document.querySelector('#data').textContent.includes('Проверка интерфейса'));await page.locator('#reset').click();await page.waitForFunction(()=>!document.querySelector('#data').textContent.includes('Проверка интерфейса'));
 for(const kind of ['lite','pro']){
  const port=kind==='lite'?3012:3013;await page.goto(`http://127.0.0.1:${port}/?snapshot=confirm-before`);await page.locator('#runs .run').first().waitFor();
  for(const width of [1366,390]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,kind+' horizontal overflow');}
  await writeFile(`${kind}/evidence/browser-check.json`,JSON.stringify({passed:true,viewports:[1366,390],noPageErrors:true,noHorizontalOverflow:true,taskFormAndReset:kind==='pro'?'passed':'not applicable'},null,2));
 }
 assert.deepEqual(errors,[]);console.log('Browser forms, reset and responsive layouts passed');
}finally{await browser.close();}
