import tempfile, unittest, time
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient
from server.command import Engine,fixture,Start,router
class CommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'cmd.db';self.e=Engine(self.path)
        self.start=datetime(2026,12,22,tzinfo=timezone.utc)
    def tearDown(self):self.tmp.cleanup()
    def feed(self,scenario,pid='p1'):
        items=list(fixture(scenario,self.start));state={};active=set()
        with self.e.db() as c:c.execute("INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)",(pid,scenario,'running',len(items),self.start.isoformat()))
        for n,f in enumerate(items):self.e.step(pid,n,f,state,active)
        with self.e.db() as c:c.execute("UPDATE patrols SET status='complete' WHERE id=?",(pid,))
        return self.e.overview(pid)
    def test_all_matrix(self):
        s=self.feed('all');kinds={a['kind'] for a in s['alerts']}
        self.assertEqual(len(s['frames']),64)
        self.assertTrue({'repeat_visit','loiter','breach','hazard','unauthorized','open_gate','safety_fault','telemetry'}<=kinds,kinds)
        for kind in ('breach','hazard','open_gate','safety_fault','telemetry'):
            self.assertEqual(sum(a['kind']==kind for a in s['alerts']),1)
        self.assertEqual(sum(not f['payload']['fresh'] for f in s['frames']),3)
    def test_memory_and_persistence(self):
        self.feed('routine');s=self.feed('routine','p2');self.assertEqual(s['visits'][0]['entries'],4)
        self.assertEqual(s['visits'][0]['patrols'],2);self.assertEqual(Engine(self.path).overview('p2')['visits'][0]['entries'],4)
    def test_stale_pose_no_location(self):
        s=self.feed('outage');self.assertEqual([f['zone'] for f in s['frames'][2:5]],['Unverified']*3)
        self.assertFalse(any(a['kind']=='loiter' for a in s['alerts']))
    def test_approval(self):
        items=list(fixture('breach',self.start));state={};active=set()
        with self.e.db() as c:c.execute('INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)',('p1','breach','running',8,self.start.isoformat()))
        for n,f in enumerate(items[:4]):self.e.step('p1',n,f,state,active)
        a=self.e.overview('p1')['alerts'][0];result=self.e.decide(a['id'],True,a['request']['id'])
        self.assertFalse(result['real_command_sent']);self.assertEqual(result['status'],'approved_simulation')
        with self.assertRaises(Exception):self.e.decide(a['id'],False)
        with self.e.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM audit').fetchone()[0],1)
    def test_citations_grounded(self):
        s=self.feed('hazard');r=self.e.ask('visible fire smoke');self.assertTrue(r['citations'])
        self.assertTrue(all(c['frame'] in {f['id'] for f in s['frames']} for c in r['citations']))
        self.assertFalse(self.e.ask('penguin glacier')['citations'])
    def test_incremental_http(self):
        app=FastAPI();app.include_router(router(Path(self.tmp.name)/'http.sqlite'));c=TestClient(app)
        pid=c.post('/api/command/patrols',json={'scenario':'breach','rate':.15}).json()['id']
        until=time.monotonic()+5;observed=False
        while time.monotonic()<until:
            s=c.get('/api/command/state',params={'patrol':pid}).json()
            if s['alerts'] and s['patrols'][0]['status']=='running':observed=True
            if s['patrols'][0]['status']!='running':break
            time.sleep(.04)
        self.assertTrue(observed);self.assertEqual(len(s['frames']),8)
if __name__=='__main__':unittest.main()
