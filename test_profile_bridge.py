import copy
import tempfile
import unittest
from pathlib import Path
from profile_bridge import bridge, diagnose_csv


def fixture():
    z=[100,101,102,108,104,105,106,107,108]
    return {'name':'test','route':{'points':[[i*10.,0,v-100] for i,v in enumerate(z)],
            'altitudes':z,'source':'synthetic'},'settings':{}}


class BridgeTests(unittest.TestCase):
    def test_reference_preserved(self):
        p=fixture(); original=copy.deepcopy(p); q=bridge(p,1,7,10)
        self.assertEqual(p,original)
        self.assertEqual(q['route']['altitudes'][3],103)
        self.assertEqual(q['route']['altitudes'][:2],p['route']['altitudes'][:2])
        self.assertEqual(q['route']['altitudes'][7:],p['route']['altitudes'][7:])
        self.assertEqual([x[:2] for x in q['route']['points']],[x[:2] for x in p['route']['points']])
        for xyz,z in zip(q['route']['points'],q['route']['altitudes']):
            self.assertAlmostEqual(xyz[2],z-100)
        self.assertAlmostEqual(q['profile_bridge']['grade_pct'],10)

    def test_transition_blend(self):
        p=fixture(); q=bridge(p,0,8,40)
        self.assertAlmostEqual(q['route']['altitudes'][3],108+(103-108)*(.75**2*(3-2*.75)))

    def test_invalid_span(self):
        with self.assertRaises(ValueError): bridge(fixture(),1,7,31)
        with self.assertRaises(ValueError): bridge(fixture(),7,1,10)

    def test_inconsistent_profile(self):
        p=fixture(); p['route']['points'][2][2]+=1
        with self.assertRaises(ValueError): bridge(p,1,7,10)

    def test_extra_smoothing_rejected(self):
        p=fixture(); p['settings']['smooth']=10
        with self.assertRaises(ValueError): bridge(p,1,7,10)

    def test_csv_bracket(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'compare.csv'
            p.write_text('station_m,bdtopo_axis_m,lidar_mnt_m,offset_xy_m\n0,100,100,0\n10,101,110,1\n20,102,,1\n30,103,103,0\n40,104,104,4\n')
            r=diagnose_csv(p)
            self.assertEqual(len(r['intervals']),2)
            self.assertEqual(r['intervals'][0]['sample_count'],2)
            self.assertEqual(r['intervals'][0]['estimate_grade_pct'],10)
            self.assertEqual(r['intervals'][1]['status'],'unbracketed')

if __name__=='__main__': unittest.main()
