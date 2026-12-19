import unittest
import numpy as np
from road_lidar_profile import estimate

ROAD=np.array([[0,0,680],[40,0,684]],float)


def returns(b,z=.2,cls=2,y=0):
    return [[b+x,y,680+(b+x)*.1+z,cls] for x in (.1,.9,1.8,2.7,3.8,4.7)]


class RoadLidarTests(unittest.TestCase):
    def test_bracketed_dropout(self):
        p=returns(0)+returns(5)+returns(20)+returns(25)
        r=estimate(p,ROAD,end_m=30)
        self.assertEqual(r['candidate_anchors'],4)
        self.assertEqual(r['gaps'][0]['status'],'interpolation_candidate')
        self.assertAlmostEqual(r['gaps'][0]['grade_pct'],10)
        self.assertAlmostEqual(r['rows'][2]['interpolated_z_m'],681.45)

    def test_upper_vegetation_and_offroad_rejected(self):
        p=returns(0,10)+returns(0,.2,5)+returns(0,.2,2,4)
        self.assertEqual(estimate(p,ROAD,end_m=5)['candidate_anchors'],0)

    def test_duplicates_insufficient(self):
        self.assertEqual(estimate([returns(0)[0]]*10,ROAD,end_m=5)['candidate_anchors'],0)

    def test_scattered_residual_rejected(self):
        p=returns(0,-1)+returns(0,1)
        self.assertEqual(estimate(p,ROAD,end_m=5)['candidate_anchors'],0)

    def test_unbracketed_not_filled(self):
        r=estimate(returns(5),ROAD,end_m=15)
        self.assertEqual([g['status'] for g in r['gaps']],['unbracketed','unbracketed'])
        self.assertNotIn('interpolated_z_m',r['rows'][0])

    def test_long_gap_not_filled(self):
        r=estimate(returns(0)+returns(20),ROAD,end_m=25,max_gap=10)
        self.assertEqual(r['gaps'][0]['status'],'gap_exceeds_limit')
        self.assertNotIn('interpolated_z_m',r['rows'][1])

    def test_empty_and_invalid(self):
        self.assertEqual(estimate(np.empty((0,4)),ROAD,end_m=5)['candidate_anchors'],0)
        with self.assertRaises(ValueError):estimate(returns(0),ROAD,end_m=50)


if __name__=='__main__':unittest.main()
