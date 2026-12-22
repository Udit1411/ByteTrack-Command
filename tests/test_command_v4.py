"""Exercise all server presets and validate actual persisted segment tags."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from typing import get_args
from fastapi import FastAPI
from fastapi.testclient import TestClient
from server.command import Engine,fixture,router
from server.command_schema import Start
from server.command_map import catalog

class RecordedRoutes(unittest.TestCase):
    def test_catalog_matches_start_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            app=FastAPI()
            app.include_router(router(Path(folder)/'test.sqlite'))
            with TestClient(app) as c:
                data=c.get('/api/command/map').json()
                self.assertTrue(data['site']['synthetic'])
                self.assertEqual(set(data['scenarios']),set(get_args(Start.model_fields['scenario'].annotation)))
                self.assertEqual(c.post('/api/command/patrols',json={'scenario':'x'}).status_code,422)
                self.assertEqual(c.get('/api/command/state').json()['patrols'],[])
    def test_every_recording_and_gap(self):
        total=0
        with tempfile.TemporaryDirectory() as folder:
            for name,route in catalog()['scenarios'].items():
                with self.subTest(name=name):
                    engine=Engine(Path(folder)/(name+'.sqlite'))
                    items=list(fixture(name,datetime(2026,12,22,tzinfo=timezone.utc)))
                    segments=[p['segment'] for p in route['points']]
                    with engine.db() as db:
                        db.execute("INSERT INTO patrols(id,scenario,status,total,started) VALUES(?,?,?,?,?)",
                                   (name,name,'running',len(items),items[0].timestamp.isoformat()))
                    engine.run(name,items,segments=segments)
                    states=engine.overview(name)
                    self.assertEqual(states['patrols'][0]['status'],'complete')
                    self.assertEqual(len(items),len(states['frames']))
                    total+=len(items)
                    gaps=[]
                    for i,f in enumerate(states['frames']):
                        p=f['payload']
                        self.assertEqual(p['segment'],segments[i])
                        if not p['fresh']:
                            gaps.append(i)
                            self.assertIsNone(p['frame']['pose'])
                            self.assertEqual(f['zone'],'Unverified')
                        else:
                            for axis in ('latitude','longitude'):
                                self.assertEqual(p['frame']['pose'][axis],route['points'][i][axis])
                    self.assertEqual(gaps,{'all':[58,59,60],'outage':[2,3,4]}.get(name,[]))
                    ids={f['id'] for f in states['frames']}
                    for alert in states['alerts']:
                        self.assertTrue(all(h['frame'] in ids for h in alert['history']))
            self.assertEqual(total,157)
