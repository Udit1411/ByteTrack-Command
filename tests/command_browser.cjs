// Optional full browser check for an existing Playwright + Chromium environment.
// Use a disposable local server with an empty BT_DATA directory.
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
  const executablePath=process.env.CHROMIUM_EXECUTABLE;
  const b=await chromium.launch({headless:true,...(executablePath?{executablePath}:{})});
  try{
    const p=await b.newPage({viewport:{width:1440,height:900}}),errors=[];
    p.on('pageerror',e=>errors.push(e.message));
    await p.goto(process.argv[2]||'http://127.0.0.1:8001/command/');
    await p.waitForSelector('#routes button');
    const seen=new Set();
    for(const scenario of await p.locator('#scenario option').evaluateAll(options=>options.map(o=>o.value))){
      await p.selectOption('#scenario',scenario);
      seen.add(await p.locator('#atlas').evaluate(c=>c.toDataURL()));
    }
    assert.equal(seen.size,12);
    await p.selectOption('#scenario','escalation');await p.click('#start');
    await p.getByRole('button',{name:'Approve simulated action'}).click({timeout:16000});
    await p.waitForFunction(()=>document.querySelector('#dispatch').textContent.includes('approved simulation'));
    await p.waitForFunction(()=>document.querySelector('#runstatus').textContent==='complete');
    await p.fill('#question','after hours loiter');await p.locator('#query button').click();
    await p.locator('#citations .citation').first().click();
    assert.match(await p.locator('#replay-label').innerText(),/Frame 8 /);
    assert(!/CRITICAL/.test(await p.locator('#alerts').innerText()));
    await p.locator('#live').click();
    assert.match(await p.locator('#alerts').innerText(),/CRITICAL/);
    for(const width of [1440,1024,820,390,320]){
      await p.setViewportSize({width,height:880});
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Overflow at '+width);
    }
    assert.deepEqual(errors,[]);console.log('Browser PASS: all maps, approval, escalation, citation, history and responsive widths.');
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
