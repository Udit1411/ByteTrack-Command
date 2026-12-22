// Tiny DOM harness + real Canvas 2D rasterization. No browser layout is simulated.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {createCanvas}=require('@napi-rs/canvas');
class Element {
  constructor(tag='div'){
    this.tag=tag;this.children=[];this.dataset={};this.style={setProperty(k,v){this[k]=v}};
    this.value='';this.disabled=false;this.checked=false;this.hidden=false;this.className='';this._text='';
    this.classList={toggle:(k,v)=>{const set=new Set(this.className.split(' '));v?set.add(k):set.delete(k);this.className=[...set].join(' ')}};
  }
  set textContent(t){this._text=String(t);this.children=[]}
  get textContent(){return this._text+this.children.map(x=>x.textContent).join('')}
  append(...items){for(const i of items){i.owner=this;this.children.push(i)}}
  replaceChildren(...items){this.textContent='';this.append(...items)}
  get lastElementChild(){return this.children.at(-1)}
  remove(){this.owner.children=this.owner.children.filter(c=>c!==this)}
  setAttribute(k,v){this[k]=String(v)}
  scrollIntoView(){}
}
function canvas(){
  const c=createCanvas(300,150);c.setAttribute=(k,v)=>{c[k]=v};
  c.style={};c.dataset={};c.children=[];return c;
}
async function dashboard({offline=false,base,width=720,height=390}={}){
  const html=fs.readFileSync(offline?'ByteTrack-Replay.html':'command/index.html','utf8');
  const elements=new Map();
  for(const [,tag,id] of html.matchAll(/<(\w+)\s[^<>]*?\bid="([^"]+)"/g)){
    assert(!elements.has(id),'Duplicate id '+id);elements.set(id,tag==='canvas'?canvas():new Element(tag));
  }
  const get=id=>{assert(elements.has(id),'Undefined element '+id);return elements.get(id)};
  get('map').clientWidth=width;get('map').clientHeight=height;
  for(const k of ['trail','zones','pins','scope'])get(k).checked=true;
  get('filter').value='all';get('speed').value='1';
  const document={body:new Element('body'),getElementById:get,createElement:t=>t==='canvas'?canvas():new Element(t),querySelectorAll:()=>[]};
  let calls=0,n=0;const intervals=new Map();
  const ctx=vm.createContext({document,window:{devicePixelRatio:1,addEventListener(){}},console,encodeURIComponent,
    setInterval:(cb,ms)=>{intervals.set(++n,{cb,ms});return n},clearInterval:id=>intervals.delete(id),
    fetch:(url,opts)=>{calls++;assert(!offline,'Network call in offline viewer');return fetch(base+url,opts)}});
  const run=code=>vm.runInContext(code,ctx);
  if(offline){
    assert(!/<script src=/.test(html));assert(html.includes("connect-src 'none'"));
    for(const [,code] of html.matchAll(/<script>([\s\S]*?)<\/script>/g))run(code);
  }else{
    const page=await fetch(base+'/command/');assert.equal(page.status,200);assert.equal(await page.text(),html);
    for(const file of ['style.css?v=4','engineering-notes.pdf','map.js?v=4','atlas.js?v=4','app.js?v=4']){
      const r=await fetch(base+'/command/'+file);assert.equal(r.status,200);
      if(file.includes('.js?'))run(await r.text());
    }
  }
  await run('ready');
  assert.equal(get('error').textContent,'');
  const tick=()=>{const id=run('timer');assert(intervals.has(id),'playback timer missing');intervals.get(id).cb()};
  const select=id=>{get('scenario').value=id;get('scenario').onchange()};
  const seek=i=>{get('seek').value=String(i);get('seek').oninput()};
  function find(el,predicate){if(predicate(el))return el;for(const child of el.children){const result=find(child,predicate);if(result)return result}}
  return {get,run,tick,select,seek,find,intervals,requests:()=>calls};
}
module.exports=dashboard;
