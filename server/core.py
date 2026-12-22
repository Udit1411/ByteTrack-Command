"""Local video analysis: bounded frame decoding, detector adapter and evidence scoring."""
from __future__ import annotations
import json, math, os, subprocess, tempfile
from collections import defaultdict
from pathlib import Path
from typing import Callable
import numpy as np
from PIL import Image
from sklearn.ensemble import IsolationForest

CLASSES={0:"person",1:"bicycle",2:"car",3:"motorcycle",5:"bus",7:"truck"}
VEHICLES=set(CLASSES.values())-{"person"}
MAX_SECONDS=60
FPS=4

def run_process(args,timeout=120):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=False)
    if p.returncode:
        raise RuntimeError("Video decoding failed; use a valid MP4, MOV or WebM file.")
    return p.stdout

def decode_video(path:Path, folder:Path, max_seconds:int=MAX_SECONDS, fps:int=FPS):
    """FFmpeg resampling: timestamps correspond to the uniform sample grid."""
    metadata=json.loads(run_process(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
        "stream=width,height,codec_name:format=duration","-of","json",str(path)],30))
    streams=metadata.get('streams',[])
    if not streams:raise ValueError("No readable video stream.")
    duration=float(metadata.get('format',{}).get('duration') or 0)
    if not math.isfinite(duration) or duration<=0:raise ValueError("A finite video duration is required.")
    width,height=map(int,(streams[0]['width'],streams[0]['height']))
    if width<=0 or height<=0 or width*height>16_000_000:raise ValueError("Video resolution exceeds the 16-megapixel decode limit.")
    folder.mkdir(parents=True,exist_ok=True)
    run_process(["ffmpeg","-nostdin","-v","error","-threads","1","-y","-i",str(path),"-t",str(max_seconds),
       "-an","-sn","-vf",f"fps={fps},scale='min(960,iw)':-2","-q:v","3","-threads","1",str(folder/"%05d.jpg")],150)
    images=sorted(folder.glob("*.jpg"))
    if not images:raise ValueError("No decodable sampled frames.")
    return images[:max_seconds*fps],duration

class YoloByteTrack:
    """Uses the actual Ultralytics tracking integration; no fallback to mock detections."""
    name="Ultralytics YOLO + ByteTrack"
    def __init__(self):
        try:from ultralytics import YOLO
        except ImportError as e:raise RuntimeError("Ultralytics is not installed. Install requirements-ml.txt or use Docker.") from e
        model=os.environ.get('BT_MODEL','yolo11n.pt')
        try:self.yolo=YOLO(model)
        except Exception as e:raise RuntimeError("Could not load YOLO weights. Provide BT_MODEL or allow the initial model download.") from e
        self.device=os.environ.get('BT_DEVICE','cpu')
    def detect(self,image:Image.Image):
        # Ultralytics expects a BGR ndarray for in-memory image arrays.
        bgr=np.ascontiguousarray(np.asarray(image.convert('RGB'))[:,:,::-1])
        r=self.yolo.track(source=bgr,persist=True,tracker="bytetrack.yaml",conf=.1,
                          classes=list(CLASSES),imgsz=640,device=self.device,verbose=False)[0]
        b=r.boxes
        if b is None or not len(b):return []
        boxes=b.xyxyn.detach().cpu().numpy()
        conf=b.conf.detach().cpu().numpy()
        labels=b.cls.detach().cpu().numpy().astype(int)
        ids=b.id.detach().cpu().numpy().astype(int) if b.id is not None else [None]*len(boxes)
        return [dict(label=CLASSES[int(c)],score=float(s),track_id=int(i) if i is not None else None,
                     box=[float(max(0,min(1,x))) for x in xy])
                for xy,s,c,i in zip(boxes,conf,labels,ids) if c in CLASSES]

def center(d):a,b,c,e=d['box'];return ((a+c)/2,(b+e)/2)
def within(xy,roi):return roi[0]<=xy[0]<=roi[2] and roi[1]<=xy[1]<=roi[3]
def sanitize(d):
    if d.get('label') not in CLASSES.values():return None
    try:
        box=[float(x) for x in d['box']];score=float(d['score'])
        track=int(d['track_id']) if d.get('track_id') is not None else None
    except (KeyError,TypeError,ValueError,OverflowError):return None
    if len(box)!=4 or not all(math.isfinite(x) and 0<=x<=1 for x in box) or not 0<=score<=1 or box[0]>=box[2] or box[1]>=box[3]:return None
    return {'label':d['label'],'score':round(score,4),'track_id':track,'box':[round(x,5) for x in box]}

def analyze(path:Path,jobdir:Path,config:dict,detector_factory:Callable=YoloByteTrack,progress=lambda *args:None):
    """Analyze actual decoded frames. Tracks are clip-local and image coordinates only."""
    evidence=jobdir/'frames';evidence.mkdir(parents=True,exist_ok=True)
    fps=FPS; roi=config['roi']; dwell_seconds=config['dwell_seconds']; baseline=config['baseline_seconds']
    detector=detector_factory()
    frames=[];events=[];last={};started={};active=set();features=[]
    with tempfile.TemporaryDirectory(prefix="decode-",dir=jobdir) as tmp:
        progress(0,0,"Decoding video")
        samples,duration=decode_video(path,Path(tmp),config['max_seconds'],fps)
        for i,p in enumerate(samples):
            t=round(i/fps,3); image=Image.open(p).convert('RGB')
            detections=[d for raw in detector.detect(image) if (d:=sanitize(raw)) is not None]
            tracked=[d for d in detections if d['track_id'] is not None]
            persons=[d for d in tracked if d['label']=='person']
            vehicles=[d for d in detections if d['label'] in VEHICLES]
            present=set();current=set()
            for d in tracked:
                key=(d['label'],d['track_id'])
                if key in present:continue
                present.add(key);xy=center(d)
                previous=last.get(key);consecutive=previous is not None and i-previous[0]==1
                speed=math.dist(xy,previous[1])*fps if consecutive else None
                inside=within(xy,roi)
                if inside:
                    if not consecutive or key not in started:started[key]=(i,t)
                else:started.pop(key,None)
                elapsed=round(t-started[key][1],3) if key in started else 0.
                d.update({'speed_norm_s':None if speed is None else round(speed,5),'roi_seconds':elapsed,'inside_roi':inside})
                if d['label']=='person':
                    nearest=min((math.dist(xy,center(v)) for v in vehicles),default=1.5)
                    d['nearest_vehicle_image']=round(nearest,5)
                    if speed is not None:features.append((i,key,t,[speed,nearest,elapsed],d))
                    if inside and elapsed>=dwell_seconds:
                        event_key=('dwell',key);current.add(event_key)
                        if event_key not in active:
                            first=started[key][0]
                            events.append({'kind':'ROI dwell','t':t,'track':d['track_id'],'evidence':[first,i],
                                'detail':f"Person track {d['track_id']} has {elapsed:g} s of consecutive sampled ROI occupancy. Review the image region."})
                    # This is image-plane proximity, explicitly not physical separation.
                    if nearest<.075:
                        event_key=('proximity',key);current.add(event_key)
                        if event_key not in active:
                            events.append({'kind':'Image proximity','t':t,'track':d['track_id'],'evidence':[i],
                                'detail':f"Person track {d['track_id']} and a vehicle appear close in the image. Physical distance is not established."})
                last[key]=(i,xy)
            for k in list(started):
                if k not in present:started.pop(k,None)
            active=current
            # Bound state for track IDs that expire.
            last={k:v for k,v in last.items() if i-v[0]<=fps*4}
            counts=defaultdict(int)
            for d in detections:counts[d['label']]+=1
            desc=", ".join(f"{n} {cls}" for cls,n in sorted(counts.items())) or "No target detection"
            imgname=f"{i:05d}.jpg";image.save(evidence/imgname,quality=83)
            frames.append({'i':i,'t':t,'w':image.width,'h':image.height,'image':imgname,'detections':detections,
                           'description':desc,'classes':sorted(counts)})
            progress(i+1,len(samples),"Tracking video")
    train=[v for _,_,t,v,_ in features if baseline and t<baseline]
    held=[item for item in features if baseline and item[2]>=baseline]
    anomalies={'status':'disabled','train_rows':len(train),'scored_rows':0,'flagged_rows':0}
    if baseline and len(train)>=25 and held:
        model=IsolationForest(n_estimators=100,contamination=.05,random_state=411).fit(train)
        scores=model.decision_function([x[3] for x in held])
        for (_,_,_,_,d),score in zip(held,scores):d['anomaly_score']=round(float(score),6)
        anomalies={'status':'exploratory','train_rows':len(train),'scored_rows':len(held),'flagged_rows':sum(float(x)<0 for x in scores)}
    elif baseline:anomalies['status']='insufficient baseline rows or held-out frames'
    events_by_frame=defaultdict(list)
    for e in events:events_by_frame[e['evidence'][-1]].append(e['detail'])
    for f in frames:
        f['description']+=(". "+" ".join(events_by_frame[f['i']])) if f['i'] in events_by_frame else "."
    return {'detector':detector.name,'duration':duration,'fps':fps,'limited':duration>config['max_seconds'],
      'frames':frames,'events':events,'anomaly':anomalies,'roi':roi,
      'disclaimer':'Track IDs are local to this clip; all locations and distances are image-plane quantities. No ground calibration or physical-safety assertion.'}
