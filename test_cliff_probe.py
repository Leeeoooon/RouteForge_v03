import unittest
import numpy as np
from cliff_probe import audit, project, bounds, catalog_url, axis

ROAD=np.array([[0,0,680],[20,0,682]],dtype=float)
CASE={'diagnostic_point_lonlat':[6.6147265,46.0440265],'radius_m':100}


def layer(z, cls=2, y=.1):
    return [[5.1+i*.1,y,680+(5.1+i*.1)*.1+z,cls] for i in range(4)]


class CliffTests(unittest.TestCase):
    def test_ten_metre_candidate(self):
        r=audit(layer(0)+layer(10,64),ROAD)
        self.assertEqual(r['candidate_cells'],1)
        self.assertAlmostEqual(r['cells'][0]['separation_p10_m'],10)
        self.assertEqual(r['status'],'candidate_layers_only')

    def test_large_difference_not_clamped(self):
        r=audit(layer(0)+layer(64),ROAD)
        self.assertAlmostEqual(r['cells'][0]['separation_median_m'],64)

    def test_vegetation_and_virtual_not_rock(self):
        r=audit(layer(0)+layer(10,5)+layer(10,66),ROAD)
        self.assertEqual(r['candidate_cells'],0)

    def test_no_lower_no_clearance(self):
        self.assertEqual(audit(layer(10,64),ROAD)['road_supported_cells'],0)

    def test_continuous_cliff_is_not_two_layers(self):
        r=audit(sum((layer(i,2) for i in range(11)),[]),ROAD)
        self.assertEqual(r['candidate_cells'],0)

    def test_lateral_exclusion(self):
        self.assertEqual(audit(layer(0)+layer(10,y=3),ROAD)['candidate_cells'],0)

    def test_duplicate_returns_not_support(self):
        self.assertEqual(audit(layer(0)+[layer(10)[0]]*5,ROAD)['candidate_cells'],0)

    def test_empty_cloud(self):
        self.assertEqual(audit(np.empty((0,4)),ROAD)['status'],'insufficient_evidence')

    def test_projection(self):
        r=project(np.array([[10,1,700],[25,0,700]]),ROAD)
        np.testing.assert_allclose(r,[[10,1,681,1],[20,0,682,5]])

    def test_roi_and_catalog(self):
        b=bounds(CASE)
        self.assertAlmostEqual((b[0]+b[2])/2,979432.907,places=2)
        self.assertAlmostEqual((b[1]+b[3])/2,6555760.044,places=2)
        self.assertIn('IGNF_LIDAR-HD_METADONNEE',catalog_url(CASE,'lidar'))
        self.assertIn('source_fra',catalog_url(CASE,'rge'))

    def test_axis(self):
        r=axis({'geo':[[6.61,46.04],[6.62,46.04]],'altitudes':[680,700]})
        np.testing.assert_array_equal(r[:,2],[680,700])
        self.assertGreater(r[1,0]-r[0,0],700)

    def test_invalid_axis(self):
        with self.assertRaises(ValueError):
            audit(layer(0),np.array([[0,0,680],[0,0,681]]))


if __name__=='__main__': unittest.main()
