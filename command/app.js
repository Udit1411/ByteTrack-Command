'use strict';
const $=id=>document.getElementById(id);
const text=(id,value)=>{$(id).textContent=value};
const show=(id,on)=>{$(id).hidden=!on};
const make=(tag,value,cls)=>{
  const el=document.createElement(tag);
  if(value!==undefined)el.textContent=value;
  if(cls)el.className=cls;
  return el;
};
const stamp=t=>t?.slice(11,19)||'';
const counted=(n,one,many=one+'s')=>n+' '+(n===1?one:many);
const pretty=s=>(s||'').replaceAll('_',' ');
const notice=message=>{$('error').dataset.poll='';text('error',message);show('error',!!message)};
const offline=typeof RECORDINGS!=='undefined';
const sid=()=>state?.patrols.find(p=>p.id===selection);
const running=()=>state?.patrols.find(p=>p.status==='running');
const title=id=>catalog?.scenarios[id]?.title||pretty(id);
const actualIndex=()=>cursor??((state?.frames.length||0)-1);
const setPressed=(el,value)=>el.setAttribute('aria-pressed',String(value));
function button(label,action,cls){
  const b=make('button',label,cls);b.type='button';b.onclick=action;return b;
}
function option(label,value){const o=make('option',label);o.value=value;return o}
function empty(el,message){el.append(make('p',message,'hint'))}

let state=null,selection=null,catalog=null,scenario='escalation',section=0,previewMode=true,full=false;
let cursor=null,timer=null,requestVersion=0,queryVersion=0,topic=null,launching=false;
let base=null,rendered=null,model=null,view=null,historyKey='',serverKey='',polling=false;
const busyDecisions=new Set();
const routeButtons=new Map();

async function api(path,body){
  if(offline)throw Error('Offline recording. Open the local server for this feature.');
  const response=await fetch('/api/command'+path,{cache:'no-store',...(body===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
  if(!response.ok){
    const d=await response.json().catch(()=>({}));
    throw Error(typeof d.detail==='string'?d.detail:'Request failed ('+response.status+')');
  }
  return response.json();
}
function clearSearch(){
  ++queryVersion;topic=null;text('answer','');$('citations').replaceChildren();$('question').value='';
}
function stopPlayback(){if(timer!==null)clearInterval(timer);timer=null}
function resetView(){
  stopPlayback();cursor=null;full=false;section=0;$('filter').value='all';clearSearch();notice('');
}
function planForView(){
  const plan=catalog.scenarios[scenario];
  if(!plan)return null;
  if(previewMode)return section===-1?{id:'all',start:0,count:plan.points.length,aggregate:true}:plan.sections[section];
  const phase=state?.frames[actualIndex()]?.payload.segment;
  return plan.sections.find(s=>s.id===phase)||null;
}
function pointsForView(){
  const leg=planForView();
  return leg?catalog.scenarios[scenario].points.slice(leg.start,leg.start+leg.count):[];
}
function prepareCatalog(){
  $('scenario').replaceChildren();$('routes').replaceChildren();
  for(const [id,plan] of Object.entries(catalog.scenarios)){
    $('scenario').append(option(plan.title,id));
    const tile=button(undefined,()=>choose(id,true),'route');
    const canvas=make('canvas');canvas.width=288;canvas.height=66;
    canvas.setAttribute('aria-hidden','true');
    const c=canvas.getContext('2d');c.lineWidth=2.8;c.lineCap='round';c.lineJoin='round';
    const paths=plan.sections.map(s=>plan.points.slice(s.start,s.start+s.count));
    for(const path of paths){
      const pts=path.map(p=>PatrolMap.project(p,catalog.site.bounds));
      const xs=pts.map(p=>p.x),ys=pts.map(p=>p.y);
      const x0=Math.min(...xs),y0=Math.min(...ys);
      const factor=Math.min(252/(Math.max(...xs)-x0),46/(Math.max(...ys)-y0));
      const x=p=>144+(p.x-(x0+Math.max(...xs))/2)*factor;
      const y=p=>33+(p.y-(y0+Math.max(...ys))/2)*factor;
      c.strokeStyle=paths.length>1?'#92b5c36e':'#92b5c3';c.beginPath();
      for(const [i,p] of pts.entries())i?c.lineTo(x(p),y(p)):c.moveTo(x(p),y(p));
      c.stroke();
      if(paths.length===1)for(const p of [pts[0],pts.at(-1)]){
        c.fillStyle='#ffba69';c.beginPath();c.arc(x(p),y(p),4.2,0,Math.PI*2);c.fill();
      }
    }
    tile.append(canvas,make('span',plan.title));$('routes').append(tile);routeButtons.set(id,tile);
  }
  text('route-count',routeButtons.size+' scenarios');
  $('scenario').disabled=false;$('scenario').value=scenario;
}
function choose(id,scroll=false){
  if(launching||!catalog.scenarios[id])return;
  if($('scenario').dataset.custom){$('scenario').lastElementChild.remove();$('scenario').dataset.custom=''}
  ++requestVersion;resetView();scenario=id;section=id==='all'?-1:0;previewMode=true;$('scenario').value=id;
  render();
  if(scroll)$('overview').scrollIntoView({block:'nearest'});
}
function updateHistory(){
  if(offline)return;
  const list=state?.patrols||[];
  const key=list.map(p=>p.id+p.status).join(',');
  if(key!==historyKey){
    const h=$('history');
    h.replaceChildren(option('Choose a recording',''));
    for(const p of list)h.append(option(title(p.scenario)+' · '+p.id.slice(0,6)+' · '+p.status,p.id));
    historyKey=key;
  }
  $('history').disabled=!list.length||launching;
  $('history').value=previewMode?'':selection||'';
}
function controls(){
  const current=running();
  const exists=!!sid();
  updateHistory();
  $('scenario').disabled=launching;
  $('start').disabled=launching||!!current||!catalog.scenarios[scenario];
  text('start',launching?'Starting…':current?'Patrol running':scenario==='all'?(offline?'Play full matrix':'Run full matrix'):(offline?'Play recording':'Start patrol'));
  show('picker',previewMode);show('recorded',!previewMode);show('records',!previewMode);
  show('timeline',!previewMode);show('plan-info',previewMode);show('pin-label',!previewMode);
  show('back',exists||!!current);
  text('back',current?'View running patrol':'Return to recording');
  const diverted=current&&(previewMode||current.id!==selection);
  const mock=!previewMode&&sid()?.mission_state==='return_requested_simulated'&&cursor===null;
  show('mission',diverted||mock);
  if(diverted){
    $('mission').replaceChildren(make('span',title(current.scenario)+' is running separately. '),
      button('Open running patrol',()=>openRun(current.id)));
  }else if(mock)text('mission','The simulation recorded a return-to-dock request. Playback continues for evidence review.');
  for(const [id,b] of routeButtons){setPressed(b,id===scenario);b.disabled=launching}
  setPressed($('focus'),!full);setPressed($('full'),full);
}
function phases(plan,leg){
  const el=$('legs');
  show('legs',plan?.sections.length>1&&!!leg);
  if(el.hidden)return;
  const key=[scenario,previewMode,leg.id,previewMode?0:state.frames.length].join('/');
  if(el.dataset.key===key)return;
  el.dataset.key=key;el.replaceChildren();
  if(previewMode){
    const b=button('All',()=>{section=-1;render()});
    setPressed(b,leg.aggregate===true);el.append(b);
  }
  for(const [i,s] of plan.sections.entries()){
    const b=button((s===leg)?(i+1)+' · '+title(s.id):String(i+1),()=>{
      if(previewMode){section=i;render()}else inspect(s.start);
    });
    b.title=title(s.id);b.setAttribute('aria-label','Segment '+(i+1)+' '+b.title);
    b.disabled=!previewMode&&s.start>=state.frames.length;
    setPressed(b,s.id===leg.id);el.append(b);
  }
}
function drawMap(){
  if(!model||!catalog)return;
  const canvas=$('atlas'),w=$('map').clientWidth,h=$('map').clientHeight;
  if(!w||!h)return;
  const dpr=Math.min(window.devicePixelRatio||1,2);
  if(!base){
    base=make('canvas');base.width=Atlas.W*2;base.height=Atlas.H*2;
    const c=base.getContext('2d');c.scale(2,2);Atlas.ground(c);
  }
  canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
  const c=canvas.getContext('2d');c.scale(dpr,dpr);
  const opts={aggregate:previewMode&&scenario==='all'&&section===-1,trail:$('trail').checked,zones:$('zones').checked,incidents:$('pins').checked};
  rendered=Atlas.render(c,w,h,base,catalog.site,model,view,opts);
  const layer=$('map-events');layer.replaceChildren();
  function hit(p,label,fn,cls){
    const b=button(undefined,fn,'hit '+cls);b.title=label;b.setAttribute('aria-label',label);
    b.style.left=(p.x/w*100)+'%';b.style.top=(p.y/h*100)+'%';layer.append(b);
  }
  if(!previewMode){
    const index=id=>state.frames.findIndex(f=>f.id===id);
    if(opts.trail)for(const p of rendered.points){
      const i=index(p.id);hit(p,'Inspect frame '+(i+1),()=>inspect(i),'sample');
    }
    for(const g of rendered.groups){
      const label=g.items.map(e=>pretty(e.kind)+' '+e.event+' · Frame '+(index(e.frame)+1)).join(', ');
      hit(g,'Evidence · '+label,()=>inspect(index(g.items.at(-1).frame)),'pin');
    }
  }
  const metres=(catalog.site.bounds.east-catalog.site.bounds.west)*111320*
    Math.cos((catalog.site.bounds.north+catalog.site.bounds.south)*Math.PI/360)*view.size;
  const scale=[5,10,20,50].filter(x=>x*w/metres<90).at(-1)||5;
  text('scale','≈ '+scale+' m');$('scale').style.setProperty('--ruler',scale*w/metres+'px');
  canvas.setAttribute('aria-label',[ $('map-title').textContent,$('map-badge').textContent,
    model.frame?.zone,counted(model.samples.length,'plotted camera sample'),counted(rendered.groups.length,'evidence pin')].filter(Boolean).join('. '));
}
function formatMap(plan,leg){
  const points=pointsForView();
  model=previewMode?PatrolMap.preview(points,catalog.site):
    PatrolMap.model(state.frames,state.frames[actualIndex()]?.id,state.alerts,catalog.site,full&&scenario==='all');
  view=PatrolMap.viewFor(model,points,catalog.site,full);
  $('focus').disabled=!points.length;
  text('map-title',leg&&!(full&&!previewMode&&scenario==='all')?title(leg.id):title(scenario));
  text('runstatus',previewMode?'Route preview':timer!==null?'Playing':cursor!==null?'Frame review':offline?'Recorded':sid()?.status||'Waiting');
  text('reference',previewMode?(plan.sections.length>1?'8 segments':'Planned'):
    (offline?'Saved sample':selection.slice(0,6))+(leg&&plan.sections.length>1?' · '+title(scenario):''));
  const badges={plan:'Planned route',verified:'Verified camera pose',unverified:'Location withheld',
    'off-map':'Outside map bounds',waiting:'Awaiting telemetry'};
  text('map-badge',badges[model.location]);$('map-badge').dataset.type=model.location;
  text('legend',previewMode?($('trail').checked?'Dashed line · Planned path':'Path hidden'):($('pins').checked?'Pins mark camera positions at incident frames':'Evidence pins hidden'));
  phases(plan,leg);drawMap();
  if(previewMode){
    const zones=new Set();
    for(const p of points)for(const z of catalog.site.zones)
      if(p.latitude>=z.south&&p.latitude<z.north&&p.longitude>=z.west&&p.longitude<z.east)zones.add(z.name);
    text('map-subtitle',catalog.scenarios[leg.id].description);
    const stats=[points.length+' planned samples',Array.from(zones).join(' · ')];
    if(plan.sections.length>1&&!leg.aggregate)stats.push(plan.points.length+' samples across the full patrol');
    $('plan-stats').replaceChildren(...stats.map(t=>make('span',t)));
  }
}
function timeline(f){
  const n=state.frames.length,i=actualIndex(),max=n-1;
  $('seek').max=String(Math.max(max,0));$('seek').value=String(Math.max(i,0));$('seek').disabled=n<2;
  $('prev').disabled=i<=0;$('next').disabled=i<0||i>=max;
  $('live').disabled=cursor===null;$('play').disabled=!f;
  const following=cursor===null&&sid()?.status==='running';
  text('live',sid()?.status==='running'?'Follow latest':'Latest frame');
  $('speed').disabled=following||!f;
  text('play',timer!==null||following?'Pause view':i===max?'Replay':'Play');
  text('replay-label',f?'Frame '+(i+1)+' / '+n:'Awaiting frames');
  text('time',f?stamp(f.t)+' UTC':'');
  $('seek').setAttribute('aria-valuetext',$('replay-label').textContent+' '+$('time').textContent);
  const ticks=$('ticks');ticks.replaceChildren();
  for(const frame of state.frames){
    const gap=!PatrolMap.valid(frame);
    if(!gap&&!frame.payload.transitions?.length)continue;
    const span=make('span','',gap?'gap':'incident-tick');
    span.style.left=(100*frame.idx/Math.max(1,max))+'%';ticks.append(span);
  }
}
function telemetry(f){
  const p=f?.payload,pose=PatrolMap.valid(f)?p.frame.pose:null;
  text('zone',pose?f.zone:f?'Location unverified':'Awaiting frames');
  text('join',p?.sync?.status||'—');$('join').dataset.gap=String(!pose);
  const last=model.last?.frame;
  text('pose',pose?pose.latitude.toFixed(6)+', '+pose.longitude.toFixed(6)+' · '+(p.sync?.pose_age_ms??'—')+' ms age':
    last?'Last verified fix at '+stamp(last.t)+' UTC':'No current fix');
  const readings=[['Altitude',pose?.altitude,' m'],['Battery',pose?.battery,'%'],['Wind',pose?.wind,' m/s'],['Camera ISO',pose?.iso,'']];
  $('telemetry').replaceChildren(...readings.map(([label,value,unit])=>{
    const d=make('div',label);d.append(make('b',value==null?'—':value+unit));return d;
  }));
  const detail=$('frame-detail');detail.replaceChildren();
  if(!f)return;
  detail.append(make('p',f.caption));
  for(const entity of p.frame.entities||[]){
    detail.append(make('small',[entity.kind,entity.key,entity.state,entity.color,entity.vehicle_type,
      entity.authorized==null?null:entity.authorized?'authorized':'unauthorized'].filter(Boolean).join(' · ')));
  }
  detail.append(make('small',f.id+' · Join: '+(p.sync?.status||'legacy')+' · '+(p.entity_source||'legacy')));
}
function incidentList(){
  const historical=cursor!==null;
  const alerts=historical?PatrolMap.atFrame(state.alerts,state.frames,cursor):state.alerts;
  text('incidents',alerts.length);
  text('incident-scope',historical?'Through frame '+(cursor+1):'Full patrol');
  const list=$('alerts');list.replaceChildren();
  for(const a of alerts){
    const item=make('article',undefined,'incident '+a.severity);
    item.append(make('h3',a.severity+' · '+pretty(a.kind)),make('p',a.message),
      make('small',[a.zone,pretty(a.lifecycle),pretty(a.status)].filter(Boolean).join(' · ')));
    const events=a.history?.length?a.history:[{event:'Evidence',frame:a.frame}];
    for(const h of events){
      const i=state.frames.findIndex(f=>f.id===h.frame);
      if(i<0)continue;
      const b=button(pretty(h.event)+' · F'+(i+1)+' · '+stamp(state.frames[i].t),()=>inspect(i,true));
      b.title=h.detail||h.frame;item.append(b);
    }
    if(!offline&&a.request?.status==='pending'&&!historical){
      const block=make('div',undefined,'decide');
      block.append(make('small',a.request.action+' · Simulation only'));
      for(const [label,approve] of [['Approve simulated action',true],['Reject',false]]){
        const b=button(label,()=>decide(a,approve));b.disabled=busyDecisions.has(a.request.id);block.append(b);
      }
      item.append(block);
    }
    list.append(item);
  }
  if(!alerts.length)empty(list,historical?'No incidents through this frame.':'No incident episodes recorded.');
  if(historical&&!offline&&state.dispatch.some(d=>d.status==='pending'))
    list.append(button('Return to latest for decisions',follow));
}
function observations(){
  const list=$('observations'),filter=$('filter').value;
  const key=[selection,state.frames.length,filter].join('/');
  if(list.dataset.key!==key){
    list.replaceChildren();list.dataset.key=key;
    for(const [i,f] of state.frames.entries()){
      if(filter==='gap'&&PatrolMap.valid(f)||filter==='events'&&!f.payload.transitions?.length||
        filter==='entities'&&!f.payload.frame.entities?.length)continue;
      const b=button(undefined,()=>inspect(i,true),'observation');b.dataset.index=String(i);
      b.append(make('span','F'+(i+1)+' · '+stamp(f.t),'mono'),make('span',f.caption),
        make('small',f.zone+' · '+(f.payload.sync?.status||'legacy')+' · '+f.id));
      list.append(b);
    }
    if(!list.children.length)empty(list,'No matching frames.');
  }
  for(const b of list.children)b.setAttribute('aria-current',String(Number(b.dataset.index)===actualIndex()));
}
function summary(){
  const n=state.frames.length,good=state.frames.filter(PatrolMap.valid).length;
  text('count',n);text('progress',n+' / '+(sid()?.total||0)+' in this patrol');
  text('coverage',n?Math.round(good/n*100)+'%':'—');text('ratio',good+' / '+n+' matched');
  text('latency',n?state.mean_processing_ms+' ms':'—');
  text('pending',state.dispatch.filter(d=>d.status==='pending').length);
  if(offline)return;
  for(const id of ['visits','memory','dispatch'])$(id).replaceChildren();
  for(const d of state.dispatch){
    const el=make('div',d.action,'entry');el.append(make('small',pretty(d.status)+' · '+d.frame));$('dispatch').append(el);
  }
  if(!state.dispatch.length)empty($('dispatch'),'No simulated actions.');
  for(const v of state.visits)$('visits').append(make('div',v.entity+' · '+counted(v.entries,'entry','entries')+' across '+counted(v.patrols,'patrol'),'entry'));
  for(const m of state.memory)$('memory').append(make('div',m.kind+' · '+m.entity+' · '+counted(m.observations,'observation')+' across '+counted(m.patrols,'patrol'),'entry'));
  if(!state.memory.length)empty($('memory'),'No verified entity history.');
}
function render(){
  if(!catalog)return;
  controls();formatMap(catalog.scenarios[scenario],planForView());
  if(previewMode)return;
  const f=state.frames[actualIndex()];
  timeline(f);telemetry(f);incidentList();observations();summary();
}
function inspect(index,scroll=false){
  if(!state?.frames[index])return;
  if(scenario==='all'&&cursor===null&&index!==state.frames.length-1)full=false;
  stopPlayback();cursor=index;previewMode=false;render();
  if(scroll)$('overview').scrollIntoView({block:'nearest'});
}
function follow(){stopPlayback();cursor=null;previewMode=false;if(scenario==='all')full=true;render()}
function play(){
  if(!state?.frames.length)return;
  if(timer!==null||(cursor===null&&sid()?.status==='running')){inspect(actualIndex());return}
  if(actualIndex()===state.frames.length-1&&scenario==='all')full=false;
  cursor=actualIndex()===state.frames.length-1?0:actualIndex();
  timer=setInterval(()=>{
    if(cursor<state.frames.length-1)cursor++;
    if(cursor>=state.frames.length-1){stopPlayback();cursor=null;if(scenario==='all')full=true}
    render();
  },900/(Number($('speed').value)||1));
  render();
}
function commitSnapshot(s,id){
  const old=sid();
  state=s;selection=id;
  if(!previewMode&&sid()?.scenario==='all'&&sid().status==='complete'&&cursor===null&&
    (old?.id!==id||old?.status!=='complete'))full=true;
  if(!previewMode){
    scenario=sid().scenario;
    const known=!!catalog.scenarios[scenario];
    const h=$('scenario');
    if(h.dataset.custom){h.lastElementChild.remove();h.dataset.custom=''}
    if(!known){h.append(option('Recorded · '+title(scenario),scenario));h.dataset.custom='yes'}
    h.value=scenario;
  }
  serverKey=JSON.stringify(s);
  render();
}
async function openRun(id,frameId=null){
  if(!id||launching)return;
  const token=++requestVersion;
  stopPlayback();
  try{
    const s=offline?RECORDINGS.runs[id]:await api('/state?patrol='+encodeURIComponent(id));
    if(token!==requestVersion)return;
    if(!s?.patrols.some(p=>p.id===id))throw Error('The selected recording is unavailable.');
    const index=frameId?s.frames.findIndex(f=>f.id===frameId):null;
    if(index===-1)throw Error('The cited frame is no longer available.');
    if(!frameId)resetView();
    else {++queryVersion;if(selection!==id)topic=null;full=false;$('filter').value='all';notice('')}
    cursor=index;previewMode=false;
    commitSnapshot(s,id);
    ++requestVersion;
    if(frameId)$('overview').scrollIntoView({block:'nearest'});
  }catch(e){if(token===requestVersion){notice(e.message);updateHistory()}}
}
async function refresh(force=false){
  if(offline||launching||!catalog||polling&&!force)return;
  if(force)++requestVersion;
  polling=true;
  const token=requestVersion;
  try{
    const s=await api('/state'+(selection?'?patrol='+encodeURIComponent(selection):''));
    if(token!==requestVersion)return;
    const id=selection||s.patrols[0]?.id||null;
    if($('error').dataset.poll==='yes')notice('');
    if(serverKey!==JSON.stringify(s)||force){
      if(selection&&!s.patrols.some(p=>p.id===selection)){selection=null;choose('all');return}
      if(!state&&id&&s.patrols[0]?.status==='running')previewMode=false;
      commitSnapshot(s,id);
    }
  }catch(e){
    if(token===requestVersion){notice('Unable to refresh the recording. '+e.message);$('error').dataset.poll='yes'}
  }finally{polling=false}
}
async function start(){
  if(launching||running()||!catalog?.scenarios[scenario])return;
  const name=scenario;
  if(offline){
    await openRun(name);
    if(!previewMode)play();
    return;
  }
  ++requestVersion;resetView();launching=true;controls();
  try{
    const p=await api('/patrols',{scenario:name,rate:.9});
    launching=false;await openRun(p.id);
  }catch(e){notice(e.message)}
  finally{launching=false;controls();await refresh()}
}
async function decide(a,approve){
  if(offline||previewMode||cursor!==null||busyDecisions.has(a.request.id))return;
  busyDecisions.add(a.request.id);notice('');incidentList();
  try{await api('/alerts/'+encodeURIComponent(a.id)+'/decision',{approve,request_id:a.request.id})}
  catch(e){notice(e.message)}
  finally{busyDecisions.delete(a.request.id);await refresh(true)}
}
async function ask(q){
  if(offline||previewMode||!selection||!q.trim())return;
  const token=++queryVersion;
  text('answer','Searching…');$('citations').replaceChildren();
  try{
    const data=await api('/ask',{question:q,patrol:$('scope').checked?selection:null,topic});
    if(token!==queryVersion)return;
    topic=data.scope.topic;text('answer',data.answer);
    for(const c of data.citations){
      const b=button(c.caption,()=>openRun(c.patrol,c.frame),'citation');
      b.append(make('small',c.timestamp+' · '+c.zone+' · '+c.frame),
        make('small',c.events.map(e=>pretty(e.kind)+' / '+e.event).join(', ')));
      $('citations').append(b);
    }
  }catch(e){if(token===queryVersion)text('answer',e.message)}
}
$('scope').onchange=clearSearch;
$('query').onsubmit=e=>{e.preventDefault();return ask($('question').value)};
for(const b of document.querySelectorAll('[data-q]'))b.onclick=()=>{$('question').value=b.dataset.q;return ask(b.dataset.q)};
$('scenario').onchange=()=>choose($('scenario').value);
$('history').onchange=()=> $('history').value?openRun($('history').value):choose(catalog.scenarios[scenario]?scenario:'all');
$('back').onclick=()=>openRun(running()?.id||selection);
$('preview').onclick=()=>choose(catalog.scenarios[scenario]?scenario:'all',true);
$('start').onclick=start;
$('play').onclick=play;
$('speed').onchange=()=>{if(timer!==null){stopPlayback();play()}};
$('seek').oninput=()=>inspect(Number($('seek').value));
$('prev').onclick=()=>inspect(actualIndex()-1);
$('next').onclick=()=>inspect(actualIndex()+1);
$('live').onclick=follow;
$('focus').onclick=()=>{full=false;render()};
$('full').onclick=()=>{full=true;render()};
$('filter').onchange=observations;
for(const k of ['trail','zones','pins'])$(k).onchange=()=>{if(catalog)formatMap(catalog.scenarios[scenario],planForView())};
if(typeof ResizeObserver!=='undefined')new ResizeObserver(drawMap).observe($('map'));
else window.addEventListener('resize',drawMap);
async function boot(){
  try{
    if(offline){
      document.body.classList.toggle('offline',true);
      text('environment','Offline replay');text('pending-heading','Pending at recording end');text('plan-hint','Select a route and play its recorded simulation. The full local app includes search, run history and operator decisions.');
      document.title='ByteTrack Command · Offline replay';
    }
    catalog=offline?RECORDINGS.catalog:await api('/map');
    prepareCatalog();render();
    if(!offline){
      await refresh();
      let next=0;
      setInterval(()=>{
        if(document.hidden||Date.now()<next)return;
        next=Date.now()+(running()?350:2800);
        refresh();
      },350);
    }
  }catch(e){notice('Unable to load patrol data. '+e.message);text('runstatus','Unavailable')}
}
const ready=boot();
