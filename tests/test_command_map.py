from datetime import datetime,timezone
import unittest
from server.command import fixture
from server.command_map import catalog,coordinates,ROUTES
from server.command_schema import zone
from server.command_sync import align_stream

class MapFixtures(unittest.TestCase):
    def setUp(self):
        self.start=datetime(2026,1,1,tzinfo=timezone.utc)
    def test_distinct_moving_routes(self):
        routes=catalog()['scenarios']
        paths=[]
        for name,route in routes.items():
            actual=list(fixture(name,self.start))
            coords=[(f.pose.latitude,f.pose.longitude) for f in actual]
            self.assertEqual(coords,[(p['latitude'],p['longitude']) for p in route['points']])
            self.assertGreater(len(set(coords)),1,name)
            paths.append(tuple(coords))
        self.assertEqual(len(paths),len(set(paths)))
    def test_scenario_zones_and_unverified(self):
        for name in ('routine','loiter','escalation','vehicle','gate','daytime'):
            frames=list(fixture(name,self.start))
            self.assertTrue(all(zone(f.pose)=='Main gate' for f in frames if f.entities),name)
        for name in ('hazard','breach'):
            frames=list(fixture(name,self.start))
            self.assertTrue(all(zone(f.pose)=='Loading yard' for f in frames if f.entities),name)
        outage=list(align_stream(list(fixture('outage',self.start))))
        self.assertEqual([a.status for a in outage],['matched','matched','stale','stale','stale','matched','matched','matched'])
        self.assertTrue(all(a.pose is None for a in outage[2:5]))
if __name__=='__main__':unittest.main()
