'use strict';
// Run the finite sample streams in each reviewer's tab. Inputs contain no alert labels.
function createSimulator(data,clock=()=>Date.now(),storage) {
  const archive='bytetrack.demo.v2', catalog=data.catalog, flows=data.streams;
  const level={INFO:0,WARNING:1,CRITICAL:2,EMERGENCY:3};
  let runs=[],seq=0;
  const copy=x=>JSON.parse(JSON.stringify(x));
  try{
    const saved=JSON.parse(storage?.getItem(archive)||'null');
    if(saved&&Number.isSafeInteger(saved.seq)&&Array.isArray(saved.runs)&&saved.runs.every(r=>flows[r.p.scenario]&&r.frames&&r.dispatch)){
      runs=saved.runs;seq=saved.seq;
    }
  }catch{}
  function save(){try{storage?.setItem(archive,JSON.stringify({seq,runs}))}catch{}}
  function step(r,idx){
    const start=performance.now(),stream=flows[r.p.scenario],raw=stream.frames[idx],t=raw.timestamp,time=Date.parse(t);
    const fid=r.p.id+':'+String(idx).padStart(3,'0'), segment=catalog.scenarios[r.p.scenario].points[idx].segment;
    // Only samples that would have arrived by this frame's deadline can support it.
    const deadline=Date.parse(raw.arrival||t)+2000;
    const past=stream.telemetry.filter(p=>Date.parse(p.timestamp)<=time&&Date.parse(p.arrival)<=deadline);
    const candidates=new Map();
    for(const p of past){
      const captured=Date.parse(p.timestamp);
      if(time-captured>2000)continue;
      const group=candidates.get(captured)||[];
      group.push(p);candidates.set(captured,group);
    }
    let pose=null,conflict=false;
    for(const stamp of [...candidates.keys()].sort((a,b)=>b-a)){
      const group=candidates.get(stamp).sort((a,b)=>Date.parse(a.arrival)-Date.parse(b.arrival));
      const keys=['latitude','longitude','altitude','battery','wind','iso'];
      if(group.some(x=>keys.some(k=>x[k]!==group[0][k]))){conflict=true;continue}
      pose=group[0];break;
    }
    const sync={status:pose?'matched':conflict?'conflicting':past.length?'stale':'missing',pose_age_ms:pose?time-Date.parse(pose.timestamp):null};
    const z=pose?catalog.site.zones.find(b=>b.west<=pose.longitude&&pose.longitude<b.east&&b.south<=pose.latitude&&pose.latitude<b.north)?.name||'Outside mapped site':'Unverified';
    const frame={id:fid,idx,patrol:r.p.id,t,zone:z,caption:raw.caption,payload:{segment,zone:z,fresh:!!pose,
      frame:{...raw,pose},sync,entity_source:raw.entities.length?'structured':'none',transitions:[]}};
    const active=new Set(),observed={},hour=new Date(t).getUTCHours(),night=hour>=22||hour<6;
    function cancel(a){
      const d=r.dispatch.find(d=>d.incident===a.id&&d.status==='pending');
      if(d)d.status=a.status='cancelled';
      a.request=null;
    }
    function signal(kind,entity,severity,message,action,approval=false){
      const key=kind+'/'+entity;
      active.add(key);
      let a=r.alerts.find(a=>a.key===key&&a.lifecycle==='open');
      const event=a?'escalated':'opened';
      if(!a){
        a={key,id:fid+'-'+kind+'-'+entity,frame:fid,kind,entity,zone:z,lifecycle:'open',occurrences:0,history:[],status:'recorded'};
        r.alerts.unshift(a);
      }
      a.last_frame=fid;a.message=message;a.occurrences++;
      if(a.severity&&level[a.severity]>=level[severity])return;
      cancel(a);a.severity=severity;a.action=action;
      a.history.push({frame:fid,severity,event,t,detail:message});
      frame.payload.transitions.push({id:a.id,kind,event});
      if(approval||kind==='safety_fault'&&event==='opened'){
        a.status=approval?'pending':'executed_simulation';
        const d={id:fid+'-'+r.dispatch.length,incident:a.id,frame:fid,status:a.status,action};
        r.dispatch.unshift(d);
        if(approval)a.request=d;
        else r.p.mission_state='return_requested_simulated';
      }
    }
    if(!pose)signal('telemetry','drone','WARNING','Telemetry '+sync.status+'. Location withheld.','Check telemetry timing before making a location claim.');
    r.wind=pose&&pose.wind>12?r.wind+1:0;
    if(pose&&(pose.battery<25||r.wind>=2))
      signal('safety_fault','drone',pose.battery<15||r.wind>=4?'CRITICAL':'WARNING',
        'Battery '+pose.battery+'% and wind '+pose.wind+' m/s.','Simulated return-to-dock request');
    for(const e of raw.entities){
      const last=r.tracks[e.key],continuous=!!pose&&last&&last.z===z&&time-last.time<=61000;
      const since=continuous?last.since:time,minutes=(time-since)/60000;
      const entry=e.state==='entry'&&!!pose&&!(continuous&&last.inside);
      const inside=!!pose&&(e.state==='entry'||!!(continuous&&last.inside));
      if(pose)observed[e.key]={time,since,inside,z};
      if(e.kind==='person'&&night&&z==='Main gate'&&minutes>5)
        signal('loiter',e.key,minutes>=10?'CRITICAL':'WARNING','After-hours dwell of '+minutes+' minutes at the main gate.','Review the gate footage.',true);
      if(e.state==='breach')signal('breach',e.key,'CRITICAL','Perimeter breach observed from '+z+'.','Notify an operator to verify the fence.',true);
      if(e.kind==='hazard')signal('hazard',e.key,'EMERGENCY','Simulated '+e.state+' observed from '+z+'.','Request emergency review.',true);
      if(e.kind==='gate'&&night&&pose&&e.state==='open')signal('open_gate',e.key,'WARNING','Gate open after closing.','Request a gate check.',true);
      if(e.kind==='vehicle'&&e.authorized===false&&inside)
        signal('unauthorized',e.key,'WARNING','Unscheduled vehicle at the gate.','Check the access log.',true);
      if(entry&&e.kind==='vehicle'){
        (frame.payload.entries??=[]).push(e.key);
        r.entries.push(e.key);
        const count=runs.reduce((n,x)=>n+x.entries.filter(k=>k===e.key).length,0);
        if(count>=2)signal('repeat_visit',e.key,'INFO',e.key+' has '+count+' verified entries on this simulated day.','Record visit.');
      }
    }
    r.tracks=observed;
    for(const a of r.alerts)if(a.lifecycle==='open'&&!active.has(a.key)){
      cancel(a);
      a.lifecycle=!pose&&!['breach','hazard','telemetry'].includes(a.kind)?'unverified':'cleared';
      a.history.push({t,event:a.lifecycle,frame:fid,severity:a.severity,detail:'The new frame no longer supports this signal. Physical safety remains unknown.'});
    }
    r.frames.push(frame);r.totalMs+=performance.now()-start;
  }
  function advance(){
    const r=runs[0];if(r?.p.status!=='running')return;
    const count=Math.min(r.p.total,Math.floor((clock()-r.start)/r.ms)+1);
    const before=r.frames.length;
    while(r.frames.length<count)step(r,r.frames.length);
    if(r.frames.length===r.p.total){
      r.p.status='complete';
      for(const a of r.alerts)if(a.lifecycle==='open')a.lifecycle='end_of_recording';
    }
    if(before!==r.frames.length)save();
  }
  function summary(id){
    const r=runs.find(x=>x.p.id===id)||runs[0],visits=new Map(),memory=new Map();
    for(const run of runs){
      for(const k of new Set(run.entries)){
        const row=visits.get(k)||{entity:k,entries:0,patrols:0};
        row.entries+=run.entries.filter(x=>x===k).length;row.patrols++;visits.set(k,row);
      }
      const seen=new Set();
      for(const f of run.frames)if(f.payload.fresh)for(const e of f.payload.frame.entities){
        if(!['person','vehicle'].includes(e.kind))continue;
        const row=memory.get(e.key)||{entity:e.key,kind:e.kind,observations:0,patrols:0};
        row.observations++;if(!seen.has(e.key))row.patrols++;
        seen.add(e.key);memory.set(e.key,row);
      }
    }
    return copy({patrols:runs.map(r=>r.p),frames:r?.frames||[],alerts:r?.alerts||[],dispatch:r?.dispatch||[],
      visits:[...visits.values()],memory:[...memory.values()],mean_processing_ms:r?.frames.length?+(r.totalMs/r.frames.length).toFixed(3):0});
  }
  function search({question,patrol,topic}){
    const q=question.toLowerCase().trim();
    const frames=runs.filter(r=>!patrol||r.p.id===patrol).flatMap(r=>r.frames);
    const result=(answer,refs=[],key=null)=>({answer,scope:{topic:key},citations:refs.slice(0,24).map(f=>({
      caption:f.caption,frame:f.id,patrol:f.patrol,zone:f.zone,timestamp:f.t,events:f.payload.transitions}))});
    if(/\b(no|not|never|without|why|will|who|identity|safe|identify)\b/.test(q))return result('That conclusion is not established by the indexed frames.');
    const types={loiter:/\b(loiter\w*|dwell|lingering)\b/,breach:/\b(breach|intrusion)\b/,hazard:/\b(smoke|hazard)\b/,
      safety_fault:/\b(wind|battery|safety)\b/,open_gate:/open gate|gate open/,unauthorized:/unauthorized|unscheduled/,
      telemetry:/stale|telemetry|outage/,repeat_visit:/repeat|returning|entries/};
    const hits=Object.keys(types).filter(key=>types[key].test(q));
    if(hits.length>1)return result('Please ask about one incident type at a time.');
    const key=hits[0]||(/^(where|when|what happened next)\b/.test(q)&&/\b(it|that|again|next)\b/.test(q)?topic:null);
    const opened=frames.filter(f=>f.payload.transitions.some(e=>e.event==='opened'));
    if(/summar|overview/.test(q)){
      const episodes=frames.flatMap(f=>f.payload.transitions.filter(e=>e.event==='opened'));
      const kinds=[...new Set(episodes.map(e=>e.kind.replaceAll('_',' ')))];
      return result(frames.length+' indexed frames contain '+episodes.length+' incident openings'+(kinds.length?' ('+kinds.join(', ')+')':'')+'.',opened.length?opened:frames.slice(0,1));
    }
    const at=q.match(/\b(\d\d?:\d\d(?::\d\d)?)\b/);
    let rows=at?frames.filter(f=>f.t.slice(11,19).startsWith(at[1].padStart(at[1].split(':').length===2?5:8,'0'))):frames;
    const zone=/\b(?:loading )?yard\b/.test(q)?'Loading yard':/\bmain gate\b/.test(q)?'Main gate':null;
    if(zone)rows=rows.filter(f=>f.zone===zone);
    const color=q.match(/\b(blue|red|black|white|green|yellow|gray|grey|orange|silver)\b/)?.[1];
    if(color)rows=rows.filter(f=>f.payload.frame.entities.some(e=>e.color===color));
    if(/\b(trucks?|cars?|ford|f-?150|vans?|suvs?)\b/.test(q))
      return result('The index records vehicles without a verified make or body type. Search for “vehicle” instead.');
    if(/\b(entries|entered|enter|entry)\b/.test(q)&&!/(unscheduled|unauthorized|repeat|returning)/.test(q)){
      const ids=q.match(/\b[a-z]+-\d+\b/g);
      const events=rows.flatMap(f=>(f.payload.entries||[]).filter(id=>!ids||ids.includes(id)).map(id=>({id,f})));
      if(!events.length)return result('No matching verified vehicle entries in this scope.');
      const counts=new Map();
      for(const e of events)counts.set(e.id,(counts.get(e.id)||0)+1);
      return result([...counts].map(([id,n])=>id+' · '+n+' verified '+(n===1?'entry':'entries')).join('. ')+'.'+(events.length>24?' Showing 24 examples.':''),events.map(e=>e.f),'entry');
    }
    if(key==='entry')rows=rows.filter(f=>f.payload.entries?.length);
    else if(key)rows=rows.filter(f=>f.payload.transitions.some(e=>e.kind===key));
    else if(/\b(objects?|entities)\b/.test(q)){
      rows=rows.filter(f=>f.payload.frame.entities.length);
      const objects=[...new Set(rows.flatMap(f=>f.payload.frame.entities.map(e=>e.kind+' '+e.key)))];
      return result(objects.length?'Observed '+objects.join(', ')+'.':'No encoded objects in scope.',rows);
    }else{
      const exclude=new Set('where what which is are were was did the a an any i show all me when observed events event frames frame video at see in of on during there contain contains have had seen find'.split(' '));
      const words=((zone?q.replace(/\b(main gate|(?:loading )?yard)\b/g,''):q).replace(at?.[0]||'','').match(/[a-z0-9_-]+/g)||[]).filter(x=>!exclude.has(x)).map(w=>({people:'person',vehicles:'vehicle',persons:'person',}[w]||w));
      if(!words.length&&!at&&!zone)return result('Enter an object, incident type or UTC time.');
      rows=rows.filter(f=>{
        const wordsInFrame=[f.caption,f.zone,...f.payload.frame.entities.flatMap(e=>[e.key,e.kind,e.color,e.vehicle_type,e.state])].join(' ').toLowerCase().match(/[a-z0-9_-]+/g)||[];
        return words.every(w=>wordsInFrame.includes(w));
      });
    }
    if(!rows.length)return result('No matching indexed evidence in this scope.');
    rows.sort((a,b)=>Date.parse(a.t)-Date.parse(b.t));
    const f=rows[0];
    return result(rows.length+' matching frame'+(rows.length===1?'':'s')+'. First match at '+f.t.slice(11,19)+' UTC · '+f.zone+'.'+(rows.length>24?' Showing 24 examples.':''),rows,key);
  }
  return function request(path,body){
    advance();
    if(path==='/map')return catalog;
    if(path==='/patrols'){
      if(runs[0]?.p.status==='running')throw Error('A patrol is already running.');
      const name=body.scenario;
      if(!Object.hasOwn(flows,name))throw Error('Unknown scenario.');
      const p={id:'R'+String(++seq).padStart(5,'0'),scenario:name,status:'running',total:flows[name].frames.length,mission_state:'replay'};
      runs.unshift({p,start:clock(),ms:900,frames:[],entries:[],dispatch:[],alerts:[],tracks:{},wind:0,totalMs:0});
      if(runs.length>24)runs.pop();
      advance();return {id:p.id};
    }
    if(path.startsWith('/state'))return summary(path.split('patrol=')[1]);
    if(path==='/ask')return search(body);
    if(path.startsWith('/alerts/')){
      const id=decodeURIComponent(path.split('/')[2]),r=runs.find(x=>x.alerts.some(a=>a.id===id));
      const a=r?.alerts.find(a=>a.id===id),d=r?.dispatch.find(d=>d.incident===id&&d.id===body.request_id&&d.status==='pending');
      if(!d||a?.request?.id!==d.id)throw Error('This decision has expired. Review the latest evidence.');
      a.status=d.status=body.approve?'approved_simulation':'rejected';a.request=null;save();
      return {status:d.status,real_command_sent:false};
    }
    throw Error('Unsupported demo operation.');
  };
}
if(typeof module!=='undefined')module.exports=createSimulator;
