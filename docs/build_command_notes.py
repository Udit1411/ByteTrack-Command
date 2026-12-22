from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
dest=Path(__file__).resolve().parents[1]/'command'/'engineering-notes.pdf'
W,H=A4;c=canvas.Canvas(str(dest),pagesize=A4);c.setTitle('ByteTrack Command - engineering notes')
dark='#182E2A';teal='#1A765E';muted='#455D55';amber='#9A521D';light='#EDF5EF'
def para(t,x,y,w=510,size=11,color=dark,bold=False):
 st=ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.45,textColor=HexColor(color))
 p=Paragraph(t,st);_,h=p.wrap(w,H);p.drawOn(c,x,y-h);return y-h
def page(n,t,sub):
 c.setFillColor(HexColor(dark));c.rect(0,H-148,W,148,fill=1,stroke=0)
 para('BYTETRACK COMMAND  /  ENGINEERING NOTES',42,H-32,510,9,'#B8E6C9',True)
 para(t,42,H-54,510,26,'#FFFFFF',True)
 para(sub,42,H-102,510,11,'#DBE9DF')
 c.setStrokeColor(HexColor('#CCDAD2'));c.line(42,48,W-42,48);para('AI-assisted independent research prototype  |  December 2026',42,36,490,9,muted);para(str(n).zfill(2),W-64,36,24,9,muted,True)
 return H-174
def section(title,body,y):
 y=para(title,42,y,510,13,teal,True)-5
 return para(body,42,y,510,10.8)-17
def card(x,y,w,h,title,body):
 c.setFillColor(HexColor(light));c.roundRect(x,y-h,w,h,8,fill=1,stroke=0)
 para(title,x+12,y-10,w-24,15,teal,True)
 para(body,x+12,y-36,w-24,10.3)
y=page(1,'A stateful security analyst','A coherent simulated command pipeline; real video review remains a separate workspace.')
y=section('Feature specification','A property operator can follow a simulated patrol, receive contextual incidents before the patrol completes, inspect source evidence, and approve or reject proposed actions. Evidence remains searchable across patrols.',y)
for i,(title,body) in enumerate([
 ('01  Ingest','Pydantic frame and pose schemas; preset or custom timestamped scenarios.'),
 ('02  Synchronize','Check time and arrival within two seconds. Resolve a synthetic site zone or mark unverified.'),
 ('03  Reason','Track consecutive presence, evaluate policy and deduplicate active episodes.'),
 ('04  Persist','Store observations, incidents, explicit vehicle tokens and decisions in SQLite.'),
 ('05  Retrieve','Local sparse vectors and exact citations support evidence investigation.'),
 ('06  Review','Incremental dashboard polling and simulated operator decision workflow.')]):
 x=42+259*(i%2);yy=y-102*(i//2);card(x,yy,247,90,title,body)
y-=320
para('The simulator uses explicit synthetic entity tokens. It does not identify individuals or send real commands. Site rules are illustrative, not operational safety guidance.',42,y,510,11,amber,True);c.showPage()
y=page(2,'Measured test results','Controlled scenario evidence and explicit validation boundaries.')
card(42,y,247,82,'64 / 64 frames','All complete-matrix simulation frames indexed.');card(301,y,247,82,'61 / 64 poses','Three stale telemetry samples withheld.')
y-=96
card(42,y,247,82,'8 incident types','One recorded episode for each distinct configured signal in the fixture.');card(301,y,247,82,'17 Python tests','Six new agent checks, three Studio integrations and eight Lab tests passed.')
y-=102
y=section('Threat matrix exercised','Breach, smoke, after-hours dwell, open gate, unscheduled vehicle, repeat visit, flight-safety fault and stale telemetry. Test verifies deduplication, no unsupported dwell across an outage, and incident visibility before patrol completion.',y)
y=section('Cross-patrol memory and approval','Two routine patrols produced four entries for the same synthetic vehicle token across two patrols. A simulated approval records a decision once; duplicate decisions are rejected. No actual action is issued.',y)
y=section('What these numbers do not establish','No real drone model accuracy, calibrated physical proximity, public availability or end-to-end cloud model latency has been measured. Chromium was unavailable for the new browser test; browser UI and Docker build on the target Mac require verification.',y)
c.showPage()
y=page(3,'Architecture extensions','Separate tested default functionality from opt-in integrations and submission work.')
y=section('Default: low-cost local run','Command-only Docker image avoids the large Torch download; full Studio image preinstalls CPU PyTorch. The service uses port 8001 to coexist with the previous Studio installation. The default investigator is sparse vector retrieval, not a generative model.',y)
y=section('Advanced adapters: unverified','Separate optional CLI exports frames into Chroma dense embeddings and TimescaleDB, runs a LangChain retrieval workflow, and can explicitly caption a single authorized image through a compatible VLM endpoint. These are opt-in tools, not part of the verified live agent path. External credentials and model execution are required.',y)
y=section('Remaining validation gates','Run both Docker profiles on the target machine as needed. Verify the new dashboard, actual video inference, source-frame coverage if using real footage, alert timing including database writes and browser delivery, semantic citation relevance and advanced connectors. Use approved data only.',y)
y=section('Candidate process and deliverables','The project and notes were developed with AI assistance. The candidate should independently test and extend the implementation, explain actual decisions and limitations, and prepare their own truthful report and voice walkthrough. A public deployed app and submission links have not been created.',y)
para('Run instructions, API examples and optional setup: COMMAND-README.md in the project archive.',42,y,510,10.8,teal,True)
c.showPage();c.save()
