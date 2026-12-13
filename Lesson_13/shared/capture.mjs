import {chromium} from '/home/mike-pi/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs';
import {mkdir,readdir} from 'node:fs/promises';
const kind=process.argv[2]||'lite',port=kind==='lite'?3012:3013;await mkdir(`${kind}/evidence/screenshots`,{recursive:true});
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--no-sandbox']});
try{const page=await browser.newPage({viewport:{width:1440,height:1100},deviceScaleFactor:1});
 for(const name of (await readdir(`${kind}/evidence`)).filter(f=>/^(confirm-before|confirm-after|reject|urgent|overload|schedule-wait|schedule-before|schedule-after|limit)\.json$/.test(f))){
 await page.goto(`http://127.0.0.1:${port}/?snapshot=${name.slice(0,-5)}`);await page.locator('#runs .run').first().waitFor();await page.screenshot({path:`${kind}/evidence/screenshots/${name.slice(0,-5)}.png`,fullPage:true});console.log(name);
 }
 await page.goto(`http://127.0.0.1:${port}/`);await page.locator('#runs .run').first().waitFor();await page.screenshot({path:`${kind}/evidence/screenshots/live.png`,fullPage:false});
 await page.setViewportSize({width:390,height:844});await page.goto(`http://127.0.0.1:${port}/?snapshot=confirm-before`);await page.locator('#runs .run').first().waitFor();await page.screenshot({path:`${kind}/evidence/screenshots/mobile.png`,fullPage:true});
}catch(e){console.error(e);process.exitCode=1;}finally{await browser.close();}
