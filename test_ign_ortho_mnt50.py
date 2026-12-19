import io
from email.message import Message
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from PIL import Image
except ImportError:
    rasterio = None

import ign


@unittest.skipUnless(rasterio, 'Installer les dépendances terrain')
class OrthoMnt50Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raster=Path(tmp.name)/'crop.tif'

    def write(self, pixel=.5, source=True):
        with rasterio.open(self.raster,'w',driver='GTiff',width=4,height=2,count=1,
                           dtype='float32',crs=2154,
                           transform=from_origin(979400,6555700,pixel,pixel)) as ds:
            ds.write(np.full((2,4),680,dtype='float32'),1)
            ds.update_tags(layer='CRAIG_MNT_LIDAR_HD_50CM',
                           **({'source':'local-test-fixture'} if source else {}))

    def test_native_crop_ortho(self):
        self.write()
        def response(*args,**kwargs):
            stream=io.BytesIO()
            Image.new('RGB',(4,2)).save(stream,'PNG')
            stream.seek(0)
            stream.headers=Message()
            stream.headers['Content-Type']='image/png'
            return stream
        with patch.object(ign,'urlopen',side_effect=response) as get:
            result=ign.acquire_ortho(self.raster)
            self.assertTrue(result.is_file())
            self.assertEqual(ign.acquire_ortho(self.raster),result)
            get.assert_called_once()

    def test_wrong_resolution(self):
        self.write(1)
        with patch.object(ign,'urlopen') as get:
            with self.assertRaisesRegex(ValueError,'résolution'):
                ign.acquire_ortho(self.raster)
            get.assert_not_called()

    def test_no_provenance(self):
        self.write(source=False)
        with patch.object(ign,'urlopen') as get:
            with self.assertRaisesRegex(ValueError,'provenance'):
                ign.acquire_ortho(self.raster)
            get.assert_not_called()


if __name__=='__main__': unittest.main()
