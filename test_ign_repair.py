import io
import json
from email.message import Message
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import ign

try:
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from PIL import Image
except ImportError:
    rasterio = None


@unittest.skipUnless(rasterio, 'Installer les dépendances terrain')
class CacheRepairTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.route = json.loads((Path(__file__).parent/'examples/carroz_balme.json').read_text(encoding='utf-8'))['route']

    def test_corrupt_mnt_rebuilt(self):
        def fake(x,y,w,h):
            return np.full((h,w),800,dtype='float32')
        with patch.object(ign,'tile',side_effect=fake) as tile:
            path=ign.acquire(self.route,{},self.folder)
            calls=tile.call_count
            path.write_bytes(b'broken')
            self.assertEqual(ign.acquire(self.route,{},self.folder),path)
            self.assertGreater(tile.call_count,calls)
        with rasterio.open(path) as src:
            self.assertEqual(src.read(1)[0,0],800)

    def test_failed_repair_keeps_original(self):
        with patch.object(ign,'tile',side_effect=lambda x,y,w,h: np.full((h,w),800,dtype='float32')):
            path=ign.acquire(self.route,{},self.folder)
        path.write_bytes(b'broken')
        with patch.object(ign,'tile',side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                ign.acquire(self.route,{},self.folder)
        self.assertEqual(path.read_bytes(),b'broken')
        self.assertEqual(list(self.folder.iterdir()),[path])

    def test_corrupt_ortho_rebuilt(self):
        raster=self.folder/'mnt.tif'
        with rasterio.open(raster,'w',driver='GTiff',width=2,height=1,count=1,
                           dtype='float32',crs=2154,transform=from_origin(1,20,5,5)) as ds:
            ds.update_tags(layer=ign.LAYER)
        def response(*args,**kwargs):
            stream=io.BytesIO()
            Image.new('RGB',(20,10)).save(stream,'PNG')
            stream.seek(0)
            stream.headers=Message()
            stream.headers['Content-Type']='image/png'
            return stream
        with patch.object(ign,'urlopen',side_effect=response) as get:
            path=ign.acquire_ortho(raster)
            path.write_bytes(b'broken')
            self.assertEqual(ign.acquire_ortho(raster),path)
            self.assertEqual(get.call_count,2)
        with Image.open(path) as img:
            img.verify()


if __name__ == '__main__':
    unittest.main()
