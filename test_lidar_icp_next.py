import unittest
import numpy as np
from dev.lidar_icp import align

class ICPTests(unittest.TestCase):
    def test_translation(self):
        a=np.random.default_rng(42).uniform(-10,10,(200,3))
        c=np.array([[20,0,0],[0,20,0],[0,0,20]])
        t=np.array([.03,-.02,.04])
        result=align(a,a+t,c,c+t,trim=1)
        self.assertTrue(result['converged'])
        self.assertLess(result['holdout_rmse_m'],1e-8)
    def test_no_overlap(self):
        a=np.eye(3)
        with self.assertRaises(ValueError):align(a,a+100,a,a+100)
    def test_holdout_error(self):
        a=np.random.default_rng(1).uniform(-10,10,(100,3))
        c=np.eye(3)
        result=align(a,a,c,c+1)
        self.assertGreater(result['holdout_rmse_m'],1)
