import sys, unittest, json, sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from lab import *
class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=train_model()
        cls.runs={s:run_scene(s,cls.model,write=False) for s in SCENES}
    def test_camera_projection(self):
        for t in (0,7,15,27):
            f=make_frame('routine',t)
            predicted=detect(render(f),f['pose'])
            for d in predicted:
                target=next(o for o in f['truth'] if o['class']==d['class'])
                self.assertLess(math.dist(target['center'],d['center']),.2)
    def test_two_stage_recovery(self):
        m=self.runs['occlusion']['metrics']
        self.assertEqual(m['two_stage_observations']-m['high_observations'],3)
        self.assertEqual(m['two_stage_id_changes'],0)
        self.assertEqual(m['high_id_changes'],1)
    def test_low_cannot_initialize(self):
        f=make_frame('occlusion',9)
        low=[d for d in detect(render(f),f['pose']) if d['score']<HIGH]
        self.assertTrue(low)
        self.assertEqual(Tracker().step(low,9),[])
    def test_pose_outage(self):
        r=self.runs['telemetry']
        self.assertEqual(r['metrics']['coverage'],21)
        for f in r['frames'][9:16]:
            self.assertFalse(f['verified'])
            self.assertEqual(f['tracks'],[])
            self.assertTrue(all(d['center'] is None for d in f['detections']))
        self.assertEqual([e['type'] for e in r['events']],['health'])
    def test_hazards_and_routine(self):
        self.assertEqual(self.runs['routine']['metrics']['alerts'],0)
        self.assertTrue(any(e['type']=='dwell' for e in self.runs['dwell']['events']))
        self.assertTrue(any(e['type']=='close' for e in self.runs['proximity']['events']))
        for r in self.runs.values():
            for e in r['events']:
                self.assertTrue(all(0<=i<=e['t'] for i in e['evidence']))
                if e['type']!='health':self.assertTrue(all(r['frames'][i]['verified'] for i in e['evidence']))
    def test_refresh(self):
        for r in self.runs.values():
            previous=0
            for f in r['frames']:
                self.assertLessEqual(f['t']-previous,5)
                if f['keep']:previous=f['t']
    def test_model_nontrivial(self):
        self.assertGreater(self.model.decision_function([[1,15,0]])[0],0)
        self.assertLess(self.model.decision_function([[0,2,8]])[0],0)
    def test_index(self):
        with sqlite3.connect(ROOT/'observations.sqlite') as db:
            self.assertEqual(db.execute('SELECT count(*) FROM observations').fetchone()[0],140)
            self.assertEqual(db.execute('SELECT count(*) FROM observations WHERE verified=0').fetchone()[0],7)
if __name__=='__main__':unittest.main()
