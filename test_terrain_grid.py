import io
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import zipfile
import json

import engine
import ign

try:
    import rasterio
    import shapely
    from PIL import Image
except ImportError:
    shapely = None


@unittest.skipUnless(shapely, 'Installer les dépendances terrain')
class GridTests(unittest.TestCase):
    def test_strip_clipped_and_seam_interpolated(self):
        route = {'points':[[0,0,0],[17,0,3],[30,0,4]],'altitudes':[100,103,104]}
        g = engine.geometry(route, {'terrain_grid':True,'terrain_width':20,'terrain_step':5},
                            lambda x,y: 10)
        self.assertAlmostEqual(g['stats']['road_minus_mnt_max_abs_m'],10)
        m = g['meshes'][-1]
        triangles = [shapely.Polygon([m['vertices'][i][:2] for i in f]) for f in m['faces']]
        self.assertTrue(all(t.exterior.is_ccw for t in triangles))
        self.assertAlmostEqual(sum(t.area for t in triangles), 2*30*9)
        self.assertAlmostEqual(shapely.union_all(triangles).area, 2*30*9)
        seam = [p for p in m['vertices'] if p[:2]==[5,11]]
        self.assertAlmostEqual(seam[0][2], 3*5/17-.06-.64)

    def test_ortho_missing_is_explicit(self):
        with self.assertRaisesRegex(ValueError,'orthophoto'):
            engine.geometry({'points':[[0,0,0],[10,0,0]],'altitudes':[0,0]}, {'ortho':True})

    def test_texture_cache_and_attribution(self):
        with tempfile.TemporaryDirectory() as d:
            raster = Path(d)/'elev.tif'
            from rasterio.transform import from_origin
            with rasterio.open(raster,'w',driver='GTiff',width=2,height=1,count=1,
                               dtype='float32',crs=2154,transform=from_origin(1,20,5,5)) as ds:
                ds.update_tags(layer=ign.LAYER)
            stream = io.BytesIO()
            Image.new('RGB',(20,10)).save(stream,'PNG')
            stream.seek(0)
            from email.message import Message
            stream.headers = Message()
            stream.headers['Content-Type']='image/png'
            with patch.object(ign,'urlopen',return_value=stream) as get:
                path = ign.acquire_ortho(raster)
                self.assertEqual(ign.acquire_ortho(raster),path)
                get.assert_called_once()
            with Image.open(path) as img:
                self.assertEqual(img.info['licence'],ign.LICENCE)
