import unittest,math,json,io,zipfile, tempfile, pathlib, threading, urllib.request
from unittest.mock import patch
import engine,inputs,app
D={'points':[[0,0,0],[10,0,1],[20,0,2],[30,0,3]],'altitudes':[100,101,102,103],'geo':[],'demo':True}
class EngineTests(unittest.TestCase):
 def test_winding(self):
  g=engine.geometry(D); self.assertEqual(len(g['meshes']),3)
  for m in g['meshes']:
   for f in m['faces']:
    a,b,c=[m['vertices'][i] for i in f]; self.assertGreater((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]),0)
 def test_crown(self):
  r=engine.geometry(D,{'width':6,'crown':2})['meshes'][1]['vertices'];self.assertAlmostEqual(r[1][2]-r[0][2],.06)
 def test_smoothing_endpoints(self):
  p=[[0,0,0],[10,0,20],[20,0,0]];r=engine.smoothed(p,engine.stations(p),20);self.assertEqual(r[0],p[0]);self.assertEqual(r[-1],p[-1]);self.assertLess(r[1][2],20)
 def test_stats(self):
  g=engine.geometry(D);self.assertAlmostEqual(g['stats']['length_m'],30);self.assertAlmostEqual(g['stats']['max_grade_pct'],10);self.assertEqual(g['stats']['triangles'],24)
 def test_terrain(self):
  g=engine.geometry(D,{},lambda x,y: .1*x+.01*y);self.assertEqual(len(g['meshes']),5);self.assertFalse(any('retournés' in w for w in g['warnings']))
 def test_bad_geometry(self):
  for opts in [{'width':0},{'bank':float('nan')},{'terrain_step':0}]:
   with self.assertRaises(ValueError):engine.geometry(D,opts)
  with self.assertRaises(ValueError):engine.geometry({**D,'points':[[0,0,0]]*4})
 def test_gpx(self):
  coords=inputs.parse('<gpx><trk><trkseg><trkpt lat="46" lon="6"><ele>800</ele></trkpt><trkpt lat="46.001" lon="6"><ele>810</ele></trkpt></trkseg></trk></gpx>','gpx');r=inputs.route_from_coords(coords);self.assertAlmostEqual(r['points'][-1][-1],10);self.assertAlmostEqual(r['altitudes'][0],800)
 def test_geojson(self):
  coords=inputs.parse('{"type":"LineString","coordinates":[[6,46],[6,46.001]]}','geojson')
  with patch.object(app,'elevations',side_effect=lambda x:[800]*len(x)):r=inputs.route_from_coords(coords)
  self.assertGreater(r['length'],110);self.assertIn('IGN',r['source'])
 def test_package(self):
  b=engine.package(D,{},'../ Test');z=zipfile.ZipFile(io.BytesIO(b));self.assertIsNone(z.testzip());self.assertTrue(all(x.startswith('test/') for x in z.namelist()));self.assertIn('test/ac_template/models.ini',z.namelist());self.assertTrue(z.read('test/texture/asphalt.png').startswith(b'\x89PNG'));self.assertEqual(len(json.loads(z.read('test/scene.json'))['markers']),7)
 def test_obj(self):
  g=engine.geometry(D);obj=engine.obj(g);self.assertEqual(sum(l.startswith('f ') for l in obj.splitlines()),g['stats']['triangles']);self.assertIn('mtllib track.mtl',obj)
 def test_http(self):
  s=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
  try:
   url='http://127.0.0.1:'+str(s.server_port); body=json.dumps({'route':D,'settings':{},'name':'test'}).encode()
   for ep in ('quality','preview','export'):
    req=urllib.request.Request(url+'/api/'+ep,data=body,headers={'Content-Type':'application/json'});r=urllib.request.urlopen(req,timeout=10);raw=r.read();self.assertEqual(r.status,200);self.assertTrue(raw.startswith(b'PK') if ep=='export' else 'stats' in json.loads(raw))
  finally:s.shutdown();s.server_close();t.join()
 def test_raster(self):
  try:import rasterio, numpy as np; from rasterio.transform import from_origin
  except ImportError:self.skipTest('dépendances facultatives non installées')
  with tempfile.TemporaryDirectory() as tmp:
   path=pathlib.Path(tmp)/'r.tif'
   with rasterio.open(path,'w',driver='GTiff',width=100,height=100,count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(5.995,46.005,.0001,.0001)) as f:f.write(np.full((100,100),900,dtype='float32'),1)
   d=inputs.route_from_coords([[6,46,800],[6,46.001,810]]);sampler=inputs.RasterSampler(path,d)
   try:self.assertEqual(sampler(0,0),100);g=engine.geometry(d,{},sampler);self.assertEqual(len(g['meshes']),5)
   finally:sampler.close()
if __name__=='__main__':unittest.main()
