from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.styles import ParagraphStyle
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'evaluation/results.json').read_text());m=r['metrics']
dest=ROOT/'command/engineering-notes.pdf';W,H=A4;c=canvas.Canvas(str(dest),pagesize=A4)
c.setTitle('ByteTrack Command v2 | Evidence-based gap report')
D='#152E37'; T='#096F67'; A='#98541A'; G='#465C64'; F='#EBF4F3'
def p(text,x,y,w=510,size=10.8,color=D,bold=False):
 st=ParagraphStyle('x',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.38,textColor=HexColor(color))
 q=Paragraph(text,st);_,h=q.wrap(w,H);q.drawOn(c,x,y-h);return y-h
def page(n,title,sub):
 c.setFillColor(HexColor(D));c.rect(0,H-148,W,148,fill=1,stroke=0)
 p('BYTETRACK COMMAND V2  /  VALIDATION RECORD',42,H-32,510,9,'#9ADACB',True)
 p(title,42,H-54,510,26,'#FFFFFF',True)
 p(sub,42,H-103,510,10.7,'#C6DCD9')
 c.setStrokeColor(HexColor('#D1DDDB'));c.line(42,48,W-42,48);p('Independent AI-assisted engineering prototype  |  December 2026',42,36,470,9,G);p(str(n).zfill(2),W-67,36,30,9,G,True)
 return H-171
def sec(title,body,y):
 y=p(title,42,y,510,13,T,True)-5
 return p(body,42,y,510,10.6)-16
def card(x,y,w,h,title,body):
 c.setFillColor(HexColor(F));c.roundRect(x,y-h,w,h,7,fill=1,stroke=0)
 p(title,x+12,y-11,w-24,17,T,True);p(body,x+12,y-40,w-24,10.1)
def tbl(headers,rows,widths,y,size=9.5):
 def cell(v,b=False):return Paragraph(str(v),ParagraphStyle('cell',fontName='Helvetica-Bold' if b else 'Helvetica',fontSize=size,leading=size*1.25,textColor=HexColor('#FFFFFF' if b else D)))
 data=[[cell(v,True) for v in headers]]+[[cell(v) for v in row] for row in rows]
 t=Table(data,colWidths=widths,repeatRows=1)
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor(T)),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#FFFFFF'),HexColor(F)]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),.5,HexColor('#C3D9D6'))]))
 _,h=t.wrap(510,H);t.drawOn(c,42,y-h);return y-h-15
y=page(1,'From review to live reasoning','Scope: simulated telemetry + frame streams, stateful incidents and evidence-grounded review.')
y=sec('Executive conclusion','The original Command prototype is retained and extended. The revised local simulation closes the central pipeline gaps: independent arrival-time join, structured policy input, incident lifecycle and escalation, replay-safe entry memory, scoped citations and mock operator decisions. The advanced model/database adapters remain unverified.',y)
card(42,y,247,86,'23 / 23 episodes','Expected incident openings matched exactly by type, entity and frame.');card(301,y,247,86,'13 / 13 high severity','Breach and hazard episodes detected in labelled simulation cases.')
y-=101
card(42,y,247,86,'24 / 24 queries','Expected citation sets and abstention achieved on the evaluation queries.');card(301,y,247,86,'29 Python tests','21 service/command tests + 8 retained Lab tests; no real-model benchmark.')
y-=102
y=sec('Architecture','Frame and telemetry batches enter an accelerated event-time replay. The join uses as-of capture/arrival constraints, then normalizes encoded entities and executes deterministic rules. SQLite transaction persists frames, incident transitions, memory and simulated dispatch. The operator dashboard polls and cites evidence.',y)
y=sec('Safety boundary','Return-to-dock is a mock journal state only. No aircraft command, notification to emergency services, spotlight, loudspeaker or other actuator is connected. Replay continues for analytic evidence. Human review is required for all real-world interpretation.',y)
p('What this is not: proof of production deployment, real-time aerial perception, real-world accuracy or candidate-independent authorship.',42,y,510,10.5,A,True);c.showPage()
y=page(2,'Evaluation design and outcomes','Seed 4126  |  30 isolated labelled cases  |  203 simulated frame observations.')
y=sec('Design and matching','The fixture generator explicitly assigns expected event starts and severities, not outputs from the engine. It covers twelve varied breach/smoke/fire/spill cases plus a caption-tag hazard, policy boundaries, delayed telemetry, escalation and repeated entry. Episodes match type + synthetic entity + exact opening frame; unmatched expected = FN, unmatched actual = FP. Peak severity is checked separately.',y)
rows=[]
for k,v in r['by_type'].items():rows.append((k.replace('_',' '),v['expected'],v['detected'],v['false_positive']))
y=tbl(['Incident type','Expected','Matched','False positive'],rows,[230,88,90,102],y)
y=sec('Measured fixture outcomes',f"Overall recall {m['true_positive']}/{m['expected']} (100%); precision {m['true_positive']}/{m['true_positive']+m['false_positive']} (100%); severity {m['severity_correct']}/{m['expected']}. Seven short negative night controls and one daytime control produced zero unexpected warning-or-higher episodes. False alarms per negative night control: 0/7 = 0; this is not a measured full-night field rate.",y)
y=sec('Temporal alignment',f"Matched {r['sync'].get('matched',0)}/{r['frames']} frames; four stale samples withheld location. Additional unit checks cover out-of-order arrivals, conflicting duplicate telemetry, capture-order replay and stale decisions. Synthetic labels replace image detection entirely in this benchmark.",y)
p('Small, constructed fixtures are useful regression evidence, not statistical proof of 95% real-world recall.',42,y,510,10.6,A,True);c.showPage()
y=page(3,'Citation and timing evidence','Separate tested deterministic retrieval from untested dense embeddings and VLM reasoning.')
y=sec('Citation evaluation','Each of 24 questions has an explicit set of relevant frame indices and expected abstention where applicable. A citation is resolvable only if its frame, timestamp and zone match stored evidence; relevance is checked against explicit fixture labels. Queries include each threat type, no-match controls and escalation evidence.',y)
card(42,y,247,83,'22 / 22 resolvable','All returned references matched stored frame, time and zone.');card(301,y,247,83,'22 / 22 relevant','Citation precision and recall both 100% on selected fixture labels.')
y-=97
y=sec('Limits of retrieval','Twenty-four exact-set questions include three expected abstentions. The default system is deterministic topic/entity retrieval and sparse lexical ranking, not generative RAG. The query scope and follow-up topic are explicit. Uncertain, predictive, negated and identity questions may abstain rather than overclaim.',y)
l=r['latency'];h=r['http_delivery']
y=tbl(['Timing scope','N','Mean ms','P95 ms','Max ms'],[
 ('Local join + rules + SQLite commit',l['n'],l['mean_ms'],l['p95_ms'],l['max_ms']),
 ('HTTP TestClient observed first alert',h['n'],h['mean_ms'],h['p95_ms'],h['max_ms'])],[242,42,75,75,76],y,9.5)
y=sec('Timing method','Local frame timing begins at the in-process join and ends immediately after the transaction commits. The metric write itself and the two-second simulated watermark wait are excluded. HTTP timing is actual wall time from recorded ingest to API observer (20 ms polling). Five short replays; not browser, network, real image inference or cloud VLM latency.',y)
p('The blueprint’s cloud-VLM target of under 2.5 s per frame remains unverified. These timings do not establish compliance with that target.',42,y,510,10.6,A,True);c.showPage()
y=page(4,'Gap register against the plan','Status is scoped to implemented and exercised functions, not aspirational architecture.')
rows=[
 ('Telemetry ingestion','Tested simulation','Independent batch arrivals, causal join, mock SRT subset. Real DJI/MAVLink and live broker absent.'),
 ('Entity + threat pipeline','Tested simulation','Structured entities and explicit caption tags; arbitrary captions/VLM extraction unverified.'),
 ('Lifecycle + escalation','Tested simulation','Dedup, support counts, re-open, clearing, revision cancellation. Policy illustrative.'),
 ('Memory','Tested simulation','Persistent token-based visits and sightings; real semantic re-identification absent.'),
 ('Retrieval','Tested deterministic','Scoped cited lookup and follow-up; Chroma/LangChain CLI unverified.'),
 ('Dispatch + approvals','Tested mock only','Journal, approval/rejection, simulated return state. No real commands.'),
 ('Database','SQLite tested','TimescaleDB export adapter retained, no external connection exercised.'),
 ('Dashboard','Partial verification','Static assets and JS contract via real HTTP passed; actual browser layout unavailable.'),
 ('Packaging / deployment','Static checks only','Compose YAML / COPY paths / shell syntax checked; Docker executable unavailable. No deployment.'),
 ('Model performance','Unverified','YOLO adapter retained; real inference and VLM results not measured.'),
]
y=tbl(['Area','Status','Evidence / remaining gap'],rows,[111,120,279],y,9.1)
p('Reproducibility: evaluation/fixtures.json, results.json, benchmark.py, generate_fixtures.py and verification logs. Run COMMAND-README.md instructions using existing dependencies. Official submission report, authorized deployment and own-voice walkthrough are separate candidate deliverables.',42,y,510,10.3,G)
c.showPage();c.save()
