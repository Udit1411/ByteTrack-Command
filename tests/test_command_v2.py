import tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from fastapi import HTTPException
from server.command import Engine,fixture,Frame,Pose,Entity
from server.command_sync import align_stream
from server.command_schema import parse_entities
T=datetime(2026,1,1,tzinfo=timezone.utc)
def pose(t,delay=.1,**kw):
    return Pose(timestamp=t,arrival=t+timedelta(seconds=delay),latitude=20.0005,longitude=85.0005,altitude=35,battery=90,wind=3,iso=400,**kw)
def frame(t,ents=(),**kw):return Frame(timestamp=t,caption='controlled observation',entities=list(ents),**kw)
class V2(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.engine=Engine(Path(self.tmp.name)/'db.sqlite')
    def tearDown(self):self.tmp.cleanup()
    def create(self,pid,frames):
        with self.engine.db() as c:c.execute('INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)',(pid,'fixture','running',len(frames),T.isoformat()))
    def run_case(self,pid,frames,poses=None):
        self.create(pid,frames);self.engine.run(pid,frames,telemetry=poses);return self.engine.overview(pid)
    def test_join_causal_duplicate_conflict(self):
        frames=[frame(T),frame(T+timedelta(seconds=1)),frame(T+timedelta(seconds=10)),frame(T+timedelta(seconds=20))]
        poses=[pose(T+timedelta(seconds=1)),pose(T,delay=3),pose(T+timedelta(seconds=10)),pose(T+timedelta(seconds=10)).model_copy(update={'latitude':20.0007}),pose(T+timedelta(seconds=1))]
        aligned=list(align_stream(frames,list(reversed(poses))))
        self.assertEqual([a.status for a in aligned],['missing','matched','conflicting','stale'])
        self.assertEqual(aligned[1].pose.timestamp,frames[1].timestamp)
    def test_late_frame_join_and_no_retro(self):
        fs=[frame(T,arrival=T+timedelta(seconds=5)),frame(T+timedelta(seconds=1))]
        ps=[pose(T,delay=4),pose(T+timedelta(seconds=1),delay=4)]
        a=list(align_stream(fs,ps));self.assertTrue(a[0].pose);self.assertIsNone(a[1].pose)
    def test_parse_normalized_tags_and_conflict(self):
        f=Frame(timestamp=T,caption='[entity kind=vehicle key=truck-1 state=entry authorized=false color=blue]')
        es,source=parse_entities(f);self.assertEqual(source,'caption_tags');self.assertEqual(es[0].color,'blue')
        with self.assertRaises(ValueError):parse_entities(f.model_copy(update={'entities':[Entity(kind='vehicle',key='x',state='entry'),Entity(kind='vehicle',key='x',state='exit')]}))
    def test_stale_visual_hazard_is_retained(self):
        f=frame(T,[Entity(kind='hazard',key='smoke',state='smoke')])
        s=self.run_case('p',[f],[]);self.assertEqual({a['kind'] for a in s['alerts']},{'telemetry','hazard'})
        self.assertEqual(next(a for a in s['alerts'] if a['kind']=='hazard')['zone'],'Unverified')
    def test_escalation_invalidates_approval(self):
        fs=list(fixture('escalation',T));self.create('p',fs);state={};active=set()
        for i,f in enumerate(fs[:8]):self.engine.step('p',i,f,state,active)
        a=self.engine.overview('p')['alerts'][0];rid=a['request']['id']
        for i,f in enumerate(fs[8:],8):self.engine.step('p',i,f,state,active)
        s=self.engine.overview('p');b=s['alerts'][0]
        self.assertEqual(a['id'],b['id']);self.assertEqual(b['severity'],'CRITICAL')
        self.assertEqual([h['event'] for h in b['history']],['opened','escalated'])
        with self.assertRaises(HTTPException):self.engine.decide(b['id'],True,rid)
        with self.assertRaises(HTTPException):self.engine.decide(b['id'],True)
        self.assertFalse(self.engine.decide(b['id'],True,b['request']['id'])['real_command_sent'])
    def test_cleared_incident_rejects_approval_and_reopens(self):
        e=Entity(kind='person',key='p',state='breach')
        fs=[frame(T+timedelta(minutes=i),[e] if i in (0,1,3) else [],pose=pose(T+timedelta(minutes=i))) for i in range(4)]
        s=self.run_case('p',fs);self.assertEqual(len(s['alerts']),2)
        first=next(a for a in s['alerts'] if a['lifecycle']=='cleared')
        self.assertEqual(first['occurrences'],2);self.assertEqual(first['status'],'cancelled')
        with self.assertRaises(HTTPException):self.engine.decide(first['id'],True)
    def test_visit_dedup_exit_and_memory(self):
        times=[T+timedelta(minutes=i) for i in range(5)]
        fs=[frame(t,[Entity(kind='vehicle',key='v',state=st,authorized=True)],pose=pose(t)) for t,st in zip(times,['entry','entry','present','exit','entry'])]
        s=self.run_case('p',fs)
        self.assertEqual(s['visits'][0]['entries'],2)
        s=self.run_case('q',fs);self.assertEqual(s['visits'][0]['entries'],4);self.assertEqual(s['visits'][0]['patrols'],2)
    def test_sustained_wind_and_auto_mock(self):
        s=self.run_case('p',list(fixture('wind',T)))
        a=next(a for a in s['alerts'] if a['kind']=='safety_fault')
        self.assertTrue(a['frame'].endswith('005'));self.assertEqual(a['severity'],'CRITICAL')
        self.assertEqual(len(s['dispatch']),1);self.assertEqual(s['dispatch'][0]['status'],'executed_simulation')
        self.assertEqual(s['patrols'][0]['mission_state'],'return_requested_simulated')
    def test_daylight_and_scope_abstention(self):
        s=self.run_case('p',list(fixture('daytime',T)));self.assertFalse(s['alerts'])
        self.run_case('q',list(fixture('hazard',T)));self.assertFalse(self.engine.ask('smoke',patrol='p')['citations'])
        q=self.engine.ask('smoke',patrol='q');self.assertEqual(len(q['citations']),1)
        self.assertEqual(self.engine.ask('where was it?',patrol='q',topic=q['scope']['topic'])['citations'],q['citations'])
        self.assertFalse(self.engine.ask('no smoke',patrol='q')['citations'])
    def test_mock_srt(self):
        from server.mock_srt import parse_mock_srt
        text='1\n00:00:00,000 --> 00:00:01,000\nlatitude=20.0005 longitude=85.0005 altitude=35 battery=80 wind=3 iso=400 arrival_delay_ms=250'
        poses=parse_mock_srt(text,T);self.assertEqual(poses[0].timestamp,T);self.assertEqual(poses[0].arrival,T+timedelta(milliseconds=250))
        self.assertTrue(next(align_stream([frame(T)],poses)).pose)
        with self.assertRaises(ValueError):parse_mock_srt(text.replace('battery=80','battery=200'),T)
    def test_idempotent_frame_and_legacy_migration(self):
        fs=list(fixture('routine',T));self.create('p',fs);state={};active=set()
        self.engine.step('p',1,fs[1],state,active);self.engine.step('p',1,fs[1],state,active)
        self.assertEqual(len(self.engine.overview('p')['frames']),1);self.assertEqual(self.engine.overview('p')['visits'][0]['entries'],1)
    def test_migrate_v1_rows(self):
        import sqlite3
        p=Path(self.tmp.name)/'legacy.sqlite'
        with sqlite3.connect(p) as c:
            c.executescript("CREATE TABLE patrols(id TEXT PRIMARY KEY,scenario TEXT,status TEXT,total INTEGER,started TEXT); CREATE TABLE frames(id TEXT PRIMARY KEY,patrol TEXT,idx INTEGER,t TEXT,zone TEXT,caption TEXT,payload TEXT,latency REAL); CREATE TABLE alerts(id TEXT PRIMARY KEY,patrol TEXT,frame TEXT,kind TEXT,severity TEXT,message TEXT,action TEXT,status TEXT,latency REAL);")
            c.execute("INSERT INTO patrols VALUES(?,?,?,?,?)",('old','routine','complete',1,T.isoformat()))
            c.execute("INSERT INTO frames VALUES(?,?,?,?,?,?,?,?)",('old:000','old',0,T.isoformat(),'Main gate','Legacy observation','{"fresh":true}',.4))
        e=Engine(p);s=e.overview('old');self.assertEqual(s['frames'][0]['caption'],'Legacy observation');self.assertEqual(s['patrols'][0]['mission_state'],'replay')
if __name__=='__main__':unittest.main()
