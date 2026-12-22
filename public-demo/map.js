'use strict';
// This module owns geographic projection, replay cut-offs and segment boundaries.
// Plans are used for framing and preview only. Recorded paths always use frame data.
const PatrolMap=(()=>{
  function project(p,b){
    if(!p||!Number.isFinite(p.longitude)||!Number.isFinite(p.latitude))return null;
    const x=(p.longitude-b.west)/(b.east-b.west),y=(b.north-p.latitude)/(b.north-b.south);
    return x>=0&&x<=1&&y>=0&&y<=1?{x,y}:null;
  }
  function valid(f){
    const p=f?.payload;
    if(!p?.fresh || (p.sync && p.sync.status!=='matched'))return false;
    const pose=p.frame?.pose;
    return !!pose && Number.isFinite(pose.latitude) && Number.isFinite(pose.longitude);
  }
  function model(frames,selected,alerts,site,allLegs=false){
    const index=selected?frames.findIndex(f=>f.id===selected):frames.length-1;
    const visible=frames.slice(0,index+1),frame=visible.at(-1);
    const segment=frame?.payload.segment;
    const markers=[],segments=[],samples=[],byId=new Map();
    let previous=null,last=null;
    for(const f of visible){
      if(previous&&previous.frame.payload.segment!==f.payload.segment){previous=null;last=null}
      if(!allLegs&&f.payload.segment!==segment){last=null;previous=null;continue}
      const point=valid(f)?project(f.payload.frame.pose,site.bounds):null;
      if(!point){
        if(valid(f))last=null;
        previous=null;
        continue;
      }
      const dt=previous?Date.parse(f.t)-Date.parse(previous.frame.t):0;
      if(previous&&f.idx===previous.frame.idx+1&&dt>0&&dt<=60000)
        segments.push({a:previous.point,b:point,segment:f.payload.segment});
      last={point,frame:f};previous=last;
      samples.push(last);byId.set(f.id,point);
    }
    for(const a of alerts){
      const history=a.history?.length?a.history:[{frame:a.frame,event:'opened',severity:a.severity}];
      for(const h of history){
        const point=byId.get(h.frame);
        if(point&&['opened','escalated'].includes(h.event))
          markers.push({point,frame:h.frame,severity:h.severity,event:h.event,kind:a.kind});
      }
    }
    const current=byId.get(frame?.id)||null;
    return {frame,current,last,segments,samples,markers,segment,verifiedCount:visible.filter(valid).length,
      location:!frame?'waiting':!valid(frame)?'unverified':current?'verified':'off-map'};
  }
  function preview(points,site){
    const samples=[],segments=[];
    for(const p of points){
      const point=project(p,site.bounds),prev=samples.at(-1);
      if(point&&prev&&prev.segment===p.segment)segments.push({a:prev.point,b:point,segment:p.segment});
      if(point)samples.push({point,segment:p.segment});
    }
    return {samples,segments,markers:[],location:'plan',current:null};
  }
  // Derive a bounded crop of the same physical site. Fit a whole route with padding.
  function viewport(points,full){
    const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
    if(full||!points.length)return {x:0,y:0,size:1};
    const xs=points.map(p=>p.x),ys=points.map(p=>p.y);
    const l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys);
    const size=clamp(Math.max((r-l)/.73,(b-t)/.69),.47,1);
    return {x:clamp((l+r-size)/2,0,1-size),y:clamp((t+b-size)/2,0,1-size),size};
  }
  function screen(p,v){return {x:(p.x-v.x)/v.size,y:(p.y-v.y)/v.size}}
  function viewFor(m,planPoints,site,full){
    const given=planPoints.map(p=>project(p,site.bounds)).filter(Boolean);
    const points=given.concat(m.samples.map(s=>s.point));
    // A single custom observation should still show its site context.
    return viewport(points,full||!given.length);
  }
  function atFrame(alerts,frames,index){
    const ids=new Set(frames.slice(0,index+1).map(f=>f.id));
    return alerts.filter(a=>ids.has(a.frame)).map(a=>{
      const history=(a.history||[]).filter(h=>ids.has(h.frame));
      const event=history.at(-1);
      return {id:a.id,frame:a.frame,zone:a.zone,kind:a.kind,history,
        message:event?.detail||'Archived incident', severity:event?.severity||'Recorded',
        lifecycle:['cleared','unverified'].includes(event?.event)?event.event:'observed'};
    });
  }
  return {project,model,valid,preview,viewport,screen,viewFor,atFrame};
})();
if(typeof module!=='undefined')module.exports=PatrolMap;
