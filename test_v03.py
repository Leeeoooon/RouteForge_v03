"""Regression and integration checks for RouteForge 0.3."""
import io,json,math,threading,unittest,urllib.request,urllib.error,zipfile
from pathlib import Path
from unittest.mock import patch
import app,engine,inputs
ROOT=Path(__file__).resolve().parent

class ResamplingTests(unittest.TestCase):
    def test_corner_and_elevation_preserved(self):
        coords=[[6,46,800],[6.00015,46,820],[6.00015,46.00017,801]]
        samples,total=app.resample_route(coords,10,with_z=True)
        self.assertIn(coords[1],samples)
        self.assertEqual(samples[0],coords[0]);self.assertEqual(samples[-1],coords[-1])
        self.assertTrue(all(app.distance(a,b)<=10.001 for a,b in zip(samples,samples[1:])))
        self.assertAlmostEqual(total,sum(app.distance(a,b) for a,b in zip(samples,samples[1:])),places=5)
        r=inputs.route_from_coords(coords,10)
        i=r['geo'].index(coords[1][:2]);self.assertEqual(r['altitudes'][i],820);self.assertEqual(r['points'][i][2],20)
    def test_hairpin_markers(self):
        route={'points':[[0,0,0],[10,0,1],[0,0,2],[0,10,3]],'altitudes':[800,801,802,803]}
        g=engine.geometry(route)
        self.assertEqual(len(g['markers']),7);self.assertTrue(any('demi-tours' in w for w in g['warnings']))
    def test_ign_request_cap(self):
        with patch.object(app,'fetch') as f:
            with self.assertRaises(ValueError):app.elevations([[6,46]]*5001)
            f.assert_not_called()
    def test_antimeridian(self):
        with self.assertRaisesRegex(ValueError,'antiméridien'):app.resample([[179.9999,0],[-179.9999,0]],10)
    def test_limit_dense(self):
        with self.assertRaisesRegex(ValueError,'20 000'):app.resample([[6+i*.000001,46] for i in range(20001)],10)

class RasterHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:import rasterio,pyproj
        except ImportError:raise unittest.SkipTest('rasterio et pyproj facultatifs')
        cls.project=json.loads((ROOT/'examples/demo_terrain.json').read_text(encoding='utf-8'))
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def post(self,ep,p):
        r=urllib.request.Request(self.url+'/api/'+ep,data=json.dumps(p).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(r,timeout=20) as res:return res.read()
    def test_preview_quality_and_zip_identical(self):
        preview=json.loads(self.post('preview',self.project));quality=json.loads(self.post('quality',self.project))
        self.assertEqual(len(preview['meshes']),5);self.assertEqual(preview['stats'],quality['stats']);self.assertEqual(preview['warnings'],quality['warnings'])
        with zipfile.ZipFile(io.BytesIO(self.post('export',self.project))) as z:
            self.assertIsNone(z.testzip());self.assertEqual(json.loads(z.read('demo_terrain/scene.json')),preview)
            self.assertEqual(json.loads(z.read('demo_terrain/project.json'))['raster'],'demo_terrain.tif')
        self.assertFalse(any('retournés' in w for w in preview['warnings']))
    def test_missing_raster_is_explicit(self):
        for ep in ('preview','quality','export'):
            with self.assertRaises(urllib.error.HTTPError) as err:self.post(ep,{**self.project,'raster':'absent.tif'})
            self.assertEqual(err.exception.code,400);self.assertIn('introuvable',json.loads(err.exception.read())['error'])
    def test_traversal_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as err:self.post('preview',{**self.project,'raster':'../demo_terrain.tif'})
        self.assertEqual(err.exception.code,400)
    def test_reverse_reference(self):
        route=self.project['route'];a=route['points'][-1]
        reverse={**route,'points':[[x-y for x,y in zip(p,a)] for p in route['points'][::-1]],'geo':route['geo'][::-1],'altitudes':route['altitudes'][::-1]}
        orig=inputs.RasterSampler(ROOT/'rasters/demo_terrain.tif',route);rev=inputs.RasterSampler(ROOT/'rasters/demo_terrain.tif',reverse)
        try:
            x,y=route['points'][60][:2]
            self.assertAlmostEqual(orig(x,y)+orig.base,rev(x-a[0],y-a[1])+rev.base,places=4)
        finally:orig.close();rev.close()
    def test_static_only_allowlist(self):
        with urllib.request.urlopen(self.url+'/viewer.js') as r:self.assertIn(b'RouteViewer',r.read())
        with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(self.url+'/app.py')

if __name__=='__main__':unittest.main()
