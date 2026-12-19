import unittest
import numpy as np
from dev.barrier_mesh import ribbon,build
from dev.lidar_registration import fit

class BarrierRegistrationTests(unittest.TestCase):
    def test_ribbon(self):
        m=ribbon([[0,0,0],[3,0,1]],'guardrail')
        self.assertEqual(len(m['vertices']),4)
        self.assertEqual(len(m['faces']),2)
        self.assertAlmostEqual(m['vertices'][3][2],1.75)
    def test_gaps(self):
        self.assertEqual(len(build([dict(points=[[0,0,0],[1,0,0]]),dict(points=[[10,0,0],[11,0,0]])])),2)
    def test_registration(self):
        a=np.array([[0,0,0],[1,0,0],[0,1,0],[0,0,1]])
        r=np.array([[0,1,0],[-1,0,0],[0,0,1]])
        t=np.array([2,3,4]);c=np.array([[2,2,2]])
        result=fit(a,a@r+t,c,c@r+t)
        self.assertLess(result['holdout']['rmse_m'],1e-10)
    def test_collinear(self):
        with self.assertRaises(ValueError):
            fit([[0,0,0],[1,0,0],[2,0,0]],[[0,0,0],[1,0,0],[2,0,0]],[[0,1,0]],[[0,1,0]])
