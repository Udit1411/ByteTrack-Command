"""Independent AI-assisted research prototype. No Groundtrack code or assets.
Synthetic image generator, confidence-aware association, anomaly model, and export."""
from __future__ import annotations
import json, math, sqlite3
from pathlib import Path
from dataclasses import dataclass
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import label
from scipy.optimize import linear_sum_assignment
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import confusion_matrix

ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'
W,H,S=480,320,8
HIGH=.65
LOW=.25
WAIT=2
PALETTE={'person':((242,123,57),(154,83,44)),'forklift':((55,201,210),(40,123,133)),'cart':((231,196,62),(145,125,42))}
SIZES={'person':(1.8,1.8),'forklift':(4.0,2.6),'cart':(2.8,2.3)}
SCENES={
 'routine':('Routine deliveries','Normal traffic through the yard; motion and camera panning without safety incidents.'),
 'occlusion':('Low-confidence passage','A pedestrian has three dim observations; compare confidence-aware and high-only association.'),
 'dwell':('Restricted-lane dwell','A pedestrian remains inside the forklift corridor; sustained occupancy triggers a review.'),
 'proximity':('Close approach','A pedestrian and moving forklift approach within the prescribed separation distance.'),
 'telemetry':('Delayed pose outage','A five-second pose delay exceeds the two-second deadline for a block of frames.'),
}
N=28
def point(obj,t,scene):
    # Coordinates are metres in an original loading-apron layout.
    if obj=='forklift':return (10+t*1.1,25.0)
    if obj=='cart':return (45-t*.65,7.5)
    if obj=='person':
        if scene=='dwell':return (26.0, 15+min(t,8)*1.15 if t<9 else 24.2)
        if scene=='proximity':return (24.0, 13+min(t,12)*1.0 if t<13 else 25.0+(t-13)*.65)
        return (12+t*.85,12.0)
    raise ValueError(obj)
def make_frame(scene,t):
    cam=(30+2.0*math.sin(t/5),20+1.2*math.cos(t/6))
    delay=5 if scene=='telemetry' and 9<=t<=15 else (1 if t%4==0 else 0)
    truth=[]
    for cls in PALETTE:
        x,y=point(cls,t,scene)
        dim=scene=='occlusion' and cls=='person' and 9<=t<=11
        truth.append({'id':cls+'-A','class':cls,'center':[x,y],'dim':dim})
    return {'t':t,'pose':cam,'delay':delay,'truth':truth}
def pixel(x,y,pose):
    return ((x-pose[0])*S+W/2,(y-pose[1])*S+H/2)
def render(frame):
    p=frame['pose']; im=Image.new('RGB',(W,H),(32,44,56)); d=ImageDraw.Draw(im)
    def rect(box,fill,outline=None,width=1):
        a=pixel(box[0],box[1],p);b=pixel(box[2],box[3],p);d.rectangle((*a,*b),fill=fill,outline=outline,width=width)
    rect((1,1,59,39),(49,63,75),(124,144,158),2)
    rect((2,20,58,30),(77,67,49),(168,134,66),2)
    rect((2,3,58,16),(40,77,79),(85,119,121),2)
    for x in range(3,59,4):
        a=pixel(x,20,p);b=pixel(x+2,20,p);d.line((*a,*b),fill=(222,169,77),width=2)
        a=pixel(x,30,p);b=pixel(x+2,30,p);d.line((*a,*b),fill=(222,169,77),width=2)
    for x in (3,13,23,33,43,53):
        rect((x,33,x+5,38),(86,96,105),(120,132,140))
    for x in range(0,61,10):
        a=pixel(x,1,p);b=pixel(x,39,p);d.line((*a,*b),fill=(61,74,84))
    for y in range(0,41,10):
        a=pixel(1,y,p);b=pixel(59,y,p);d.line((*a,*b),fill=(61,74,84))
    for obj in frame['truth']:
        x,y=obj['center']; w,h=SIZES[obj['class']]
        rect((x-w/2,y-h/2,x+w/2,y+h/2),PALETTE[obj['class']][int(obj['dim'])])
    return im

def detect(im,pose=None):
    """Connected components over known synthetic palette; score proxies brightness."""
    a=np.asarray(im); out=[]
    for cls,colors in PALETTE.items():
        masks=[np.all(a==c,axis=2) for c in colors]
        labels,n=label(masks[0]|masks[1])
        for i in range(1,n+1):
            ys,xs=np.where(labels==i)
            if len(xs)<12:continue
            box=[float(xs.min()),float(ys.min()),float(xs.max()+1),float(ys.max()+1)]
            score=.88 if masks[0][ys,xs].mean()>.5 else .39
            x,y=(box[0]+box[2])/2,(box[1]+box[3])/2
            world=None if pose is None else [pose[0]+(x-W/2)/S,pose[1]+(y-H/2)/S]
            wb=None if pose is None else [pose[0]+(box[0]-W/2)/S,pose[1]+(box[1]-H/2)/S,pose[0]+(box[2]-W/2)/S,pose[1]+(box[3]-H/2)/S]
            out.append({'class':cls,'score':score,'box':box,'center':world,'world_box':wb})
    return out

def iou(a,b):
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    aa=(a[2]-a[0])*(a[3]-a[1]);bb=(b[2]-b[0])*(b[3]-b[1])
    return inter/(aa+bb-inter) if aa+bb-inter else 0.0
@dataclass
class Track:
    id:int; cls:str; box:list; center:list; t:int
    vx:float=0.;vy:float=0.
    def predicted(self,t):
        dt=t-self.t
        return [v+(self.vx if i%2==0 else self.vy)*dt for i,v in enumerate(self.box)]
class Tracker:
    """ByteTrack-inspired high/low detection matching; not the official tracker."""
    def __init__(self,low=True):
        self.low=low;self.tracks={};self.next=1
    def reset(self):
        self.tracks.clear()
    def step(self, detections,t):
        # Expire tracks without a nearby observation. Never initialize from low confidence.
        self.tracks={k:v for k,v in self.tracks.items() if t-v.t<=2}
        remaining=list(self.tracks); matched=[]
        high=[d for d in detections if d['score']>=HIGH]
        low=[d for d in detections if LOW<=d['score']<HIGH]
        def associate(candidates,threshold):
            if not candidates or not remaining:return candidates
            ids=remaining[:]
            cost=np.ones((len(ids),len(candidates)))*100
            for i,k in enumerate(ids):
                tr=self.tracks[k]
                for j,d in enumerate(candidates):
                    if d['class']==tr.cls:
                        overlap=iou(tr.predicted(t),d['world_box'])
                        if overlap>=threshold:cost[i,j]=1-overlap
            rows,cols=linear_sum_assignment(cost)
            used=set()
            for i,j in zip(rows,cols):
                if cost[i,j]>=100:continue
                k=ids[i];tr=self.tracks[k];d=candidates[j];dt=max(1,t-tr.t)
                velocity=[(d['center'][n]-tr.center[n])/dt for n in range(2)]
                tr.vx,tr.vy=velocity;tr.box=d['world_box'];tr.center=d['center'];tr.t=t
                remaining.remove(k);used.add(j);matched.append({**d,'track':k,'speed':math.hypot(*velocity),'association':'high' if d['score']>=HIGH else 'recovered','contiguous':dt==1})
            return [d for j,d in enumerate(candidates) if j not in used]
        new=associate(high,.10)
        if self.low:associate(low,.10)
        for d in new:
            k=self.next;self.next+=1
            self.tracks[k]=Track(k,d['class'],d['world_box'],d['center'],t)
            matched.append({**d,'track':k,'speed':0.,'association':'new','contiguous':False})
        return matched

def train_model():
    """Training-only normal feature samples, independent of scenario test frames."""
    r=np.random.default_rng(411)
    data=np.column_stack([r.uniform(.2,1.7,1800),r.uniform(8,28,1800),r.uniform(0,1,1800)])
    model=IsolationForest(n_estimators=100,contamination=.04,random_state=411)
    model.fit(data)
    return model

def in_lane(xy):return 20<=xy[1]<=30 and 2<=xy[0]<=58

def motion_score(a,b,delta=(0,0)):
    if a is None:return None
    # Compare only overlap after translation. Delta comes from matched camera pose.
    dx,dy=delta; dx=int(round(dx));dy=int(round(dy))
    if abs(dx)>=W or abs(dy)>=H:return None
    x0=max(0,dx);x1=min(W,W+dx);y0=max(0,dy);y1=min(H,H+dy)
    return float(np.abs(a[y0-dy:y1-dy,x0-dx:x1-dx].astype(float)-b[y0:y1,x0:x1].astype(float)).mean())

def run_scene(scene,model,write=True):
    trackers={True:Tracker(True),False:Tracker(False)}
    frames=[];events=[]; dwell={};active=set(); prev_image=None;prev_pose=None;last_kept=-10
    identity={mode:{} for mode in trackers};observations={mode:0 for mode in trackers};switches={mode:0 for mode in trackers}
    anomaly_truth=[];anomaly_pred=[]
    for t in range(N):
        source=make_frame(scene,t);im=render(source);valid=source['delay']<=WAIT;pose=source['pose'] if valid else None
        raw=detect(im,pose);rgb=np.asarray(im.convert('L'))
        difference=motion_score(prev_image,rgb)
        stable=motion_score(prev_image,rgb,((prev_pose[0]-pose[0])*S,(prev_pose[1]-pose[1])*S)) if pose is not None and prev_pose else None
        keep=t==0 or stable is None or stable>=1.8 or t-last_kept>=5
        if keep:last_kept=t
        prev_image=rgb;prev_pose=pose
        tracks=[]
        if valid:
            for mode,tr in trackers.items():
                result=tr.step(raw,t)
                for d in result:
                    truth=next(o for o in source['truth'] if o['class']==d['class'])
                    if math.dist(truth['center'],d['center'])>1.:continue
                    observations[mode]+=1
                    prev=identity[mode].get(truth['id'])
                    if prev is not None and prev!=d['track']:switches[mode]+=1
                    identity[mode][truth['id']]=d['track']
                if mode:tracks=result
        else:
            for tr in trackers.values():tr.reset()
            dwell.clear();active.clear()
        if valid:
            # Persist only track IDs observed in this frame; absence breaks dwell.
            persons=[d for d in tracks if d['class']=='person'];forks=[d for d in tracks if d['class']=='forklift']
            current=set();new_dwell={}
            for d in persons:
                k=d['track']; lane=in_lane(d['center'])
                n=dwell.get(k,0)+1 if lane else 0
                new_dwell[k]=n
                nearest=min((math.dist(d['center'],f['center']) for f in forks),default=30.0)
                features=[d['speed'],nearest,min(n,10)]
                score=float(model.decision_function([features])[0])
                # Ground-truth hazard proxy is calculated from hidden scripted positions,
                # not from model output. It is frame-level, not incident-level.
                truth_person=next(o for o in source['truth'] if o['class']=='person')
                truth_fork=next(o for o in source['truth'] if o['class']=='forklift')
                truth_hazard=in_lane(truth_person['center']) or math.dist(truth_person['center'],truth_fork['center'])<4.
                anomaly_truth.append(int(truth_hazard));anomaly_pred.append(int(score<0))
                d.update({'anomaly':round(score,5),'lane_seconds':n,'nearest':round(nearest,2)})
                rules=[('dwell',n>=4,'Review sustained occupancy of the forklift lane.'),
                       ('close',nearest<4 and any(f['contiguous'] and f['speed']>.3 for f in forks),'Pause movement and inspect the separation distance.')]
                for typ,condition,advice in rules:
                    if not condition:continue
                    key=(typ,k);current.add(key)
                    if key not in active:
                        evidence=list(range(t-n+1,t+1)) if typ=='dwell' else [max(0,t-1),t]
                        events.append({'t':t,'ready':t+source['delay'],'type':typ,'track':k,'evidence':evidence,
                            'message':advice,'distance':round(nearest,2)})
            dwell=new_dwell;active=current
        elif t==0 or frames[-1]['verified']:
            events.append({'t':t,'ready':t+WAIT,'type':'health','track':None,'evidence':[t],'message':'Pose expired; ground positions and safety decisions are unknown.'})
        image=f'frames/{scene}-{t:02}.png'
        if write:im.save(DIST/image)
        tags=', '.join(d['class'] for d in raw)
        text=f"At second {t}, {tags or 'no object'} detected. "+('Ground positions verified. ' if valid else 'Telemetry expired; safety unverified. ')
        text+=' '.join(e['message'] for e in events if e['t']==t)
        frames.append({'t':t,'image':image,'verified':valid,'delay':source['delay'],'ready':t+min(source['delay'],WAIT),'pose':source['pose'] if valid else None,'detections':raw,'tracks':tracks,
          'motion':None if difference is None else round(difference,2),'stabilized':None if stable is None else round(stable,2),'keep':keep,'text':text})
    # Track observations and ID changes, not MOT benchmark scores.
    return {'id':scene,'name':SCENES[scene][0],'description':SCENES[scene][1],'frames':frames,'events':events,
      'metrics':{'coverage':sum(f['verified'] for f in frames),'total':len(frames),'high_observations':observations[False],
        'two_stage_observations':observations[True],'high_id_changes':switches[False],'two_stage_id_changes':switches[True],
        'selected':sum(f['keep'] for f in frames),'alerts':sum(e['type']!='health' for e in events),
        'anomaly_truth':anomaly_truth,'anomaly_pred':anomaly_pred}}

def build():
    (DIST/'frames').mkdir(parents=True,exist_ok=True)
    model=train_model(); runs=[run_scene(s,model) for s in SCENES]
    true=[x for r in runs for x in r['metrics'].pop('anomaly_truth')]
    pred=[x for r in runs for x in r['metrics'].pop('anomaly_pred')]
    tn,fp,fn,tp=map(int,confusion_matrix(true,pred,labels=[0,1]).ravel())
    summary={'anomaly':{'tn':tn,'fp':fp,'fn':fn,'tp':tp,'samples':len(true)},'train_samples':1800,
             'note':'Synthetic frame-level hazard proxy, not real-world accuracy. Tracking comparisons count matched observations and ID changes.'}
    records=[]
    db=sqlite3.connect(ROOT/'observations.sqlite')
    db.execute('DROP TABLE IF EXISTS observations')
    db.execute('CREATE TABLE observations (scene TEXT,second INTEGER,description TEXT,classes TEXT,verified INTEGER,PRIMARY KEY(scene,second))')
    for r in runs:
        for f in r['frames']:
            classes=' '.join(d['class'] for d in f['detections'])
            db.execute('INSERT INTO observations VALUES (?,?,?,?,?)',(r['id'],f['t'],f['text'],classes,int(f['verified'])))
            records.append({'scene':r['id'],'t':f['t'],'text':f['text']})
    db.execute('CREATE INDEX time_index ON observations(scene,second)');db.commit();db.close()
    vector=TfidfVectorizer(stop_words='english',token_pattern=r'(?u)\b[a-zA-Z][a-zA-Z0-9]+\b')
    mat=vector.fit_transform([r['text'] for r in records])
    search={'vocab':vector.vocabulary_,'idf':vector.idf_.tolist(),'records':records,'vectors':[list(zip(map(int,mat[i].indices),map(float,mat[i].data))) for i in range(mat.shape[0])]}
    data={'runs':runs,'summary':summary,'search':search}
    (DIST/'data.js').write_text('window.LAB='+json.dumps(data,separators=(',',':'))+';\n')
    (ROOT/'results.json').write_text(json.dumps({'summary':summary,'scenes':[{'name':r['name'],**r['metrics']} for r in runs]},indent=2))
    print((ROOT/'results.json').read_text())

if __name__=='__main__':build()
