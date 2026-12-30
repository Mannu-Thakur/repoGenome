import {chromium, firefox, webkit} from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import {writeFileSync} from 'node:fs';
import {resolve} from 'node:path';

const results = [];
const output = process.env.RG_BROWSER_REPORT || 'browser-audit.json';
const origin = process.env.RG_UI_URL || 'http://127.0.0.1:5173';
for (const [engine, browserType] of Object.entries({chromium, firefox, webkit})) {
  if (process.env.RG_BROWSER_ENGINE && process.env.RG_BROWSER_ENGINE !== engine) continue;
  let browser;
  try {
    browser = await browserType.launch({timeout:15000});
    for (const width of [320, 390, 768, 1024, 1440]) {
      const context = await browser.newContext({viewport:{width,height:850}});
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      try {
        await page.goto(origin, {waitUntil:'domcontentloaded', timeout:20000});
        await page.waitForSelector('.nav-item', {timeout:15000,state:'attached'});
        for (let tab=0;tab<8;tab++) {
          const started = performance.now();
          try {
            const menu = page.getByRole('button',{name:'Open Menu',exact:true});
            if(await menu.isVisible()) await menu.click();
            await page.locator('.nav-item').nth(tab).click({timeout:10000});
            await page.waitForTimeout(tab === 1 ? 1200 : 350);
            const state = await page.evaluate(() => ({
              overflow: document.documentElement.scrollWidth > innerWidth + 3,
              crashed: document.querySelector('main')?.innerText.includes('Something went wrong'),
              content: Boolean(document.querySelector('main')?.innerText.trim()),
            }));
            const row = {engine,width,tab,ms:Math.round(performance.now()-started),...state,errors:errors.splice(0)};
            if(width===390 && [0,1,4].includes(tab)){
              const audit = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
              row.axe = audit.violations.map(v=>({id:v.id,impact:v.impact,count:v.nodes.length}));
            }
            row.status = row.overflow || row.crashed || !row.content || row.errors.length ? 'FAIL':'PASS';
            results.push(row);
          } catch (error) { results.push({engine,width,tab,status:'FAIL',error:String(error)}); }
          writeFileSync(output, JSON.stringify(results,null,2));
        }
      } finally {await context.close();}
    }
  } catch(error) {results.push({engine,status:'BLOCKED',error:String(error)});}
  finally {await browser?.close();}
  writeFileSync(output, JSON.stringify(results,null,2));
}
console.log(JSON.stringify(results.reduce((acc,x)=>(acc[x.status]=(acc[x.status]||0)+1,acc),{})));
if(results.some(x=>x.status !== 'PASS')) process.exitCode=1;
