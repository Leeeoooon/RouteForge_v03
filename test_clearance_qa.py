import unittest
from clearance_qa import audit


def surface(name,z):
    return dict(name=name,vertices=[[0,0,z],[4,0,z+.4],[0,4,z]],faces=[[0,1,2]])


class ClearanceTests(unittest.TestCase):
    def test_sloped_roof(self):
        r=audit({'meshes':[surface('1ROAD',0),surface('ROCK',10)]},['ROCK'])
        self.assertAlmostEqual(r['min_sampled_gap_m'],10)
        self.assertEqual(r['hit_samples'],r['sample_evaluations'])
        self.assertEqual(r['low_gap_samples'],0)

    def test_closest_obstacle(self):
        r=audit({'meshes':[surface('1ROAD',0),surface('ROCK',10),surface('BRIDGE',2)]},['ROCK','BRIDGE'])
        self.assertAlmostEqual(r['min_sampled_gap_m'],2)
        self.assertEqual(r['low_gap_samples'],r['hit_samples'])

    def test_contact(self):
        r=audit({'meshes':[surface('1ROAD',0),surface('ROCK',0)]},['ROCK'])
        self.assertEqual(r['contact_samples'],r['sample_evaluations'])

    def test_below_and_out_of_range_unknown(self):
        r=audit({'meshes':[surface('1ROAD',0),surface('ROCK',-5),surface('HIGH',40)]},['ROCK','HIGH'])
        self.assertIsNone(r['min_sampled_gap_m'])
        self.assertEqual(r['unknown_samples'],r['sample_evaluations'])

    def test_vertical_wall_is_not_validated(self):
        m=dict(name='ROCK',vertices=[[0,0,0],[0,4,0],[0,4,10]],faces=[[0,1,2]])
        r=audit({'meshes':[surface('1ROAD',0),m]},['ROCK'])
        self.assertEqual(r['skipped_vertical_or_xy_degenerate_faces'],1)
        self.assertEqual(r['hit_samples'],0)

    def test_missing_and_invalid(self):
        with self.assertRaises(ValueError):audit({'meshes':[surface('1ROAD',0)]},['ROCK'])
        with self.assertRaises(ValueError):audit({'meshes':[surface('1ROAD',0)]},['1ROAD'])

    def test_budget(self):
        m=surface('1ROAD',0);m['vertices'][1][0]=2000
        r=audit({'meshes':[m,surface('ROCK',10)]},['ROCK'],step=.25)
        self.assertFalse(r['complete'])
        self.assertEqual(r['sample_evaluations'],0)


if __name__=='__main__': unittest.main()
