import unittest
import numpy as np
from guardrails import surveyed_meshes
try:
    from dev.lidar_icp import register
except ImportError:
    register=None


class SurveyTests(unittest.TestCase):
    def test_separate_reviewed_solids(self):
        run=dict(points=[[0,4,0],[4,4,1]],source_id='test-only',licence='synthetic',reviewed=True)
        route=dict(geo=[[6,46]],altitudes=[500],guardrail_survey=dict(reference=[6,46,500,46],
                   units='m',runs=[run,dict(run,points=[[10,4,1],[14,4,2]])]))
        meshes=surveyed_meshes(route)
        self.assertEqual(len(meshes),2)
        for mesh in meshes:
            faces=np.asarray(mesh['faces'])
            edges=np.sort(np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]),axis=1)
            self.assertTrue(np.all(np.unique(edges,axis=0,return_counts=True)[1]==2))
            self.assertTrue(mesh['name'].startswith('1WALL'))
        run['reviewed']=False
        with self.assertRaises(ValueError):surveyed_meshes(route)

    @unittest.skipUnless(register,'Installer requirements-icp.txt')
    def test_icp_with_independent_checks(self):
        rng=np.random.default_rng(42)
        a=rng.uniform(-6,6,(800,3));checks=rng.uniform(8,12,(6,3))
        theta=.018
        r=np.array([[np.cos(theta),np.sin(theta),0],[-np.sin(theta),np.cos(theta),0],[0,0,1]])
        t=np.array([.15,-.1,.07])
        aligned=register(a,a@r+t,checks,checks@r+t,.02,.8)
        self.assertTrue(aligned['converged'])
        self.assertLess(aligned['holdout']['max_m'],1e-6)
        with self.assertRaises(ValueError):register(a,a+100,checks,checks+100,.02,.8)
