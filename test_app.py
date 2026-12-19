import unittest
from unittest.mock import patch
import app
class TestRoute(unittest.TestCase):
    def test_distance(self): self.assertAlmostEqual(app.distance([0,0],[0,.001]),111.195,places=2)
    def test_resample(self):
        c,l=app.resample([[6,46],[6,46],[6,46.001]],10)
        self.assertEqual(c[0],[6,46]); self.assertAlmostEqual(c[-1][1],46.001); self.assertGreater(len(c),10)
        self.assertTrue(all(app.distance(a,b)<=10.01 for a,b in zip(c,c[1:])))
    def test_limit(self):
        with self.assertRaises(ValueError): app.resample([[0,0],[0,1]],5)
    def test_build(self):
        route={'code':'Ok','routes':[{'geometry':{'coordinates':[[6,46],[6,46.001]]}}]}
        with patch.object(app,'fetch',return_value=route),patch.object(app,'elevations',side_effect=lambda c:[800+i for i in range(len(c))]):
            d=app.build([[6,46],[6,46.001]],10)
        self.assertEqual(d['points'][0],[0,0,0]); self.assertFalse(d['demo']); self.assertGreater(d['points'][-1][1],100)
    def test_invalid(self):
        with self.assertRaises(ValueError): app.build([[0,0]],10)
    def test_elevation(self):
        with patch.object(app,'fetch',return_value={'elevations':[{'lon':6,'lat':46,'z':800},{'lon':6,'lat':46.001,'z':801}]}): self.assertEqual(app.elevations([[6,46],[6,46.001]]),[800,801])
        with patch.object(app,'fetch',return_value={'elevations':[{'lon':6,'lat':46,'z':-99999}]}):
            with self.assertRaises(ValueError): app.elevations([[6,46]])
if __name__=='__main__': unittest.main()
