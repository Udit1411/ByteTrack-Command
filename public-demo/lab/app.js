"use strict";
const $=id=>document.getElementById(id),lab=window.LAB;
let run=lab.runs[0],t=0,timer=null,serial=0;
const ctx=$("view").getContext("2d");
function el(tag,text,cls){const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x;}
function stop(){clearInterval(timer);timer=null;$("play").textContent="Play";}
function select(id,second=0){stop();run=lab.runs.find(x=>x.id===id);t=second;document.querySelectorAll("#scenes button").forEach(b=>{b.classList.toggle("active",b.dataset.id===id);b.setAttribute("aria-pressed",String(b.dataset.id===id));});$("title").textContent=run.name;$("description").textContent=run.description;const m=run.metrics;$("coverage").textContent=m.coverage+" / "+m.total;$("obs").textContent=m.high_observations+" → "+m.two_stage_observations;$("switches").textContent=m.high_id_changes+" → "+m.two_stage_id_changes;$("alerts").textContent=m.alerts;render();search();}
lab.runs.forEach(r=>{const b=el("button",r.name);b.dataset.id=r.id;b.append(el("small",r.metrics.coverage+"/"+r.metrics.total+" verified"));b.onclick=()=>select(r.id);$("scenes").append(b);});
function render(){
 const f=run.frames[t],request=++serial;$("seek").value=t;$("clock").textContent=String(t).padStart(2,"0")+"s";$("frameTime").textContent="F"+String(t+1).padStart(3,"0")+" · +"+t+"s";
 $("poseStatus").textContent=f.verified?"Verified pose":"Pose expired";$("poseStatus").classList.toggle("bad",!f.verified);
 $("poseNote").textContent=f.verified?"Matched capture-time pose; evidence available at +"+f.ready+"s. Completed-run review.":"Matching pose exceeded 2 s. Image detections remain visible; ground tracks and safety conclusions are unavailable.";
 let im=new Image();im.onload=()=>{if(request!==serial)return;ctx.drawImage(im,0,0,480,320);for(const d of (f.verified?f.tracks:f.detections)){const [x,y,x2,y2]=d.box;const color=d.class==="person"?"#ffac72":d.class==="forklift"?"#65edec":"#fff08e";ctx.strokeStyle=color;ctx.lineWidth=2;ctx.strokeRect(x,y,x2-x,y2-y);const label=d.class+(d.track?" #"+d.track:"")+" "+Math.round(d.score*100)+"%";ctx.font="12px system-ui";let w=ctx.measureText(label).width+8,py=Math.max(0,y-17),px=Math.min(480-w,Math.max(0,x));ctx.fillStyle="#111b27";ctx.fillRect(px,py,w,17);ctx.fillStyle=color;ctx.fillText(label,px+4,py+12);}};im.src=f.image;
 $("trackRows").replaceChildren();const objects=f.verified?f.tracks:f.detections;$("frameCount").textContent=objects.length+" observations";
 for(const d of objects){let row=el("div",undefined,"row"),details=el("div");details.append(el("strong",d.class+(d.track?" · Track "+d.track:"")),el("small",f.verified?"Position "+d.center.map(x=>x.toFixed(1)).join(", ")+" m · Speed "+d.speed.toFixed(1)+" m/s":"Image box only · no verified ground position"));row.append(details,el("span",d.association||"unverified","tag"));$("trackRows").append(row);}
 if(!objects.length)$("trackRows").append(el("p","No observed tracks.","empty"));
 const person=f.tracks.find(x=>x.class==="person");$("anomalyText").textContent=person?(person.anomaly<0?"Unusual feature pattern":"Within learned normal distribution")+" · decision score "+person.anomaly.toFixed(3)+" · nearest forklift "+person.nearest.toFixed(1)+" m":"No verified person feature vector.";
 $("rawMotion").textContent=f.motion===null?"—":f.motion.toFixed(2);$("stableMotion").textContent=f.stabilized===null?"—":f.stabilized.toFixed(2);$("selection").textContent=f.keep?"Selected for review.":"Not prioritized · detection still evaluated for benchmark comparison.";
 $("eventRows").replaceChildren();const events=run.events.filter(e=>e.t<=t);
 for(const e of events){const row=el("div",undefined,"event-row"),time=el("span","+"+e.t+"s → +"+e.ready+"s"),body=el("div");body.append(el("b",{dwell:"Lane dwell",close:"Close approach",health:"Pose outage"}[e.type]),el("span",e.message));const b=el("button","Evidence");b.onclick=()=>{stop();t=e.evidence.at(-1);render();};row.append(time,body,b);$("eventRows").append(row);}
 if(!events.length)$("eventRows").append(el("p","No incident recorded through this capture sample.","empty"));
}
$("seek").oninput=e=>{stop();t=Number(e.target.value);render();};
$("play").onclick=()=>{if(timer){stop();return;}if(t>=run.frames.length-1)t=0;render();$("play").textContent="Pause";timer=setInterval(()=>{t++;render();if(t===run.frames.length-1)stop();},800);};
function vectorize(q){const counts=new Map();for(const word of q.toLowerCase().match(/[a-z][a-z0-9]+/g)||[]){const i=lab.search.vocab[word];if(i!==undefined)counts.set(i,(counts.get(i)||0)+1);}const v=new Map([...counts].map(([i,n])=>[i,n*lab.search.idf[i]]));const norm=Math.hypot(...v.values())||1;return new Map([...v].map(([i,n])=>[i,n/norm]));}
function search(){
 const q=$("query").value.trim(),v=vectorize(q),from=Number($("from").value),to=Number($("to").value),cls=$("filterClass").value,all=$("scope").value==="all";
 $("results").replaceChildren();
 if(!Number.isInteger(from)||!Number.isInteger(to)||from<0||to>27||from>to){$("searchCount").textContent="Invalid time window";$("results").append(el("p","Choose an ordered whole-second range within 0–27.","empty"));return;}
 if(q&&!v.size){$("searchCount").textContent="No search terms matched";$("results").append(el("p","Try an observed category, telemetry or a lane term.","empty"));return;}
 const candidates=lab.search.records.map((r,i)=>{const scene=lab.runs.find(s=>s.id===r.scene),f=scene.frames[r.t],score=lab.search.vectors[i].reduce((n,[j,w])=>n+(v.get(j)||0)*w,0);return {...r,sceneName:scene.name,f,score}}).filter(r=>(all||r.scene===run.id)&&r.t>=from&&r.t<=to&&(!cls||r.f.detections.some(d=>d.class===cls))&&(!q||r.score>0)).sort((a,b)=>b.score-a.score||a.t-b.t);
 $("searchCount").textContent=candidates.length+" matching frames";
 for(const r of candidates){const row=el("div",undefined,"result"),im=el("img");im.src=r.f.image;im.alt=r.sceneName+" at second "+r.t;let text=el("div");text.append(el("strong",r.sceneName+" · +"+r.t+"s"),el("span",r.text));const b=el("button","Open");b.onclick=()=>{select(r.scene,r.t);window.scrollTo({top:0,behavior:"smooth"});};row.append(im,text,b);$("results").append(row);}
 if(!candidates.length)$("results").append(el("p","No matching frames in the selected scope.","empty"));
}
$("searchForm").onsubmit=e=>{e.preventDefault();search();};
for(const id of ["filterClass","scope","from","to"])$(id).onchange=search;
for(const [k,label] of [["tp","True positive"],["fp","False positive"],["tn","True negative"],["fn","False negative"]]){const d=el("div");d.append(el("span",label),el("strong",lab.summary.anomaly[k]));$("confusion").append(d);}
select(run.id);
