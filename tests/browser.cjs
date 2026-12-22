const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const [base,clip]=process.argv.slice(2);
 const browser=await chromium.launch({headless:true, executablePath:process.env.CHROMIUM_EXECUTABLE,args:['--no-sandbox']});
 try{
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(base);
 await page.locator('#video').setInputFiles(clip);
 await page.locator('#maxSeconds').fill('12');
 await page.locator('#baseline').fill('7');
 await page.locator('#dwell').fill('1');
 await page.locator('#submit').click();
 await page.locator('#completed').waitFor({state:'visible',timeout:60000});
 assert.equal(await page.locator('#framesMetric').innerText(),'48');
 assert.match(await page.locator('#anomalyInfo').innerText(),/27 normal-baseline rows/);
 assert.ok(Number(await page.locator('#eventMetric').innerText())>0);
 await page.locator('#events button').first().click();
 await page.waitForFunction(()=>document.getElementById('canvas').width===320);
 await page.locator('#q').fill('ROI');
 await page.locator('#searchForm button').click();
 await page.waitForFunction(()=>document.querySelector('#searchResults .result small')?.textContent.includes('ROI'));
 await page.locator('#searchResults .result button').first().click();
 await page.screenshot({path:process.env.SCREENSHOT||'/tmp/bytetrack-studio.png',fullPage:true});
 await page.getByRole('link',{name:'Simulation Lab'}).click();
 await page.waitForURL('**/lab/');
 await page.goBack();
 await page.locator('#jobs .job').first().click();
 await page.locator('#completed').waitFor({state:'visible'});
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'mobile viewport overflow');
 page.on('dialog',d=>d.accept());
 await page.locator('#deleteJob').click();
 await page.locator('#uploadPanel').waitFor({state:'visible'});
 assert.deepEqual(errors,[]);
 console.log('Browser PASS: upload, tracking review, anomaly, search, lab link, persistence, mobile, deletion');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
