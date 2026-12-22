const {chromium}=require("playwright"),assert=require("node:assert/strict"),path=require("node:path"),{pathToFileURL}=require("node:url");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE||undefined});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:920}}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(__dirname,"../dist/index.html")).href);
  await page.locator("#title").filter({hasText:"Routine deliveries"}).waitFor();
  assert.equal(await page.locator("#coverage").innerText(),"28 / 28");
  await page.getByRole("button",{name:/Low-confidence passage/}).click();
  assert.equal(await page.locator("#switches").innerText(),"1 → 0");
  await page.locator("#seek").fill("10");assert.match(await page.locator("#trackRows").innerText(),/recovered/);
  await page.getByRole("button",{name:/Delayed pose outage/}).click();
  await page.locator("#seek").fill("11");
  assert.equal(await page.locator("#poseStatus").innerText(),"Pose expired");
  assert.match(await page.locator("#trackRows").innerText(),/unverified/);
  assert.match(await page.locator("#eventRows").innerText(),/Pose outage/);
  await page.locator("#query").fill("telemetry expired");await page.locator("#searchForm button").click();
  assert.match(await page.locator("#searchCount").innerText(),/7 matching frames/);
  await page.locator("#results button").first().click();assert.ok(Number((await page.locator("#clock").innerText()).slice(0,-1))>=9 && Number((await page.locator("#clock").innerText()).slice(0,-1))<=15);
  await page.locator("#from").fill("20");await page.locator("#to").fill("10");await page.locator("#searchForm button").click();
  assert.equal(await page.locator("#searchCount").innerText(),"Invalid time window");
  await page.locator("#from").fill("0");await page.locator("#to").fill("27");await page.locator("#query").fill("");await page.locator("#searchForm button").click();
  await page.getByRole("button",{name:/Restricted-lane dwell/}).click();await page.locator("#seek").fill("25");assert.match(await page.locator("#eventRows").innerText(),/Lane dwell/);
  await page.screenshot({path:path.resolve(__dirname,"../dashboard-test.png")});
  await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);console.log("Browser checks passed: recovery, expired pose, evidence search, invalid time range, rule alerts and mobile width.");
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
