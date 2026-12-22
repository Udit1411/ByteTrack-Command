"""Incremental simulation agent: typed evidence, context, lifecycle and mock action journal."""
from __future__ import annotations
import json,sqlite3,threading,time,uuid,re
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
from pathlib import Path
from fastapi import APIRouter,HTTPException
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .command_schema import Pose,Entity,Frame,Start,CustomPatrol,StreamPatrol,SRTPatrol,Query,Decision,zone,parse_entities
from .command_sync import align_stream,Aligned
from .command_map import coordinates, catalog, legs, ROUTES

def fixture(scenario, start):
    names=legs(scenario)
    offset=0
    for name in names:
        for n in range(len(ROUTES[name])):
            t=start+timedelta(minutes=offset+n,hours=12 if name=='daytime' else 0)
            battery=18 if name=='fault' and n>=4 else 90-n
            wind=14 if name in ('fault','wind') and n>=4 else 4
            latitude,longitude=coordinates(name,n)
            pose=Pose(timestamp=t,arrival=t+timedelta(seconds=5 if name=='outage' and n in (2,3,4) else .2),
                 latitude=latitude,longitude=longitude,altitude=35,battery=battery,wind=wind,iso=400)
            es=[];caption='No simulated entity in view'
            if name=='routine' and n in (1,2,5,6):
                es=[Entity(kind='vehicle',key='delivery-07',state='entry' if n in (1,5) else 'present',authorized=True,color='blue',vehicle_type='delivery')];caption='Scheduled blue delivery vehicle at main gate'
            if name in ('loiter','escalation','daytime') and n>=1:
                es=[Entity(kind='person',key='person-demo-1')];caption='Simulated person visible during daytime' if name=='daytime' else 'Simulated person lingering near gate after hours'
            if name=='breach' and n in (3,4):
                es=[Entity(kind='person',key='person-demo-2',state='breach')];caption='Simulated perimeter breach at fenced zone'
            if name=='hazard' and n in (3,4):
                es=[Entity(kind='hazard',key='smoke-demo',state='smoke')];caption='Simulated visible smoke near site'
            if name=='vehicle' and n in (2,3):
                es=[Entity(kind='vehicle',key='unknown-04',state='entry' if n==2 else 'present',authorized=False)];caption='Simulated unscheduled vehicle at gate'
            if name=='gate' and n>=3:
                es=[Entity(kind='gate',key='gate-A',state='open')];caption='Simulated main gate open after closing'
            if name in ('fault','wind') and n>=4:caption='Drone telemetry safety exception'
            if name=='outage' and n>=1:
                es=[Entity(kind='person',key='person-demo-3')];caption='Person observed; calibrate location using fresh telemetry'
            yield Frame(timestamp=t,caption=caption,entities=es,pose=pose)
        offset+=len(ROUTES[name])

LEVEL={'INFO':0,'WARNING':1,'CRITICAL':2,'EMERGENCY':3}
TOPICS={
 'breach':('breach','intrusion','perimeter breach','climbing fence'),
 'hazard':('smoke','fire','flame','hazard','spill'),
 'loiter':('loiter','lingering','dwell','loitering'),
 'unauthorized':('unauthorized','unrecognized','unscheduled'),
 'open_gate':('open gate','gate open','open door'),
 'repeat_visit':('repeat visit','repeat vehicle','returning vehicle','vehicle entries','visit count'),
 'safety_fault':('battery','wind','safety fault','rtl','return to dock'),
 'telemetry':('stale','missing telemetry','late pose','telemetry outage','unverified'),
}
ALIASES={'linger':'loiter','lingering':'loiter','dwell':'loiter','loitering':'loiter','truck':'vehicle','car':'vehicle',
'automobile':'vehicle','flame':'smoke','fire':'smoke','intrusion':'breach','unscheduled':'unauthorized','unknown':'unauthorized'}
def normalize(s):return ' '.join(ALIASES.get(w,w) for w in re.findall(r'[a-z0-9_-]+',s.lower()))
vectorizer=HashingVectorizer(n_features=4096,alternate_sign=False,stop_words='english',ngram_range=(1,2))
def now():return datetime.now(timezone.utc).isoformat()
def jsonstr(v):return json.dumps(v,separators=(',',':'))
def fmt(r):return dict(r)

class Engine:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.lock=threading.RLock()
        with self.db() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS patrols(id TEXT PRIMARY KEY,scenario TEXT,status TEXT,total INTEGER,started TEXT);
            CREATE TABLE IF NOT EXISTS frames(id TEXT PRIMARY KEY,patrol TEXT,idx INTEGER,t TEXT,zone TEXT,caption TEXT,payload TEXT,latency REAL);
            CREATE INDEX IF NOT EXISTS frame_time ON frames(t,zone);
            CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY,patrol TEXT,frame TEXT,kind TEXT,severity TEXT,message TEXT,action TEXT,status TEXT,latency REAL);
            CREATE TABLE IF NOT EXISTS visits(frame TEXT,entity TEXT,patrol TEXT,t TEXT,PRIMARY KEY(frame,entity));
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,alert TEXT,decision TEXT,t TEXT);
            CREATE TABLE IF NOT EXISTS incident_history(id INTEGER PRIMARY KEY AUTOINCREMENT,incident TEXT,frame TEXT,event TEXT,severity TEXT,detail TEXT,t TEXT);
            CREATE TABLE IF NOT EXISTS dispatch(id TEXT PRIMARY KEY,incident TEXT,patrol TEXT,frame TEXT,action TEXT,status TEXT,created TEXT,decided TEXT);
            CREATE TABLE IF NOT EXISTS telemetry_log(patrol TEXT, sample TEXT, captured TEXT, arrival TEXT, payload TEXT, PRIMARY KEY(patrol,sample));
            CREATE TABLE IF NOT EXISTS sightings(frame TEXT,patrol TEXT,kind TEXT,entity TEXT,t TEXT,zone TEXT,attributes TEXT,PRIMARY KEY(frame,kind,entity));
            CREATE INDEX IF NOT EXISTS sightings_lookup ON sightings(kind,entity,t);
            """)
            def add(table,name,definition):
                if name not in [x[1] for x in c.execute(f'PRAGMA table_info({table})')]:c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')
            for name,definition in {'entity':"TEXT NOT NULL DEFAULT ''",'zone':"TEXT NOT NULL DEFAULT 'Unverified'",
                'lifecycle':"TEXT NOT NULL DEFAULT 'legacy'",'last_frame':"TEXT",'occurrences':"INTEGER NOT NULL DEFAULT 1",
                'opened_at':"TEXT",'updated_at':"TEXT"}.items():add('alerts',name,definition)
            add('frames','ingested_at','REAL')
            add('patrols','mission_state',"TEXT NOT NULL DEFAULT 'replay'")
            c.execute("UPDATE patrols SET status='interrupted' WHERE status='running'")
            c.execute("UPDATE alerts SET lifecycle='interrupted',status=CASE WHEN status='pending' THEN 'cancelled' ELSE status END WHERE lifecycle='open'")
            c.execute("UPDATE dispatch SET status='cancelled',decided=? WHERE status='pending'",(now(),))
            c.execute("UPDATE alerts SET status='cancelled' WHERE status='pending' AND id IN (SELECT incident FROM dispatch WHERE status='cancelled')")
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=15);c.row_factory=sqlite3.Row
        try:yield c;c.commit()
        except: c.rollback();raise
        finally:c.close()
    def launch(self,request):
        start=datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)
        segments=[name for name in legs(request.scenario) for _ in ROUTES[name]]
        return self.launch_items(request.scenario,list(fixture(request.scenario,start)),request.rate,segments=segments)
    def launch_items(self,scenario,items,rate,telemetry=None,segments=None):
        if len({f.timestamp for f in items})!=len(items):raise HTTPException(422,'Duplicate frame captures')
        try:
            for f in items:parse_entities(f)
        except ValueError as e:raise HTTPException(422,str(e)) from e
        pid=uuid.uuid4().hex[:12];start=min(f.timestamp for f in items)
        with self.lock,self.db() as c:
            if c.execute("SELECT count(*) FROM patrols WHERE status='running'").fetchone()[0]:raise HTTPException(409,'A patrol is already running')
            if c.execute("SELECT count(*) FROM patrols").fetchone()[0]>=100:raise HTTPException(409,'Local prototype patrol limit reached; archive database first.')
            c.execute("INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)",(pid,scenario,'running',len(items),start.isoformat()))
        threading.Thread(target=self.run,args=(pid,items,rate,telemetry,segments),daemon=True).start()
        return pid
    def run(self,pid,items,rate=0,telemetry=None,segments=None):
        state={};active=set()
        try:
            for n,aligned in enumerate(align_stream(items,telemetry)):
                self.step(pid,n,aligned.frame,state,active,aligned=aligned,segment=segments[n] if segments else None)
                if rate:time.sleep(rate)
            # Archived after replay to avoid exposing future arrivals as live evidence.
            with self.db() as c:
                raw=list(telemetry or [])+[f.pose for f in items if f.pose]
                for i,p in enumerate(sorted(raw,key=lambda p:p.arrival)):
                    c.execute('INSERT OR IGNORE INTO telemetry_log VALUES(?,?,?,?,?)',(pid,str(i),p.timestamp.isoformat(),p.arrival.isoformat(),p.model_dump_json()))
            self.finish(pid)
        except Exception:
            with self.db() as c:c.execute("UPDATE patrols SET status='failed' WHERE id=?",(pid,))
            raise
    def finish(self,pid):
        with self.db() as c:
            c.execute("UPDATE patrols SET status='complete' WHERE id=?",(pid,))
            # Unresolved evidence at end is not proof of resolution. Pending decisions stay
            # available for review of the last observation; no real command can be sent.
            c.execute("UPDATE alerts SET lifecycle='end_of_recording' WHERE patrol=? AND lifecycle='open'",(pid,))
    def _history(self,c,aid,fid,event,severity,detail,t):
        c.execute("INSERT INTO incident_history(incident,frame,event,severity,detail,t) VALUES(?,?,?,?,?,?)",(aid,fid,event,severity,detail,t))
    def _dispatch(self,c,aid,pid,fid,kind,action,approval):
        # Mock only: the adapter can update a journal and simulated mission state, never transmit.
        if not approval and kind!='safety_fault':return 'recorded'
        status='pending' if approval else 'executed_simulation'
        rid=uuid.uuid4().hex[:16]
        c.execute("INSERT INTO dispatch VALUES(?,?,?,?,?,?,?,?)",(rid,aid,pid,fid,action,status,now(),None if approval else now()))
        if kind=='safety_fault' and not approval:
            c.execute("UPDATE patrols SET mission_state='return_requested_simulated' WHERE id=?",(pid,))
            c.execute("INSERT INTO audit(alert,decision,t) VALUES(?,?,?)",(aid,status,now()))
        return status
    def step(self,pid,n,f,state,active,aligned=None,segment=None):
        aligned=aligned or next(align_stream([f]))
        begin=aligned.received;fid=f'{pid}:{n:03}';t=f.timestamp.isoformat();p=aligned.pose
        fresh=p is not None;z=zone(p) if p else 'Unverified'
        entities,source=parse_entities(f);f=f.model_copy(update={'pose':p,'entities':entities})
        signals={};seen=set();after_hours=f.timestamp.hour<6 or f.timestamp.hour>=22
        def signal(kind,key,severity,message,action,approval=False):
            signals[(kind,key)]=(severity,message,action,approval)
        def continuity(previous,max_gap=61):
            return previous is not None and 0<(f.timestamp-previous['last']).total_seconds()<=max_gap and previous.get('zone')==z
        def cancel(c,aid):
            c.execute("UPDATE dispatch SET status='cancelled',decided=? WHERE incident=? AND status='pending'",(now(),aid))
        with self.lock,self.db() as c:
            if c.execute("SELECT 1 FROM frames WHERE id=?",(fid,)).fetchone():return
            if not fresh:signal('telemetry','drone','WARNING',f'Telemetry {aligned.status}; location unverified.','Review synchronization')
            # Consecutive valid wind observations; battery threshold immediate.
            prevwind=state.get(('drone','wind'))
            wind_count=(prevwind['count']+1 if prevwind and 0<(f.timestamp-prevwind['last']).total_seconds()<=61 else 1) if p and p.wind>12 else 0
            state[('drone','wind')]={'last':f.timestamp,'zone':z,'count':wind_count}
            if p and (p.battery<25 or wind_count>=2):
                severity='CRITICAL' if p.battery<15 or wind_count>=4 else 'WARNING'
                signal('safety_fault','drone',severity,'Simulated low battery or sustained high wind.','Simulated return-to-dock request',False)
            for e in entities:
                k=(e.kind,e.key);seen.add(k);previous=state.get(k)
                contiguous=continuity(previous)
                if e.state=='exit':
                    state.pop(k,None);continue
                start=previous['start'] if contiguous and fresh else f.timestamp
                # A change of entity state does not establish entry repeatedly.
                entered=e.kind=='vehicle' and e.state=='entry' and fresh and not (contiguous and previous.get('inside'))
                inside=bool(fresh and (e.state=='entry' or (contiguous and previous.get('inside'))))
                state[k]={'last':f.timestamp,'start':start,'zone':z,'inside':inside}
                attrs=e.model_dump(mode='json')
                c.execute("INSERT INTO sightings VALUES(?,?,?,?,?,?,?)",(fid,pid,e.kind,e.key,t,z,jsonstr(attrs)))
                elapsed=(f.timestamp-start).total_seconds()
                if fresh and e.kind=='person' and after_hours and elapsed>300 and z=='Main gate':
                    severity='CRITICAL' if elapsed>=600 else 'WARNING'
                    signal('loiter',e.key,severity,f'After-hours dwell {int(elapsed/60)} simulated minutes at main gate.','Request operator review',True)
                # Visual-only evidence is retained even if location is unverified.
                if e.kind=='person' and e.state=='breach':signal('breach',e.key,'CRITICAL','Simulated perimeter breach; location '+z+'.','Notify operator to verify',True)
                if e.kind=='hazard':signal('hazard',e.key,'EMERGENCY',f'Simulated {e.state} observation; location {z}.','Request emergency review',True)
                if fresh and e.kind=='gate' and e.state=='open' and after_hours:signal('open_gate',e.key,'WARNING','Gate open after closing.','Request site check',True)
                if fresh and e.kind=='vehicle' and e.authorized is False and (e.state=='entry' or inside):
                    signal('unauthorized',e.key,'WARNING','Unscheduled simulated vehicle entry/continued presence.','Notify site operator',True)
                if entered:
                    c.execute("INSERT OR IGNORE INTO visits VALUES(?,?,?,?)",(fid,e.key,pid,t))
                    count=c.execute("SELECT count(*) FROM visits WHERE entity=? AND substr(t,1,10)=?",(e.key,t[:10])).fetchone()[0]
                    if count>=2:signal('repeat_visit',e.key,'INFO',f'Synthetic vehicle {e.key}: {count} verified entries on {t[:10]}.','Record visit')
            for k in list(state):
                if k!=('drone','wind') and (k not in seen or not fresh):state.pop(k,None)
            open_rows={(r['kind'],r['entity']):r for r in c.execute("SELECT * FROM alerts WHERE patrol=? AND lifecycle='open'",(pid,))}
            generated=[]
            for i,((kind,key),(severity,message,action,approval)) in enumerate(signals.items()):
                row=open_rows.pop((kind,key),None)
                if row:
                    aid=row['id'];is_escalated=LEVEL[severity]>LEVEL[row['severity']]
                    peak=severity if is_escalated else row['severity']
                    c.execute("UPDATE alerts SET last_frame=?,updated_at=?,occurrences=occurrences+1,severity=?,message=? WHERE id=?",(fid,t,peak,message,aid))
                    if is_escalated:
                        cancel(c,aid);status=row['status'] if kind=='safety_fault' and row['status']=='executed_simulation' else self._dispatch(c,aid,pid,fid,kind,action,approval)
                        c.execute("UPDATE alerts SET status=?,action=? WHERE id=?",(status,action,aid))
                        self._history(c,aid,fid,'escalated',severity,message,t);generated.append({'kind':kind,'event':'escalated','id':aid})
                else:
                    aid=f'{fid}:{i:02}';status=self._dispatch(c,aid,pid,fid,kind,action,approval)
                    c.execute("""INSERT INTO alerts(id,patrol,frame,kind,severity,message,action,status,latency,entity,zone,lifecycle,last_frame,occurrences,opened_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(aid,pid,fid,kind,severity,message,action,status,0,key,z,'open',fid,1,t,t))
                    self._history(c,aid,fid,'opened',severity,message,t);generated.append({'kind':kind,'event':'opened','id':aid})
            for (kind,key),row in open_rows.items():
                aid=row['id'];life='unverified' if not fresh and kind not in ('breach','hazard','telemetry') else 'cleared'
                cancel(c,aid)
                c.execute("UPDATE alerts SET lifecycle=?,updated_at=?,status=CASE WHEN status='pending' THEN 'cancelled' ELSE status END WHERE id=?",(life,t,aid))
                self._history(c,aid,fid,life,row['severity'],'Signal no longer supported by current observation; not proof of physical safety',t)
            active.clear();active.update(signals)
            payload={'segment':segment,'frame':f.model_dump(mode='json'),'fresh':fresh,'zone':z,'sync':{'status':aligned.status,'pose_age_ms':aligned.lag_ms,'simulated_wait_ms':aligned.wait_ms},'entity_source':source,'alerts':[x['kind'] for x in generated],'transitions':generated}
            c.execute("INSERT INTO frames(id,patrol,idx,t,zone,caption,payload,latency,ingested_at) VALUES(?,?,?,?,?,?,?,?,?)",(fid,pid,n,t,z,f.caption,jsonstr(payload),0,aligned.received_wall))
        # Measure ingest/join + processing + transactional commit (excluding simulated wait and polling).
        latency=(time.perf_counter()-begin)*1000
        with self.db() as c:
            c.execute("UPDATE frames SET latency=? WHERE id=?",(latency,fid))
            c.execute("UPDATE alerts SET latency=? WHERE frame=?",(latency,fid))
        return latency
    def overview(self,pid=None):
        with self.db() as c:
            # A poll must not mix a new incident with frames from an earlier commit.
            c.execute('BEGIN')
            patrols=[fmt(r) for r in c.execute("SELECT * FROM patrols ORDER BY rowid DESC LIMIT 100")]
            pid=pid or (patrols[0]['id'] if patrols else '')
            frames=[fmt(r) for r in c.execute("SELECT * FROM frames WHERE patrol=? ORDER BY idx",(pid,))]
            for f in frames:f['payload']=json.loads(f['payload'])
            alerts=[fmt(r) for r in c.execute("SELECT * FROM alerts WHERE patrol=? ORDER BY rowid DESC",(pid,))]
            dispatch=[fmt(r) for r in c.execute("SELECT * FROM dispatch WHERE patrol=? ORDER BY rowid DESC",(pid,))]
            for a in alerts:
                a['history']=[fmt(r) for r in c.execute("SELECT * FROM incident_history WHERE incident=? ORDER BY id",(a['id'],))]
                a['request']=next((d for d in dispatch if d['incident']==a['id'] and d['status']=='pending'),None)
            telemetry_archived=c.execute('SELECT count(*) FROM telemetry_log WHERE patrol=?',(pid,)).fetchone()[0]
            visits=[fmt(r) for r in c.execute("SELECT entity,count(*) AS entries,count(distinct patrol) AS patrols,max(t) AS last_seen FROM visits GROUP BY entity ORDER BY entries DESC")]
            memory=[fmt(r) for r in c.execute("SELECT kind,entity,count(*) AS observations,count(distinct patrol) AS patrols,max(t) AS last_seen FROM sightings WHERE zone!='Unverified' AND kind IN ('person','vehicle') GROUP BY kind,entity ORDER BY patrols DESC,observations DESC LIMIT 100")]
            avg=sum(f['latency'] for f in frames)/len(frames) if frames else 0
        return {'patrols':patrols,'frames':frames,'alerts':alerts,'dispatch':dispatch,'visits':visits,'memory':memory,'telemetry_archived':telemetry_archived,'mean_processing_ms':round(avg,3),'simulation':True}
    def decide(self,aid,approve,request_id=None):
        with self.lock,self.db() as c:
            row=c.execute("SELECT status,lifecycle FROM alerts WHERE id=?",(aid,)).fetchone()
            if not row:raise HTTPException(404,'Alert not found')
            d=c.execute("SELECT * FROM dispatch WHERE incident=? AND status='pending' ORDER BY rowid DESC LIMIT 1",(aid,)).fetchone()
            versions=c.execute('SELECT count(*) FROM dispatch WHERE incident=?',(aid,)).fetchone()[0]
            if not d or (versions>1 and not request_id) or row['status']!='pending' or row['lifecycle'] not in ('open','end_of_recording') or (request_id and d['id']!=request_id):
                raise HTTPException(409,'Decision is stale, resolved, or already recorded')
            status='approved_simulation' if approve else 'rejected'
            c.execute("UPDATE dispatch SET status=?,decided=? WHERE id=?",(status,now(),d['id']))
            c.execute("UPDATE alerts SET status=? WHERE id=?",(status,aid))
            c.execute("INSERT INTO audit(alert,decision,t) VALUES(?,?,?)",(aid,status,now()))
        return {'status':status,'request_id':d['id'],'real_command_sent':False}
    def ask(self,q,patrol=None,zone_filter=None,topic=None,start=None,end=None):
        from .command_retrieval import investigate
        return investigate(self,q,patrol,zone_filter,topic,start,end)

def router(path):
    engine=Engine(path);r=APIRouter(prefix='/api/command')
    @r.post('/patrols',status_code=202)
    def start(body:Start):return {'id':engine.launch(body)}
    @r.post('/custom',status_code=202)
    def custom(body:CustomPatrol):return {'id':engine.launch_items('custom',body.frames,body.rate)}
    @r.post('/stream',status_code=202)
    def stream(body:StreamPatrol):return {'id':engine.launch_items('stream',body.frames,body.rate,body.telemetry)}
    @r.post('/stream/srt',status_code=202)
    def stream_srt(body:SRTPatrol):
        from .mock_srt import parse_mock_srt
        try:poses=parse_mock_srt(body.srt,body.start)
        except ValueError as e:raise HTTPException(422,str(e)) from e
        return {'id':engine.launch_items('mock-srt',body.frames,body.rate,poses)}
    @r.get('/map')
    def map_catalog():return catalog()
    @r.get('/state')
    def state(patrol:str|None=None):return engine.overview(patrol)
    @r.post('/alerts/{aid}/decision')
    def decision(aid:str,body:Decision):return engine.decide(aid,body.approve,body.request_id)
    @r.post('/ask')
    def ask(body:Query):
        if body.start and body.end and body.start>body.end:raise HTTPException(422,'Invalid time range')
        return engine.ask(body.question,body.patrol,body.zone,body.topic,body.start,body.end)
    return r
