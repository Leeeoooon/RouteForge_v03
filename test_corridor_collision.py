import unittest
try:
    import numpy as np
    from corridor_collision import intersects
except ImportError:
    intersects=None


@unittest.skipUnless(intersects,'NumPy facultatif')
class CollisionTests(unittest.TestCase):
    def test_vertical_wall_and_gap(self):
        tri=np.array([[0,-3,-3],[0,3,-3],[0,0,3]])
        self.assertTrue(intersects(tri,np.ones(3)))
        self.assertFalse(intersects(tri+[2,0,0],np.ones(3)))
        self.assertTrue(intersects(tri*.1,np.ones(3)))
