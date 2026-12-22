'use strict';
// North-up synthetic site illustration. World pixels span the catalog's complete bounds.
// Same Canvas 2D drawing code runs on the dashboard and in the raster regression test.
const Atlas=(()=>{
  const W=1080,H=560, PM=typeof PatrolMap==='undefined'?require('./map.js'):PatrolMap;
  const severity={CRITICAL:'#ff7064',EMERGENCY:'#ff7064',WARNING:'#ffb75c',INFO:'#72d9c0'};
  function paths(c){
    function rect(x,y,w,h,color,stroke){
      if(color){c.fillStyle=color;c.fillRect(x,y,w,h)}
      if(stroke){c.strokeStyle=stroke;c.lineWidth=1;c.strokeRect(x,y,w,h)}
    }
    function line(x,y,X,Y,color,width=1,dash=[]){
      c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.strokeStyle=color;
      c.lineWidth=width;c.setLineDash(dash);c.stroke();c.setLineDash([]);
    }
    function disc(x,y,r,color,edge,width=1){
      c.beginPath();c.arc(x,y,r,0,Math.PI*2);
      if(color){c.fillStyle=color;c.fill()}
      if(edge){c.strokeStyle=edge;c.lineWidth=width;c.stroke()}
    }
    return {rect,line,disc};
  }
  function ground(c){
    const {rect,line,disc}=paths(c);
    let seed=419;
    const rnd=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
    const palette=['#283e36','#324a3e','#2b453b','#243d36','#3b5043'];
    function tree(x,y,r){
      disc(x+4,y+5,r,'#101c1ba6');disc(x,y,r,palette[Math.floor(rnd()*5)]);
      disc(x-r*.22,y-r*.28,r*.66,'#4460506e');disc(x-r*.33,y-r*.42,r*.35,'#55725a48');
    }
    function road(x1,y1,x2,y2,width){
      line(x1,y1,x2,y2,'#192229',width+7);
      line(x1,y1,x2,y2,'#465253',width+3);
      line(x1,y1,x2,y2,'#303c40',width);
      line(x1,y1,x2,y2,'#91967b',1.35,[12,11]);
    }
    function roof(x,y,w,h){
      rect(x+9,y+12,w,h,'#0f1c24a8');rect(x,y,w,h,'#465760','#71868a');
      rect(x+2,y+2,w-4,h/2-2,'#51646c');
      for(let j=x+5;j<x+w-2;j+=6)line(j,y+2,j,y+h-2,'#293b4255',1.1);
      line(x+1,y+h/2,x+w-1,y+h/2,'#94a8a2',1.6);
      for(let j=x+12;j<x+w-15;j+=42){
        rect(j+3,y+12,12,10,'#223138');rect(j,y+9,12,10,'#829093');
        disc(j+6,y+14,3.4,'#3d4d52');
      }
    }
    function truck(x,y,angle,hue='#839393'){
      c.save();c.translate(x,y);c.rotate(angle);
      rect(3,4,41,15,'#121f26aa');rect(0,0,30,14,hue,'#283e45');
      line(2,1,28,1,'#bcc8c226',2);rect(30,2,3,10,'#131e23');rect(33,1,9,12,'#afaf9c');
      rect(38,2,2,10,'#30404a');c.restore();
    }
    rect(0,0,W,H,'#1f322f');
    for(let i=0;i<1650;i++){
      const x=rnd()*W,y=rnd()*H;
      if(x>112&&x<972&&y>58&&y<505)continue;
      tree(x,y,4+rnd()*11);
    }
    road(46,-10,46,H+10,52);road(1006,-10,1006,H+10,32);
    road(-10,536,1090,536,27);
    rect(124,64,832,432,'#2b393c','#5a6862');
    rect(144,84,792,392,'#374449');
    rect(155,96,371,227,'#303e44');rect(550,96,377,226,'#324047');
    road(46,365,906,365,56);road(540,102,540,459,33);
    road(170,290,900,290,26);road(898,121,898,451,34);
    for(let i=0;i<10;i++){
      rect(500+i*8,339,4,19,'#b6b8a36c');
      rect(503+i*8,372,4,19,'#b6b8a36c');
    }
    // West gate, raised barriers, inspector cabins and access lanes.
    for(const y of [335,364,393]){
      rect(160,y-3,87,7,'#777c66');line(165,y,243,y,'#e7c679',2,[8,6]);
      rect(181,y-7,18,14,'#a29c81','#25343d');
    }
    for(const x of [148,245])for(const y of [348,378])line(x,y-10,x,y+10,'#cbbd8e',2);
    roof(184,248,80,36);roof(185,415,79,37);
    rect(182,123,287,104,'#29383e','#526064');
    for(let x=189;x<466;x+=16){
      line(x,128,x,161,'#82948b',.8);line(x,191,x,222,'#82948b',.8);
      for(const y of [132,194])if(rnd()<.58){
        rect(x+4,y+4,10,22,'#19272d');rect(x+3,y,10,22,rnd()<.5?'#697878':'#485d65');
        rect(x+4,y+5,8,5,'#263739');rect(x+4,y+15,8,4,'#263739');
      }
    }
    for(let i=0;i<9;i++)tree(185+i*34,107,7+rnd()*3);
    for(let i=0;i<6;i++)tree(302+i*36,438,8+rnd()*5);
    roof(326,245,144,64);
    roof(587,127,264,98);
    for(let x=602;x<838;x+=30){
      rect(x,225,19,6,'#909f95');rect(x+2,231,15,7,'#202e34');
      line(x-4,236,x-4,267,'#9b9f83');if(rnd()>.47)truck(x+16,230,Math.PI/2);
    }
    rect(595,397,253,62,'#23333a','#65706a');
    for(let j=0;j<3;j++)for(let k=0;k<6;k++){
      const x=601+k*41,y=402+j*18;
      const hue=['#756155','#545f55','#415c66','#7e5146','#627477'][Math.floor(rnd()*5)];
      rect(x+2,y+3,37,14,'#101d21');rect(x,y,37,14,hue);
      for(let a=3;a<36;a+=4)line(x+a,y+1,x+a,y+13,'#14212c44');
    }
    truck(275,373,0);truck(760,345,Math.PI,'#9b755b');truck(906,160,Math.PI/2);
    for(const y of [80,480]){
      line(140,y,940,y,'#aeaf99',1.2,[4,3]);
      for(let x=140;x<=940;x+=20)rect(x-1,y-1,3,3,'#adbaae');
    }
    for(const x of [140,940]){
      for(let y=80;y<480;y+=10)if(x!==140||y<330||y>=400)line(x,y,x,y+8,'#a2b3a5',1);
    }
    for(let i=0;i<21000;i++)rect(rnd()*W,rnd()*H,1.6,1.6,rnd()<.5?'#daeade0b':'#00162121');
    rect(0,0,W,H,'#03101e36');
    for(let x=0;x<W;x+=40)line(x,0,x,H,'#d1eef20b');
    for(let y=0;y<H;y+=40)line(0,y,W,y,'#d1eef20b');
  }

  function render(c,w,h,base,site,m,view,options={}){
    const {rect,line,disc}=paths(c);
    const planned=m.location==='plan', ink=planned?'#ffc06d':'#6ef1d0';
    const px=p=>{const a=PM.screen(p,view);return {x:a.x*w,y:a.y*h}};
    const pts=m.samples.map(s=>({...px(s.point),id:s.frame?.id}));
    const small=w<510;
    c.save();c.clearRect(0,0,w,h);
    c.drawImage(base,view.x*base.width,view.y*base.height,view.size*base.width,view.size*base.height,0,0,w,h);
    const labels=[];
    const zoneLabels=[];
    for(const z of site.zones){
      const a=px(PM.project({latitude:z.north,longitude:z.west},site.bounds));
      const b=px(PM.project({latitude:z.south,longitude:z.east},site.bounds));
      const active=m.frame?.zone===z.name&&m.current;
      if(active)rect(a.x,a.y,b.x-a.x,b.y-a.y,'#54d9be10');
      if(options.zones!==false){
        c.setLineDash([4,5]);c.strokeStyle=active?'#86ebceae':'#d1ddd06e';c.lineWidth=1;
        c.strokeRect(a.x,a.y,b.x-a.x,b.y-a.y);c.setLineDash([]);
        zoneLabels.push({a,b,z,active});
      }
    }
    const markers=options.incidents===false?[]:m.markers.map(e=>({...px(e.point),...e}));
    const current=m.current?px(m.current):null;
    c.lineJoin='round';c.lineCap='round';
    if(options.trail!==false){
      for(const s of m.segments){
        const a=px(s.a),b=px(s.b);
        line(a.x,a.y,b.x,b.y,'#07171db0',5);
        const prior=!planned&&s.segment!==m.segment;
        const color=options.aggregate?(['routine','loiter','vehicle','gate'].includes(s.segment)?'#ffbe72':'#8fddec'):prior?'#92baba94':ink;
        line(a.x,a.y,b.x,b.y,color,options.aggregate||prior?1.8:2.7,planned?[7,6]:[]);
      }
      if(!options.aggregate)for(const p of pts)disc(p.x,p.y,small?3:4,'#13242d',ink,2);
    }
    function label(text,x,y,color,align='center'){
      c.font='bold '+(small?10:11)+'px sans-serif';
      const width=c.measureText(text).width+16;
      x=Math.max(4,Math.min(w-width-4,x-(align==='center'?width/2:0)));y=Math.max(4,Math.min(h-25,y));
      rect(x,y,width,21,'#09141edd','#46575d');c.fillStyle=color;
      c.textBaseline='middle';c.textAlign='left';c.fillText(text,x+8,y+11);
      labels.push({x,y,width});
    }
    if(planned&&pts.length&&!options.aggregate&&options.trail!==false){
      const a=pts[0],b=pts.at(-1);
      disc(a.x,a.y,6,ink,'#152328',2);disc(b.x,b.y,6,'#162226',ink,2);
      const below=a.y>b.y;
      label('START',a.x,a.y+(below?11:-32),ink);
      label('END',b.x,b.y+(below?-32:11),ink);
    }
    function taken(x,y,width){
      return pts.some(p=>p.x>x-10&&p.x<x+width+10&&p.y>y-10&&p.y<y+32)||
        labels.some(l=>l.x+l.width>x-4&&l.x<x+width+4&&l.y+24>y&&l.y<y+24);
    }
    for(const {a,b,z,active} of zoneLabels){
      const x=Math.max(5,a.x+8),last=Math.min(w,b.x)-8,top=Math.max(8,a.y+8),bottom=Math.min(h-28,b.y-29);
      const name=z.name.toUpperCase();
      c.font='bold '+(small?10:11)+'px sans-serif';
      const width=c.measureText(name).width+16;
      if(last-x<width||bottom<top)continue;
      const pos=[[x,top],[last-width,top],[x,bottom],[last-width,bottom]].find(([u,v])=>!taken(u,v,width));
      if(pos)label(name,...pos,active?'#90ead2':'#ced8d3','left');
    }
    // Offset evidence pins from the camera symbol. Leader ends are true aircraft poses.
    const groups=[];
    for(const event of markers){
      let g=groups.find(a=>Math.hypot(a.origin.x-event.x,a.origin.y-event.y)<18);
      if(g){g.items.push(event);continue}
      const dx=event.x>w-44?-22:22,dy=event.y<45?22:-22;
      g={x:event.x+dx,y:event.y+dy,origin:event,items:[event]};groups.push(g);
    }
    for(const g of groups){
      const color=severity[g.items.at(-1).severity]||'#feb35c';
      line(g.origin.x,g.origin.y,g.x,g.y,color,1.5);
      disc(g.x,g.y,10,color,'#141c22',2);
      c.fillStyle='#192228';c.textAlign='center';c.textBaseline='middle';c.font='bold 14px sans-serif';
      c.fillText(g.items.length>1?String(g.items.length):'!',g.x,g.y+.8);
    }
    if(current){
      const p=current;
      disc(p.x,p.y,21,'#5afad031','#83ebcc77',1);
      disc(p.x,p.y,12,'#0c2326','#69f4d7',2);
      for(const i of [-1,1]){
        line(p.x-5,p.y-5*i,p.x+5,p.y+5*i,'#b8ffeb',2);
        for(const j of [-1,1])disc(p.x+i*5,p.y+j*5,2.2,'#142922','#b8ffeb',1.3);
      }
    }else if(m.location==='unverified'&&m.last){
      const p=px(m.last.point);
      c.setLineDash([3,3]);disc(p.x,p.y,10,'#19262c','#ffbe6d',2);c.setLineDash([]);
      label('LAST FIX',p.x,p.y+15,'#ffbe6d');
    }
    c.restore();
    return {groups,points:pts,current};
  }
  return {ground,render,W,H};
})();
if(typeof module!=='undefined')module.exports=Atlas;
