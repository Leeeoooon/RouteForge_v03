import tempfile
import unittest
from pathlib import Path
import numpy as np
try:
    from dev.lidar_passes import Pass,estimate,write_pass
except ImportError:
    Pass=None


@unittest.skipUnless(Pass,'Dépendances ICP requises')
class PassTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(77)
        s=np.linspace(0,100,3000)
        self.a=np.column_stack([s,rng.uniform(-4,4,len(s)),rng.uniform(0,2,len(s)),s])
        self.b=self.a.copy()
        self.b[:,2]+=.04+.0009*s
        c=self.a[19::65].copy()
        c[:,1]+=10
        d=c.copy()
        d[:,2]+=.04+.0009*c[:,3]
        self.checks=dict(source=c,target=d)

    def estimate(self):
        return estimate(Pass(self.a),Pass(self.b[::-1]),self.checks,50,12,.05,.6,.035,.5)

    def test_reverse_drift_seams_and_original_order(self):
        report=self.estimate()
        self.assertEqual(len(report['tiles']),3)
        self.assertLess(report['holdout_max_m'],.035)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'aligned.npy'
            # Points outside overlap retain coordinates and station.
            source=Pass(np.vstack(([250,99,10,250],self.a[::-1])))
            write_pass(source,report,p)
            out=np.load(p)
            np.testing.assert_array_equal(out[:,3],source.data[:,3])
            np.testing.assert_array_equal(out[0],source.data[0])
            self.assertLess(np.linalg.norm(out[1:,:3]-self.b[::-1,:3],axis=1).max(),.035)
            with self.assertRaises(FileExistsError):
                write_pass(source,report,p)

    def test_bad_holdout_refuses_correction(self):
        self.checks['target'][5,2]+=1
        with self.assertRaisesRegex(ValueError,'rejetée'):
            self.estimate()

    def test_missing_local_controls(self):
        self.checks={k:v[:5] for k,v in self.checks.items()}
        with self.assertRaises(ValueError):
            self.estimate()

