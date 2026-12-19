import tempfile
from pathlib import Path
import unittest
from raster_cache import valid_mnt, valid_ortho

try:
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from PIL import Image, PngImagePlugin
except ImportError:
    rasterio = None


@unittest.skipUnless(rasterio, 'Installer les dépendances terrain')
class RasterCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder/'terrain.tif'
        self.transform = from_origin(800000, 6500000, 5, 5)
        self.params = dict(key='abc', layer='mnt', width=4, height=3,
                           transform=self.transform)

    def write_mnt(self, *, values=None, transform=None, key='abc'):
        with rasterio.open(self.path,'w',driver='GTiff',width=4,height=3,count=1,
                           dtype='float32',crs=2154,nodata=-99999,
                           transform=transform or self.transform) as ds:
            ds.write(np.full((3,4),800,dtype='float32') if values is None else values,1)
            ds.update_tags(request_id=key,layer='mnt')

    def test_valid_raster(self):
        self.write_mnt()
        self.assertTrue(valid_mnt(self.path,**self.params))

    def test_wrong_origin_and_key(self):
        self.write_mnt(transform=from_origin(800005,6500000,5,5))
        self.assertFalse(valid_mnt(self.path,**self.params))
        self.write_mnt(key='other')
        self.assertFalse(valid_mnt(self.path,**self.params))

    def test_corrupt_file(self):
        self.path.write_bytes(b'broken')
        self.assertFalse(valid_mnt(self.path,**self.params))
        self.assertEqual(self.path.read_bytes(),b'broken')

    def test_nodata_and_nan(self):
        self.write_mnt(values=np.full((3,4),-99999,dtype='float32'))
        self.assertFalse(valid_mnt(self.path,**self.params))
        v=np.full((3,4),800,dtype='float32');v[0,0]=np.nan
        self.write_mnt(values=v)
        self.assertFalse(valid_mnt(self.path,**self.params))

    def test_partial_nodata_allowed(self):
        v=np.full((3,4),800,dtype='float32');v[0,0]=-99999
        self.write_mnt(values=v)
        self.assertTrue(valid_mnt(self.path,**self.params))

    def test_ortho_cache_requires_matching_service_and_extent(self):
        path=self.folder/'ortho.png'
        params=dict(width=20,height=10,service_url='https://example.test/?bbox=1,2,3,4',
                    layer='ortho',licence='open')
        meta=PngImagePlugin.PngInfo()
        for k,v in dict(provider='IGN',service=params['service_url'],layer='ortho',licence='open').items():
            meta.add_text(k,v)
        Image.new('RGB',(20,10)).save(path,pnginfo=meta)
        self.assertTrue(valid_ortho(path,**params))
        self.assertFalse(valid_ortho(path,**dict(params,service_url='other-bbox')))
        path.write_bytes(b'not png')
        self.assertFalse(valid_ortho(path,**params))


if __name__ == '__main__':
    unittest.main()
