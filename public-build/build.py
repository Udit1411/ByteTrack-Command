"""Generate an independent static demo, using the real dashboard and only synthetic input."""
from pathlib import Path
from datetime import datetime,timezone
import json,sys,shutil
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from server.command import fixture
from server.command_map import catalog
out=root/'public-demo'
out.mkdir(exist_ok=True)
web=root/'command'
data={'catalog':catalog(),'streams':{}}
for n in data['catalog']['scenarios']:
    frames=list(fixture(n,datetime(2026,12,22,tzinfo=timezone.utc)))
    data['streams'][n]={'frames':[f.model_dump(mode='json',exclude={'pose'}) for f in frames],
                        'telemetry':[f.pose.model_dump(mode='json') for f in frames]}
(out/'streams.js').write_text('const STREAMS = '+json.dumps(data,separators=(',',':'))+';\n')
for name in ['atlas.js','map.js']:shutil.copyfile(web/name,out/name)
shutil.copyfile(root/'public-build/simulation.js',out/'simulation.js')
js=(web/'app.js').read_text()
js=js[:js.index('async function api(')]+'''let tabStorage;
try{tabStorage=window.sessionStorage}catch{}
const simulate=createSimulator(STREAMS,()=>Date.now(),tabStorage);
async function api(path,body){return simulate(path,body)}
'''+js[js.index('function clearSearch()'):]
js=js.replace("next=Date.now()+(running()?350:2800);", "next=Date.now()+350;")
js=js.replace("    const events=a.history", """    if(a.action&&!a.request)item.append(make('small',a.action));
    const events=a.history""")
js=js.replace("setInterval(()=>{\n        if(document.hidden", "setInterval(()=>{\n        if(!running()||document.hidden")
js=js.replace("if(!state&&id&&s.patrols[0]?.status==='running')previewMode=false;", "if(!state&&id)previewMode=false;")
(out/'app.js').write_text(js)
html=(web/'index.html').read_text().replace('src="app.js?v=4"', 'src="app.js?v=5"')
a=html.index('<nav ');b=html.index('</nav>')+6
html=html[:a]+'''<nav aria-label="Workspaces"><a href="./" aria-current="page">Patrols</a><a href="./lab/">Research lab</a>'''+('<a href="./ByteTrack-Report.pdf" target="_blank" rel="noopener">Report PDF</a>' if (out/'ByteTrack-Report.pdf').exists() else '')+'''</nav>'''+html[b:]
html=html.replace('Ingest to commit','Browser rule evaluation').replace('Mean processing','Mean per frame')
html=html.replace('Choose a route to preview it. Start the simulation to see incoming frames and incidents.','Start a patrol to stream simulated frames. The last 24 patrols and decisions stay in this tab.').replace('ByteTrack Command V4 · AI-assisted simulation · No physical flight control','AI-assisted prototype · Synthetic frames and telemetry · All decisions stay in this tab')
html=html.replace('Synthetic entity IDs across saved patrols','Synthetic entity IDs across patrols in this tab').replace('Where was smoke observed?', 'Try “person”, “smoke” or “00:07”')
html=html.replace('<script src="map.js?v=4">','<script src="streams.js"></script>\n<script src="simulation.js"></script>\n<script src="map.js?v=4">')
html=html.replace('>‹</button>', '>Prev</button>').replace('>›</button>', '>Next</button>')
html=html.replace('<button data-q="where was it?">','<button data-q="vehicle entries">Entries</button><button data-q="where was it?">').replace('src="simulation.js"', 'src="simulation.js?v=2"')
html=html.replace('id="question"', 'id="question" autocomplete="off"')
(out/'index.html').write_text(html)
(out/'style.css').write_text((web/'style.css').read_text()+'''
body{font-size:16px}.brand{white-space:nowrap}.route span,.control-group label,.incident button,.suggestions button,.layers label,nav a,button,input,select,.hint,.entry,.observation,.citation,.toggle button{font-size:14px}
small,.eyeline,.mode,.overline,.plan-stats,.foot,#incident-scope,#telemetry div,#map-badge,#join,#filter,.muted,footer{font-size:12px}
#prev,#next{font-size:13px}.route{padding:9px 10px}.route canvas{height:29px}.operations{grid-template-columns:minmax(0,1.85fr) minmax(370px,1fr)}
#plan-info{padding-bottom:18px}.incident h3{font-size:12px}.map-panel h2{letter-spacing:-.45px}
select,.control-group select,.playback select,#filter{appearance:none;padding-right:29px;background-image:linear-gradient(45deg,transparent 50%,#bac2c6 50%),linear-gradient(135deg,#bac2c6 50%,transparent 50%);background-position:calc(100% - 16px) 50%,calc(100% - 11px) 50%;background-size:5px 5px;background-repeat:no-repeat}
select:hover:enabled{background-color:#28323a}.button-group{flex-wrap:wrap}.playback{flex-wrap:wrap}
@media(max-width:940px){.operations{grid-template-columns:minmax(0,1fr)}.bar{flex-wrap:wrap}.route span{font-size:13px}.map-panel .head{flex-wrap:wrap}}
@media(max-width:560px){.mode,.eyeline{font-size:11px}.control-group{grid-template-columns:1fr}.brand{font-size:15px}.control-group select{font-size:14px}#history,#scenario{width:100%}.map-panel h2{font-size:17px}.route canvas{max-width:100%}.layers label{font-size:13px}#map-title{overflow-wrap:anywhere}.toggle button{font-size:13px}.metrics b{font-size:18px}.metrics div{padding:0 10px}nav{flex-wrap:wrap}}
''')
shutil.copytree(root/'lab/dist',out/'lab',dirs_exist_ok=True)
lab=out/'lab/index.html'
page=lab.read_text().replace('<a href="ByteTrack-research-notes.pdf" target="_blank" rel="noopener">Research notes</a>', '<a href="../">Patrol console</a>')
lab.write_text(page)
(out/'lab/ByteTrack-research-notes.pdf').unlink(missing_ok=True)
print('Static build ready,',len(data['streams']),'scenarios')
