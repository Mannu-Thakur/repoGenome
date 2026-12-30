import { chromium, webkit } from 'playwright';
import { writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const origin = process.env.RG_UI_URL || 'http://127.0.0.1:5173';
const repositoryName = process.env.RG_REPOSITORY_NAME || 'repoGenome (GitHub)';
const engine = process.env.RG_BROWSER_ENGINE || 'chromium';
const report = process.env.RG_BROWSER_REPORT || 'live-repository-audit.json';
const checks = [];
const save = () => writeFileSync(report, JSON.stringify(checks, null, 2));
const mark = (name, detail = {}) => { checks.push({ name, status: 'PASS', ...detail }); save(); };
const browser = await (engine === 'webkit' ? webkit : chromium).launch({timeout:20000});
const context = await browser.newContext({viewport:{width:1440,height:900}});
const page = await context.newPage();
const errors = [];
const progress = [];
page.on('pageerror', e => errors.push(e.message));
page.on('websocket', socket => socket.on('framereceived', frame => {
  try {
    const data = JSON.parse(frame.payload.toString());
    if (data.type === 'job_progress') progress.push(data);
  } catch {}
}));
const api = async path => {
  const r = await context.request.get(origin + '/api/v1' + path);
  assert(r.ok(), path + ' returned ' + r.status());
  return r.json();
};
const nav = async (name, viewport) => {
  if(viewport < 769) {
    const menu = page.getByRole('button', {name:'Open Menu',exact:true});
    if(await menu.isVisible()) await menu.click();
  }
  await page.locator('.glass-sidebar').getByRole('button',{name:new RegExp('^'+name+'(?:\\s|$)')}).click({timeout:15000});
};
try {
  await page.goto(origin, {waitUntil:'domcontentloaded'});
  const repo = (await api('/repositories')).find(r=>r.name===repositoryName && r.source_type==='github');
  assert(repo?.stats?.files > 0 && repo.stats.symbols > 0, 'Real GitHub repository was not indexed');
  const base = '/repositories/' + repo.id;
  const row = page.getByRole('row').filter({hasText:repositoryName});
  await row.getByRole('button',{name:'Graph',exact:true}).click({timeout:20000});
  await page.locator('canvas').first().waitFor({timeout:20000});
  const summary = await api(base + '/graph/summary');
  assert(summary.nodes > 1000 && summary.edges > 0);
  await page.getByRole('button',{name:'Load More',exact:true}).click({timeout:20000});
  await page.getByText(new RegExp('Showing '+ summary.nodes + ' of '+ summary.nodes +' nodes')).waitFor({timeout:20000}).catch(async () => {
    assert.equal(await page.getByRole('button',{name:'Load More',exact:true}).count(),0);
  });
  mark('real graph pagination',{nodes:summary.nodes,edges:summary.edges});
  await nav('Symbols & History',1440);
  await page.getByRole('button',{name:'Commits',exact:true}).click();
  const commits = await api(base+'/git/commits');
  assert(commits.length>0);
  await page.getByText(commits[0].short_sha,{exact:true}).waitFor({timeout:15000});
  mark('persisted Git history in UI',{commits:commits.length});
  if (process.env.RG_TRIGGER_REINDEX === '1') {
    await nav('Repositories',1440);
    const old = (await api(base+'/indexes?limit=1'))[0].job_id;
    await row.getByRole('button',{name:'Re-index',exact:true}).click();
    let job;
    const until = Date.now() + 180000;
    while(Date.now()<until){
      job = (await api(base+'/indexes?limit=1'))[0];
      if(job.job_id!==old && ['completed','failed','cancelled'].includes(job.status)) break;
      await page.waitForTimeout(1500);
    }
    assert(job?.job_id!==old && job?.status==='completed');
    assert(progress.some(x=>x.job_id===job.job_id && String(x.status).toLowerCase()==='completed'), 'No real-time completion message received');
    mark('real-time websocket reindex',{events:progress.filter(x=>x.job_id===job.job_id).length, files:job.files_processed});
    await page.getByRole('button',{name:'Close Jobs Modal',exact:true}).click();
  }
  for (const width of [320,390,768,1024,1440]) {
    await page.setViewportSize({width,height:850});
    for (const name of ['Repositories','Architecture Graph','Impact Analysis','Risk Hotspots','AI Assistant','API & Data Matrix','Symbols & History','Account & Settings']) {
      await nav(name,width);
      await page.waitForTimeout(name==='Architecture Graph'?1200:350);
      const layout = await page.evaluate(() => ({
        overflow:document.documentElement.scrollWidth>innerWidth+3,
        content:Boolean(document.querySelector('main')?.innerText.trim()),
        crashed:document.querySelector('main')?.innerText.includes('Something went wrong')
      }));
      assert(!layout.overflow && layout.content && !layout.crashed, JSON.stringify({name,width,...layout}));
      assert.equal(errors.length,0,errors.join('; '));
      mark(name,{width});
    }
  }
} catch(error) {
  checks.push({status:'FAIL',error:String(error)});
  save(); process.exitCode=1;
} finally {
  await context.close();
  await browser.close();
}
console.log(JSON.stringify(checks.reduce((r,c)=>(r[c.status]=(r[c.status]||0)+1,r),{})));
