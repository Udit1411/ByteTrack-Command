"""Generate source-attributed research notes, not a candidate-authorship statement."""
from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xml.sax.saxutils import escape
ROOT=Path(__file__).resolve().parents[1]
D=json.loads((ROOT/'results.json').read_text())
for name,linux,mac in [('Body','LiberationSans-Regular.ttf','Arial.ttf'),('Bold','LiberationSans-Bold.ttf','Arial Bold.ttf')]:
    choices=[Path('/System/Library/Fonts/Supplemental')/mac,Path('/usr/share/fonts/truetype/liberation')/linux,Path('/usr/share/fonts/truetype/liberation2')/linux]
    pdfmetrics.registerFont(TTFont(name,str(next(x for x in choices if x.exists()))))
W,H=A4;M=42;CW=W-2*M
NAVY='#142437';INK='#182b40';AMBER='#c17a23';LIGHT='#edf1f6';MUTED='#50647b';LINE='#c9d2dd';WHITE='#ffffff'
c=canvas.Canvas(str(ROOT/'dist/ByteTrack-research-notes.pdf'),pagesize=A4)
c.setTitle('ByteTrack Lab | Independent research notes');c.setAuthor('AI-assisted learning prototype')
def rect(x,y,w,h,color):
    c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def txt(x,y,s,size=11,font='Body',color=INK):
    c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,H-y-size,s)
def para(s,x,y,w=CW,size=11,lead=15,color=INK,font='Body'):
    st=ParagraphStyle('p',fontName=font,fontSize=size,leading=lead,textColor=HexColor(color))
    p=Paragraph(escape(s),st);_,h=p.wrap(w,700);p.drawOn(c,x,H-y-h);return y+h
def section(y,title,body):
    txt(M,y,title,14,'Bold');return para(body,M,y+23)+19
def page(n,tag,title,subtitle):
    rect(0,0,W,130,NAVY);rect(M,23,31,31,AMBER);txt(M+5,31,'BT',13,'Bold',WHITE)
    txt(M+42,31,'BYTETRACK LAB',11,'Bold',WHITE);txt(M,65,tag,9,'Bold','#ffcc8b')
    txt(M,81,title,24,'Bold',WHITE)
    para(subtitle,M,144,CW,11,15,MUTED)
    rect(M,H-48,CW,1,LINE);txt(M,H-35,'Independent AI-assisted research notes | Synthetic fixtures',9,'Body',MUTED);txt(W-M-24,H-35,f'{n}/4',9,'Bold',MUTED)
def table(y,headers,rows,widths):
    x=M;rect(x,y,CW,26,NAVY)
    for h,w in zip(headers,widths):txt(x+7,y+7,h,9,'Bold',WHITE);x+=w
    y+=26
    for i,row in enumerate(rows):
        rect(M,y,CW,28,LIGHT if i%2==0 else WHITE);x=M
        for value,w in zip(row,widths):txt(x+7,y+7,str(value),10);x+=w
        y+=28
    return y+13
def image(path,x,y,w,h):
    c.drawImage(str(path),x,H-y-h,width=w,height=h,preserveAspectRatio=True,anchor='c')
page(1,'SYSTEM CONCEPT','A safer loading apron','Research question: can confidence-aware tracking and an anomaly model surface uncertain activity without confusing image motion with ground movement?')
y=192
for i,(scene,t,title,cap) in enumerate([('routine',12,'Routine operations','Forklift and pedestrian separated in the marked yard.'),('dwell',23,'Lane occupancy','Pedestrian positioned inside the forklift corridor.')]):
    x=M+i*(CW/2+5);w=CW/2-5
    image(ROOT/'dist/frames'/f'{scene}-{t:02}.png',x,y,w,164)
    txt(x,y+169,title,11,'Bold');para(cap,x,y+186,w,10,13,MUTED)
y=426
for name,body in [('Requirements','Process a simulated overhead video and camera position, maintain per-object track continuity, raise evidence-linked review signals, and support time- and object-based index queries.'),
('Data generation','Five original 28-second scenarios (140 one-FPS images) render three classes: person, forklift and cart. The camera pans over an independent 60 × 40 m loading yard. Low brightness deliberately proxies uncertain detector confidence; this is not a pretrained detector.'),
('Scope and attribution','This is an AI-assisted research starter, not the official ByteTrack implementation or an independently authored candidate report. Groundtrack code, data and assets were not reused. The learner must extend and validate it before any personal submission.')]:
    y=section(y,name,body)
c.showPage()
page(2,'DESIGN','From image to review signal','A static review dashboard consumes experiment outputs; Python runs the models and builds the frame index.')
y=187
blocks=[('1  SIMULATOR + POSE','Raster image, camera translation, simulated arrival time'),('2  MARKER COMPONENTS','Pixel mask and confidence proxy; no ground truth used for association'),('3  TWO-STAGE ASSOCIATION','Class-aware IoU, Hungarian matching, constant-velocity prediction'),('4  MODEL + RULES','Isolation Forest advisory score; lane dwell and separation review'),('5  EVIDENCE INDEX','SQLite time/class records; TF-IDF similarity and exact filtering')]
for i,(t,b) in enumerate(blocks):
    rect(M,y,CW,52,LIGHT);rect(M,y,5,52,AMBER);txt(M+14,y+7,t,10,'Bold');para(b,M+14,y+23,CW-28,10,13,MUTED)
    if i<len(blocks)-1:rect(W/2-1,y+52,2,11,AMBER)
    y+=63
y+=7
y=section(y,'Why two assignment passes?','High-confidence boxes start and update tracks. Unmatched older tracks may use low-confidence boxes; dim boxes cannot initialize tracks. A short expiration window limits persistence. This isolates the two-stage idea of Zhang et al. from the complete official ByteTrack tracker.')
y=section(y,'What pose compensation buys','A matching pose projects pixel boxes into ground metres. Translation-compensated frame difference suggests samples to review, with a five-second refresh. All frames still run through the detector in this experiment. No optical-flow or compute-speedup claim is made.')
txt(M,y,'Reference: Zhang et al., ByteTrack (ECCV 2022), arXiv:2110.06864',9,'Body',MUTED)
c.linkURL('https://arxiv.org/abs/2110.06864',(M,H-y-14,W-M,H-y),relative=0)
c.showPage()
page(3,'MEASUREMENTS','Tracking under uncertainty','These metrics are measured on generated fixtures. They are not MOT benchmark scores, real aerial detection accuracy or field safety certification.')
sc=D['scenes']
rows=[]
for r in sc:
    rows.append([r['name'].replace('Restricted-lane','Lane').replace('Low-confidence','Low-conf.'),f"{r['coverage']}/28",f"{r['high_observations']} → {r['two_stage_observations']}",f"{r['high_id_changes']} → {r['two_stage_id_changes']}",r['alerts']])
y=table(191,['Scenario','Pose','Observations','ID changes','Rule alerts'],rows,[170,59,113,98,CW-440])
y=para('Observations and identity changes show high-confidence-only → two-stage association. A change after a pose outage is also counted: it is a new local track, not proof of a different physical object.',M,y,CW,10,13,MUTED)+17
r=sc[1]
txt(M,y,'Low-confidence passage: association comparison',13,'Bold');y+=30
for label,value,col in [('High only',r['high_observations'],MUTED),('Two-stage',r['two_stage_observations'],AMBER)]:
    txt(M,y,label,11,'Bold');rect(M+108,y+2,CW-165,19,LIGHT);rect(M+108,y+2,(CW-165)*value/84,19,col);txt(W-M-44,y,str(value)+'/84',11,'Bold');y+=30
y+=15
y=section(y,'Observed finding','Three dim pedestrian detections were retained, raising matched observations from 81 to 84; the high-only baseline produced one identity change and the two-stage tracker produced none in that scene. Other scenes still show fragmentation, including when the person and forklift overlap.')
y=section(y,'Failure is part of the result','The pose-outage scene verified 21/28 images. Seven late poses withheld ground positions; image-level detections remained searchable. The system does not extrapolate safety over these gaps.')
c.showPage()
page(4,'VALIDATION + LEARNING','Anomaly scores are advisory','An independently trained model highlights unusual feature combinations. It does not determine whether a physical incident happened.')
a=D['summary']['anomaly'];y=192
for i,(k,name) in enumerate([('tp','True positive'),('fp','False positive'),('tn','True negative'),('fn','False negative')]):
    x=M+i*(CW/4);rect(x,y,CW/4-5,68,LIGHT);txt(x+9,y+8,name,9,'Bold',MUTED);txt(x+9,y+26,str(a[k]),25,'Bold',AMBER if k in ['fp','fn'] else INK)
y+=80
prec=a['tp']/(a['tp']+a['fp']);rec=a['tp']/(a['tp']+a['fn'])
y=para(f"Trained on {D['summary']['train_samples']:,} synthetic normal feature rows (speed, nearest forklift and lane occupancy). Tested on {a['samples']} verified person-track observations against a scripted frame-level hazard proxy. Precision {prec:.1%}; recall {rec:.1%}. Missing tracks and unverified poses are excluded. These are illustrative simulation metrics, not field estimates.",M,y,CW,11,15)+17
for h,b in [('Rules and evidence','Four consecutive verified in-lane samples raise a dwell signal. Close approach requests operator review when the forklift moves and the separation is under 4 m. Anomaly decisions are shown separately from rules.'),
('Search and test coverage','All 140 frames are indexed in SQLite and described for the TF-IDF index. Browser checks cover recovery, telemetry expiry, evidence search, invalid time ranges, rule alerts and mobile layout. Eight Python tests cover projection, tracking, model behavior, outage, index and refresh.'),
('What a learner should validate next','Replace the marker detector with an independently validated detector and full ByteTrack implementation. Obtain authorized aerial data and synchronized calibration. Define a new incident policy, annotate separate normal and hazardous scenes, compare against baselines and inspect false alarms. Record the actual decisions and cite AI assistance. No real-world performance, deployment or personal authorship is established by this prototype.')]:
    y=section(y,h,b)
c.showPage();c.save()
