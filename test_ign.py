import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ign

try:
    import numpy as np
    import pyproj
    import rasterio
except ImportError:
    rasterio = None


@unittest.skipUnless(rasterio, 'Installer les dépendances terrain')
class TerrainTests(unittest.TestCase):
    def setUp(self):
        self.route = json.loads((Path(__file__).parent/'examples/carroz_balme.json').read_text(encoding='utf-8'))['route']
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_grid_cache_and_metadata(self):
        def fake(x, y, w, h):
            return np.full((h, w), x+y, dtype='float32')
        with patch.object(ign, 'BLOCK', 64), patch.object(ign, 'tile', side_effect=fake) as tile:
            path = ign.acquire(self.route, {}, self.folder)
            calls = tile.call_count
            self.assertGreater(calls, 1)
            self.assertEqual(ign.acquire(self.route, {}, self.folder), path)
            self.assertEqual(tile.call_count, calls)
        with rasterio.open(path) as src:
            self.assertEqual(src.crs.to_epsg(), 2154)
            self.assertEqual(src.tags()['layer'], ign.LAYER)
            left, top, w, h = ign.footprint(self.route, {})
            self.assertEqual(src.shape, (h, w))
            self.assertEqual(src.read(1)[64,64], left+top)

    def test_lidar_layer_resolution_and_cache_identity(self):
        def fake(x,y,w,h,**kwargs):
            return np.full((h,w),650,dtype='float32')
        with patch.object(ign,'tile',side_effect=fake) as tile:
            alti = ign.acquire(self.route,{},self.folder)
            lidar = ign.acquire(self.route,{'lidar_mnt':True},self.folder)
            self.assertNotEqual(alti,lidar)
            self.assertEqual(tile.call_args.kwargs,dict(layer=ign.LIDAR_LAYER,pixel=1))
        with rasterio.open(lidar) as ds:
            self.assertEqual(ds.res,(1,1))
            self.assertEqual(ds.tags()['layer'],ign.LIDAR_LAYER)

    def test_partial_download_cleanup(self):
        with patch.object(ign, 'tile', side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                ign.acquire(self.route, {}, self.folder)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_missing_data(self):
        with patch.object(ign, 'tile', side_effect=lambda x,y,w,h: np.full((h,w),-99999)):
            with self.assertRaisesRegex(ValueError,'couvre'):
                ign.acquire(self.route, {}, self.folder)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_demo_rejected(self):
        with self.assertRaisesRegex(ValueError,'réel'):
            ign.footprint(dict(self.route, demo=True), {})
