import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from pyproj import CRS
from copc_roi import catalog_assets,check_source,check_crs,query


class CopcTests(unittest.TestCase):
    def test_catalog_uses_urls(self):
        u='https://data.geopf.fr/real.copc.laz'
        d={'features':[{'properties':{'url_npl':u,'capteur':'test'}},
                       {'properties':{'url_npl':u}}, {'properties':{'url_npl':'http://bad/a.copc.laz'}},
                       {'properties':{'url_npl':'https://bad/a.laz'}}, {'properties':{}}]}
        self.assertEqual(list(catalog_assets(d)),[u])

    def test_local_and_bad_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'tile.copc.laz';p.touch();self.assertEqual(check_source(str(p)),str(p))
        for u in ['http://example.test/a.copc.laz','https://user@example.test/a.copc.laz','https://example.test/a.laz']:
            with self.assertRaises(ValueError):check_source(u)

    def test_crs(self):
        header=lambda c:SimpleNamespace(parse_crs=lambda:CRS.from_user_input(c))
        self.assertTrue(check_crs(header(2154),True)['vertical_crs_assumed'])
        with self.assertRaises(ValueError):check_crs(header(2154),False)
        with self.assertRaises(ValueError):check_crs(header(4326),True)
        self.assertFalse(check_crs(header('EPSG:2154+5720'),False)['vertical_crs_assumed'])

    def test_bounded_query_filters_flags(self):
        class Points:
            x=np.array([1.,2.,3.,100.]);y=np.array([1.,2.,3.,100.]);z=np.array([680.,690.,700.,710.]);classification=np.array([2,64,2,2]);synthetic=np.array([0,1,0,0]);withheld=np.array([0,0,0,0])
            def __len__(self):return 4
        class Reader:
            header=SimpleNamespace(parse_crs=lambda:CRS.from_user_input('EPSG:2154+5720'))
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def query(self,**kwargs):
                b=kwargs['bounds'];np.testing.assert_equal(b.mins,[0,0]);np.testing.assert_equal(b.maxs,[10,10]);return Points()
        fake=SimpleNamespace(Bounds=SimpleNamespace,CopcReader=SimpleNamespace(open=lambda uri,http_num_threads:Reader()))
        with patch.dict(sys.modules,{'laspy':fake}),patch('copc_roi.check_source',return_value='local'):
            cloud,meta=query('local',(0,0,10,10))
            np.testing.assert_equal(cloud,[[1,1,680,2],[3,3,700,2]])
            self.assertEqual(meta['query_returns'],4)
            with self.assertRaises(ValueError):query('local',(0,0,10,10),max_points=3)
            with self.assertRaises(ValueError):query('local',(0,0,1000,10))

if __name__=='__main__':unittest.main()
