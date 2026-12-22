"""HTTP and pipeline integration. The detector is deliberately stubbed in tests."""
import json,subprocess,tempfile,time,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from server.app import create_app

class StubDetector:
    name="TEST STUB (not actual inference)"
    def __init__(self):self.i=0
    def detect(self,image):
        i=self.i;self.i+=1
        # Position change after the known-normal prefix. Real FFmpeg decoded frames
        # are supplied, but model outputs are controlled test fixtures.
        x=.15 if i<28 else .45
        ds=[{'label':'person','score':.9,'track_id':1,'box':[x,.45,x+.08,.58]},
            {'label':'car','score':.8,'track_id':2,'box':[.55,.45,.68,.60]}]
        if i in (31,32):ds=ds[1:]
        return ds

def make_video(path,seconds=12):
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','lavfi','-i','testsrc2=size=320x240:rate=4','-t',str(seconds),'-c:v','mpeg4','-threads','1',str(path)],check=True)

class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        cls.clip=cls.root/'test.mp4';make_video(cls.clip)
        cls.app=create_app(cls.root/'data',StubDetector);cls.client=TestClient(cls.app)
    @classmethod
    def tearDownClass(cls):
        cls.app.state.executor.shutdown(wait=True);cls.client.close();cls.tmp.cleanup()
    def wait(self,id):
        end=time.monotonic()+25
        while time.monotonic()<end:
            j=self.client.get('/api/jobs/'+id).json()
            if j['status'] in ('complete','failed'):return j
            time.sleep(.1)
        self.fail('Job timeout')
    def test_complete_flow(self):
        c=self.client
        with self.clip.open('rb') as f:
            r=c.post('/api/jobs',files={'file':('fixture.mp4',f,'video/mp4')},data={'baseline_seconds':7,'dwell_seconds':1,'max_seconds':12})
        self.assertEqual(r.status_code,202,r.text);id=r.json()['id'];j=self.wait(id)
        self.assertEqual(j['status'],'complete',j)
        self.assertEqual(j['summary']['detector'],StubDetector.name)
        self.assertEqual(j['summary']['frame_count'],48)
        self.assertEqual(j['summary']['anomaly']['status'],'exploratory')
        self.assertGreater(j['summary']['anomaly']['scored_rows'],0)
        frames=c.get('/api/jobs/'+id+'/frames').json()
        self.assertEqual(len(frames),48);self.assertEqual(frames[-1]['t'],11.75)
        self.assertTrue(any('anomaly_score' in d for f in frames for d in f['detections']))
        self.assertEqual(len(c.get('/api/jobs/'+id+'/frames?start=7.75&end=8&label=person').json()),0)
        resumed=frames[33]['detections'][0];self.assertEqual(resumed['roi_seconds'],0);self.assertIsNone(resumed['speed_norm_s'])
        events=c.get('/api/jobs/'+id+'/events').json()
        self.assertTrue(any(e['kind']=='ROI dwell' and e['evidence'][0]>=33 for e in events),events)
        self.assertTrue(all(0<=i<len(frames) for e in events for i in e['evidence']))
        self.assertTrue(c.get('/api/jobs/'+id+'/frames?q=ROI').json())
        self.assertEqual(c.get('/api/jobs/'+id+'/frames?start=5&end=2').status_code,422)
        self.assertEqual(c.get('/api/jobs/'+id+'/frame/0').headers['content-type'],'image/jpeg')
        # Data exists in SQLite, not a transient in-memory frame list.
        with self.app.state.store.conn() as conn:self.assertEqual(conn.execute("SELECT count(*) FROM frames WHERE job=?",(id,)).fetchone()[0],48)
        self.assertEqual(c.delete('/api/jobs/'+id).status_code,204)
        self.assertEqual(c.get('/api/jobs/'+id).status_code,404)
    def test_invalid_config(self):
        c=self.client
        self.assertEqual(c.post('/api/jobs',files={'file':('x.txt',b'a')}).status_code,415)
        self.assertEqual(c.post('/api/jobs',files={'file':('x.mp4',b'a')},data={'roi':'[0.9,0,0.1,1]'}).status_code,422)
        self.assertEqual(c.post('/api/jobs',files={'file':('x.mp4',b'')}).status_code,422)
    def test_decode_failure(self):
        r=self.client.post('/api/jobs',files={'file':('bad.mp4',b'not a video')})
        self.assertEqual(r.status_code,202)
        j=self.wait(r.json()['id']);self.assertEqual(j['status'],'failed')
        self.assertEqual(self.client.delete('/api/jobs/'+j['id']).status_code,204)

if __name__=='__main__':unittest.main()
