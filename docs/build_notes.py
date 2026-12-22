from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
root=Path(__file__).resolve().parents[1]; dest=root/'web'/'technical-notes.pdf'
W,H=A4; c=canvas.Canvas(str(dest),pagesize=A4)
c.setTitle('ByteTrack Studio | Technical notes')
navy='#102333'; teal='#126B67'; amber='#BD681F'; grey='#435663'; faint='#EDF4F3'
def p(text,x,y,w=500,size=11,color=navy,leading=None,bold=False):
    st=ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=leading or size*1.42,textColor=HexColor(color),alignment=TA_LEFT)
    para=Paragraph(text,st); _,h=para.wrap(w,H);para.drawOn(c,x,y-h);return y-h
def section(label,body,y):
    y=p(label,42,y,size=13,color=teal,bold=True)-5
    return p(body,42,y,510,size=10.7)-21
def page(n,title,sub):
    c.setFillColor(HexColor(navy));c.rect(0,H-160,W,160,fill=1,stroke=0)
    p('BYTETRACK STUDIO  /  ENGINEERING NOTES',42,H-34,515,9,'#A6DCD1',bold=True)
    p(title,42,H-59,510,29,'#FFFFFF',bold=True)
    p(sub,42,H-109,510,11,'#C4D9DA')
    c.setStrokeColor(HexColor('#D5E3E2'));c.line(42,47,W-42,47)
    p('Independent AI-assisted prototype  •  December 2026',42,35,450,9,grey)
    p(str(n).zfill(2),W-66,35,26,9,grey,bold=True)
    return H-184
def box(x,y,w,h,title,body):
    c.setFillColor(HexColor(faint));c.roundRect(x,y-h,w,h,7,fill=1,stroke=0)
    p(title,x+12,y-11,w-24,12,teal,bold=True)
    p(body,x+12,y-33,w-24,10.1,navy)
y=page(1,'Video intelligence, locally','Design objective: turn sampled recordings into inspectable evidence, not unverified claims.')
y=section('Problem framing','A review operator needs to navigate video quickly and inspect vehicle and person observations, apparent interaction signals, and image-region occupancy. Evidence should link back to real sampled frames and indicate uncertainty.',y)
y=section('Real-video processing','The production path uses FFmpeg at 4 Hz, YOLO11n for COCO detections, and the Ultralytics ByteTrack tracker for clip-local identities. A worker processes one job at a time. The first 60 seconds are analyzed unless a shorter interval is requested.',y)
box(42,y,244,102,'01  Ingest + decode','Validate local upload and finite duration. Sample at 4 Hz and resize for review. Limit each job to 240 samples.')
box(309,y,244,102,'02  Detect + associate','Run real YOLO + ByteTrack; retain class, confidence, normalized box and optional track ID.')
y-=116
box(42,y,244,102,'03  Analyze + persist','Analyze consecutive ROI occupancy and apparent proximity. Store frame descriptions, events and JPEG evidence.')
box(309,y,244,102,'04  Review + retrieve','FastAPI serves timeline, evidence-linked events and TF-IDF descriptions. SQLite persists completed jobs.')
y-=123
p('Important: production video inference requires installed Ultralytics/PyTorch and model weights. Its actual predictions and real-model latency have not been measured in this environment.',42,y,510,11,amber,bold=True)
c.showPage()
y=page(2,'Algorithms and decisions','Model-based perception, explicit image-plane reasoning, and an optional exploratory anomaly model.')
y=section('Tracking','The official ByteTrack configuration in Ultralytics performs association across detections, including lower-confidence candidates. Track IDs are local to the recording and may switch. The separate synthetic lab tests an educational two-stage association approximation, not the official tracker.',y)
y=section('ROI dwell and proximity','Compute each tracked box center in normalized image coordinates. Reset dwell on gaps or exits; emit an event when consecutive sampled occupancy crosses the chosen elapsed-time threshold. Apparent person-vehicle proximity uses a normalized center-distance threshold of 0.075. This is not calibrated ground distance.',y)
y=section('Isolation Forest','Optional model fits <b>100 trees</b> with contamination 0.05 on a user-selected known-normal initial period. Feature vector: consecutive center displacement per second, nearest vehicle normalized distance, elapsed ROI occupancy. At least 25 valid baseline rows and subsequent observations are required. The remaining segment is scored separately.',y)
y=section('Evidence retrieval','Frame descriptions combine observed classes and attached rule details. Filter by interval and detected class, then rank by cosine similarity of TF-IDF representations. The search is lexical rather than a generative natural-language investigator.',y)
y=section('Data and privacy','SQLite stores records, sampled-frame indexes and event payloads. JPEG evidence remains local. Originals are deleted after processing; recordings can be deleted from the operator interface. The default service binds to localhost.',y)
p('Limitations: camera motion can distort image-plane features; low-FPS source content can repeat; a missed detection is not proof of absence. Georeferenced coordinates require an independent telemetry/calibration pipeline.',42,y,510,11,amber,bold=True)
c.showPage()
y=page(3,'Evidence of validation','Separate controlled service tests, synthetic lab evaluation, and unverified real-world performance.')
# compact metrics
box(42,y,244,83,'48 frames','12-second FFmpeg test clip sampled at 4 Hz, controlled detector outputs.')
box(309,y,244,83,'3 integration tests','Upload, validation, failure handling, persistence, search, evidence and deletion.')
y-=97
box(42,y,244,83,'27 baseline rows','17 later valid person rows scored in the controlled service fixture.')
box(309,y,244,83,'Browser flow passed','Upload to completed review, search, lab link, history, responsive layout and deletion.')
y-=102
y=section('Separate deterministic simulation lab','Five scenarios, 140 generated frames. 1,800 synthetic normal training rows. On 131 verified synthetic person observations, anomaly proxy: 34 TP, 6 FP, 90 TN, 1 FN. These counts describe a deliberately controlled synthetic hazard proxy, not real-world detector accuracy.',y)
y=section('Low-confidence passage','The lab compared a confidence-threshold filter (81 matched observations, 1 ID change) with two-stage association (84 matched observations, 0 ID changes) in one constructed scenario. It does not establish statistical superiority.',y)
y=section('Next validation gate','Install real weights and test on annotated authorized footage. Measure class precision/recall, track continuity and rule precision separately. Record model version, throughput, hardware and failure modes. Test Docker on the target Mac; this environment lacked Docker and ML dependencies.',y)
p('Reference: <link href="https://docs.ultralytics.com/modes/track/" color="#126B67">Ultralytics tracking documentation</link>. Review applicable model and package licenses. Start with Docker Desktop and Start-ByteTrack.command, or the native script. See README for configuration.',42,y,510,10.3,grey)
c.showPage();c.save()
