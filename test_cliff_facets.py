import unittest
try:
    import numpy as np
    from cliff_facets import patches
except ImportError:
    patches=None


@unittest.skipUnless(patches,'Dépendances LiDAR facultatives')
class FacetTests(unittest.TestCase):
    def test_vertical_wall_in_two_layers_keeps_gap(self):
        points=[[.5,y,z+h,2] for y in (.1,.5,1.3,1.8) for z in (.1,.8,1.8) for h in (0,10)]
        vertices,faces=patches(np.array(points))
        self.assertTrue(faces)
        for f in faces:
            zs=[vertices[i][2] for i in f]
            self.assertLess(max(zs)-min(zs),2)

    def test_flat_or_unclassified_returns_not_cliff(self):
        pts=np.array([[x,y,1,2] for x in (.1,.5,1.5) for y in (.2,.5,1.8)])
        self.assertEqual(patches(pts),([],[]))
        pts[:,3]=1
        self.assertEqual(patches(pts),([],[]))
