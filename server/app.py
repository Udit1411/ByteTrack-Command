from __future__ import annotations
import json, math, os, sqlite3, shutil, threading, uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sklearn.feature_extraction.text import TfidfVectorizer
from .core import analyze, YoloByteTrack, MAX_SECONDS

ROOT=Path(__file__).resolve().parents[1]
MAX_BYTES=150*1024*1024
MAX_JOBS=8

class Store:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.db=self.root/'index.sqlite'
        with self.conn() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY,name TEXT,status TEXT,done INTEGER,total INTEGER,message TEXT,config TEXT,summary TEXT);
            CREATE TABLE IF NOT EXISTS frames (job TEXT,i INTEGER,t REAL,description TEXT,classes TEXT,payload TEXT,PRIMARY KEY(job,i));
            CREATE INDEX IF NOT EXISTS by_job_time ON frames(job,t);
            CREATE TABLE IF NOT EXISTS events (job TEXT,i INTEGER,payload TEXT,PRIMARY KEY(job,i));""")
            c.execute("UPDATE jobs SET status='failed',message='Service restarted before completion.' WHERE status IN ('queued','running')")
    @contextmanager
    def conn(self):
        c=sqlite3.connect(self.db,timeout=30);c.row_factory=sqlite3.Row
        try:yield c;c.commit()
        except: c.rollback();raise
        finally:c.close()
    def get(self,id):
        with self.conn() as c:r=c.execute("SELECT * FROM jobs WHERE id=?",(id,)).fetchone()
        if not r:raise HTTPException(404,"Recording not found")
        d=dict(r);d['config']=json.loads(d['config']);d['summary']=json.loads(d['summary']) if d['summary'] else None
        return d
    def update(self,id,status,done,total,message):
        with self.conn() as c:c.execute("UPDATE jobs SET status=?,done=?,total=?,message=? WHERE id=?",(status,done,total,message,id))
    def finish(self,id,result):
        frames=result.pop('frames');events=result.pop('events')
        summary={**result,'frame_count':len(frames),'event_count':len(events)}
        with self.conn() as c:
            c.executemany("INSERT INTO frames VALUES (?,?,?,?,?,?)",[(id,f['i'],f['t'],f['description'],json.dumps(f['classes']),json.dumps(f)) for f in frames])
            c.executemany("INSERT INTO events VALUES (?,?,?)",[(id,i,json.dumps(e)) for i,e in enumerate(events)])
            c.execute("UPDATE jobs SET status='complete',done=?,total=?,message='Analysis complete',summary=? WHERE id=?",(len(frames),len(frames),json.dumps(summary),id))

def create_app(data_dir=None,detector_factory=YoloByteTrack):
    store=Store(data_dir or os.environ.get('BT_DATA',ROOT/'data'));app=FastAPI(title="ByteTrack Studio",version="1.0")
    executor=ThreadPoolExecutor(max_workers=1);lock=threading.Lock()
    app.state.store=store;app.state.executor=executor
    def process(id,path,config):
        try:
            store.update(id,'running',0,0,'Loading detector')
            result=analyze(path,store.root/id,config,detector_factory,lambda n,m,msg:store.update(id,'running',n,m,msg))
            store.finish(id,result)
        except Exception as e:
            # Error text contains no raw source path or exception traceback.
            msg=str(e) if isinstance(e,(ValueError,RuntimeError)) else "Analysis failed. Inspect the local service logs."
            store.update(id,'failed',0,0,msg[:350])
        finally:path.unlink(missing_ok=True)
    @app.get('/api/health')
    def health():
        import importlib.util
        return {'status':'ok','ffmpeg':shutil.which('ffmpeg') is not None,'ultralytics':importlib.util.find_spec('ultralytics') is not None,
                'detector':'YOLO + ByteTrack','max_seconds':MAX_SECONDS,'data_local':True}
    @app.get('/api/jobs')
    def jobs():
        with store.conn() as c:ids=[r[0] for r in c.execute("SELECT id FROM jobs ORDER BY rowid DESC")]
        return [store.get(id) for id in ids]
    @app.post('/api/jobs',status_code=202)
    def create(file:UploadFile=File(...),roi:str=Form('[0.35,0.35,0.65,0.75]'),dwell_seconds:float=Form(3),
               baseline_seconds:float=Form(0),max_seconds:int=Form(60)):
        try:
            box=[float(x) for x in json.loads(roi)]
            assert len(box)==4 and all(math.isfinite(x) and 0<=x<=1 for x in box) and box[0]<box[2] and box[1]<box[3]
            assert 1<=dwell_seconds<=30 and 0<=baseline_seconds<=30 and 1<=max_seconds<=MAX_SECONDS and baseline_seconds<max_seconds
        except Exception:raise HTTPException(422,"Use an ordered ROI in [0,1], dwell 1–30 s, and baseline shorter than the analysis.")
        suffix=Path(file.filename or '').suffix.lower()
        if suffix not in {'.mp4','.mov','.webm','.mkv'}:raise HTTPException(415,"Choose MP4, MOV, MKV or WebM.")
        config={'roi':box,'dwell_seconds':dwell_seconds,'baseline_seconds':baseline_seconds,'max_seconds':max_seconds}
        id=uuid.uuid4().hex;folder=store.root/id;folder.mkdir();path=folder/('upload'+suffix)
        try:
            size=0
            with path.open('wb') as out:
                while chunk:=file.file.read(1024*1024):
                    size+=len(chunk)
                    if size>MAX_BYTES:raise HTTPException(413,"Video exceeds 150 MB.")
                    out.write(chunk)
            if not size:raise HTTPException(422,"Empty video.")
            with lock,store.conn() as c:
                if c.execute("SELECT count(*) FROM jobs").fetchone()[0]>=MAX_JOBS:raise HTTPException(409,"Delete an old recording first (8-recording local limit).")
                c.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)",(id,Path(file.filename).name[:160],'queued',0,0,'Queued',json.dumps(config),None))
            executor.submit(process,id,path,config)
        except Exception:
            shutil.rmtree(folder,ignore_errors=True)
            raise
        finally:file.file.close()
        return store.get(id)
    @app.get('/api/jobs/{id}')
    def job(id:str):return store.get(id)
    @app.get('/api/jobs/{id}/frames')
    def frames(id:str,start:float=0,end:float=60,label:str='',q:str=''):
        store.get(id)
        if not (math.isfinite(start) and math.isfinite(end) and 0<=start<=end<=60):raise HTTPException(422,"Invalid time window.")
        with store.conn() as c:rows=c.execute("SELECT payload FROM frames WHERE job=? AND t BETWEEN ? AND ? ORDER BY i",(id,start,end)).fetchall()
        result=[json.loads(r['payload']) for r in rows]
        if label:result=[f for f in result if label in f['classes']]
        if q.strip() and result:
            # Lexical retrieval over only the time/class-filtered candidate records.
            try:
                vector=TfidfVectorizer(stop_words='english')
                matrix=vector.fit_transform([f['description'] for f in result]);scores=(matrix@vector.transform([q[:500]]).T).toarray().ravel()
                result=[f for score,f in sorted(zip(scores,result),key=lambda x:(-x[0],x[1]['i'])) if score>0]
            except ValueError:result=[]
        return result
    @app.get('/api/jobs/{id}/events')
    def events(id:str):
        store.get(id)
        with store.conn() as c:return [json.loads(r[0]) for r in c.execute("SELECT payload FROM events WHERE job=? ORDER BY i",(id,))]
    @app.get('/api/jobs/{id}/frame/{i}')
    def image(id:str,i:int):
        store.get(id)
        if not 0<=i<240:raise HTTPException(404,"Frame not found")
        path=store.root/id/'frames'/f'{i:05d}.jpg'
        if not path.is_file():raise HTTPException(404,"Frame not found")
        return FileResponse(path,media_type='image/jpeg')
    @app.delete('/api/jobs/{id}',status_code=204)
    def delete(id:str):
        with lock:
            if store.get(id)['status'] in ('running','queued'):raise HTTPException(409,"Wait for the current analysis.")
            with store.conn() as c:
                for table in ('frames','events'):c.execute(f"DELETE FROM {table} WHERE job=?",(id,))
                c.execute("DELETE FROM jobs WHERE id=?",(id,))
            shutil.rmtree(store.root/id,ignore_errors=True)
    from .command import router
    app.include_router(router(store.root/'command.sqlite'))
    app.mount('/command',StaticFiles(directory=ROOT/'command',html=True),name='command')
    app.mount('/lab',StaticFiles(directory=ROOT/'lab'/'dist',html=True),name='lab')
    app.mount('/',StaticFiles(directory=ROOT/'web',html=True),name='web')
    return app

app=create_app()
