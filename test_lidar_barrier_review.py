import unittest

import numpy as np
try:
    from dev.lidar_barrier_review import groups
except ImportError:
    groups=None


@unittest.skipUnless(groups,'Dépendances géospatiales et SciPy requises')
class ReviewTests(unittest.TestCase):
    def setUp(self):
        x,y=np.meshgrid(np.arange(-1,13,.25),np.arange(2,7,.25))
        self.ground=np.column_stack((x.ravel(),y.ravel(),np.zeros(x.size),np.full(x.size,2)))
        x=np.arange(.2,12,.5)
        self.hits=np.column_stack((x,np.full(len(x),4),np.full(len(x),.75),np.ones(len(x))))
        self.road=np.array([[0,0,0],[12,0,0]],float)

    def test_gap_and_vegetation_are_not_joined(self):
        self.hits[(self.hits[:,0]>5)&(self.hits[:,0]<7),3]=3
        runs,_=groups(np.vstack((self.ground,self.hits)),self.road)
        self.assertEqual(len(runs),2)
        for xyz,_ in runs:
            self.assertTrue(all(tuple(p) in set(map(tuple,self.hits[:,:3])) for p in xyz))

    def test_one_sided_ground_is_insufficient(self):
        runs,_=groups(np.vstack((self.ground[self.ground[:,1]>4],self.hits)),self.road)
        self.assertFalse(runs)

