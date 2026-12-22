const dashboard=require('./dashboard_harness.cjs');
const fs=require('node:fs'),assert=require('node:assert/strict'),{createCanvas}=require('@napi-rs/canvas');
(async()=>{
  const {get,run,select,seek,tick,requests,find}=await dashboard({offline:true});
  const scenarios=run('Object.keys(catalog.scenarios)'),thumbs=new Set(),recorded=new Set();
  const sheet=createCanvas(1440,6*440),g=sheet.getContext('2d');
  let total=0,gaps=0,segments=0;
  for(const [n,id] of scenarios.entries()){
    select(id);
    assert.equal(get('map-badge').textContent,'Planned route');
    assert(get('timeline').hidden&&get('recorded').hidden&&get('records').hidden);
    thumbs.add(get('atlas').toBuffer('image/png').toString('base64'));
    const x=(n%2)*720,y=Math.floor(n/2)*440;
    g.fillStyle='#161b20';g.fillRect(x,y,720,440);
    g.fillStyle='#f6f7f9';g.font='bold 18px DejaVu Sans';g.fillText(run('title(scenario)'),x+16,y+30);
    g.drawImage(get('atlas'),x,y+46);
    await get('start').onclick();
    const frames=run('state.frames'),seen=new Set();
    assert.equal(run('selection'),id);assert.equal(run('cursor'),0);
    assert(!get('timeline').hidden&&!get('recorded').hidden);
    let previous=null;
    for(const [i,f] of frames.entries()){
      if(i)tick();
      assert.equal(run('model.frame.id'),f.id);assert.equal(run('actualIndex()'),i);
      assert(get('frame-detail').textContent.includes(f.id));total++;
      const m=run('model'),pin=run('rendered.current');
      assert(m.samples.every(s=>s.frame.idx<=i&&(run('full')||s.frame.payload.segment===f.payload.segment)));
      assert(m.markers.every(s=>frames.findIndex(f=>f.id===s.frame)<=i));
      const expected=run('state.alerts').filter(a=>frames.findIndex(f=>f.id===a.frame)<=i).length;
      assert.equal(Number(get('incidents').textContent),expected);
      if(!previous||previous.payload.segment!==f.payload.segment){
        assert.equal(m.segments.length,0);segments++;
      }
      if(f.payload.fresh){
        assert(pin&&pin.x>=0&&pin.x<=720&&pin.y>=0&&pin.y<=390);
        seen.add(Math.round(pin.x)+','+Math.round(pin.y));assert.equal(get('join').textContent,'matched');
      }else{
        gaps++;assert.equal(pin,null);assert.equal(m.current,null);
        assert.equal(get('map-badge').textContent,'Location withheld');
        assert(!get('telemetry').textContent.includes('%'));
      }
      if(id==='escalation'&&i===8)assert(!get('alerts').textContent.includes('CRITICAL'));
      if(id==='outage'&&i===5)assert.equal(m.segments.length,1);
      if(id==='all'&&i%8===0)assert.equal(m.segments.length,0);
      if(process.argv[2]&&[['hazard',3],['breach',3],['escalation',11],['outage',3],['routine',4]].some(([a,b])=>id===a&&i===b))
        fs.writeFileSync(process.argv[2]+'/'+id+'.png',get('atlas').toBuffer('image/png'));
      previous=f;
    }
    recorded.add(get('atlas').toBuffer('image/png').toString('base64'));
    assert.equal(run('timer'),null);assert(seen.size>=5);
    get('play').onclick();assert.equal(run('cursor'),0);tick();get('play').onclick();
    assert.equal(run('timer'),null);assert.equal(run('cursor'),1);
    get('prev').onclick();assert.equal(run('cursor'),0);
    get('next').onclick();assert.equal(run('cursor'),1);
    get('live').onclick();assert.equal(run('cursor'),null);
    if(id==='hazard'){
      const pin=find(get('map-events'),b=>b.className==='hit pin');assert(pin);pin.onclick();assert.equal(run('cursor'),3);
      get('pins').checked=false;get('pins').onchange();assert.equal(run('rendered.groups.length'),0);
      get('pins').checked=true;get('pins').onchange();assert.equal(run('rendered.groups.length'),1);
    }
    console.log(id,frames.length,'frames,',seen.size,'distinct plotted positions,',get('coverage').textContent,'coverage');
  }
  // The combined scenario must display a separate multi-leg overview.
  assert.equal(thumbs.size,12);assert.equal(recorded.size,12);
  assert.equal(total,157);assert.equal(gaps,6);assert.equal(segments,19);assert.equal(requests(),0);
  select('all');assert.equal(get('legs').children.length,9);
  get('legs').children[4].onclick();assert.equal(get('map-title').textContent,'Smoke hazard');
  await get('start').onclick();seek(26);assert.equal(run('model.segment'),'hazard');
  get('legs').children[0].onclick();assert.equal(run('model.segment'),'routine');
  get('full').onclick();assert.equal(run('view.size'),1);
  get('focus').onclick();assert(run('view.size')<1);
  select('breach');assert.equal(get('runstatus').textContent,'Route preview');
  get('map').clientWidth=340;get('map').clientHeight=206;
  for(const id of scenarios){select(id);assert(run('rendered.points.every(p=>p.x>=0&&p.x<=340&&p.y>=0&&p.y<=206)'))}
  if(process.argv[2])fs.writeFileSync(process.argv[2]+'/plans.png',sheet.toBuffer('image/png'));
  console.log('PASS 12 scenarios, 157 frames, 19 legs, 6 withheld poses, 0 requests. Rendered 720x390 and 340x206 canvases. No browser layout test.');
})().catch(e=>{console.error(e);process.exitCode=1});
