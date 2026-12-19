import tempfile
from pathlib import Path
import unittest
import numpy as np
import rasterio
from rasterio.transform import from_origin
from pyproj import Transformer
from mnt50_crop import crop, route_bounds, checked_source, LAYER


class CropTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name); self.src=self.folder/'mnt.tif'; self.out=self.folder/'clip.tif'
        self.xy=(979400,6555700)
        t=Transformer.from_crs(2154,4326,always_xy=True)
        self.project={'route':{'geo':[list(t.transform(*self.xy)),list(t.transform(979420,6555700))],
                               'altitudes':[680,683]},
                      'settings':{'terrain_width':10,'width':6,'shoulder':1}}

    def write(self, pixel=.5, nodata=False, crs=2154):
        data=np.arange(200*200,dtype='float32').reshape(200,200)/1000+650
        if nodata: data[90:110,90:110]=-99999
        with rasterio.open(self.src,'w',driver='GTiff',width=200,height=200,count=1,
                dtype='float32',crs=crs,nodata=-99999,
                transform=from_origin(979350,6555750,pixel,pixel)) as dst: dst.write(data,1)

    def test_native_crop(self):
        self.write(); crop(self.src,self.project,self.out)
        with rasterio.open(self.out) as d, rasterio.open(self.src) as s:
            self.assertEqual(d.res,(.5,.5)); self.assertEqual(d.tags()['layer'],LAYER)
            self.assertLess(d.width,200)
            x,y=d.xy(0,0)
            self.assertEqual(d.read(1)[0,0],next(s.sample([(x,y)]))[0])

    def test_no_upsampling(self):
        self.write(1)
        with self.assertRaisesRegex(ValueError,'50 cm'): crop(self.src,self.project,self.out)

    def test_nodata_rejected(self):
        self.write(nodata=True)
        with self.assertRaisesRegex(ValueError,'Nodata'): crop(self.src,self.project,self.out)
        self.assertFalse(self.out.exists())

    def test_no_overwrite(self):
        self.write(); self.out.write_bytes(b'old')
        with self.assertRaises(FileExistsError): crop(self.src,self.project,self.out)
        self.assertEqual(self.out.read_bytes(),b'old')

    def test_margin_and_http(self):
        with self.assertRaises(ValueError): route_bounds(self.project,1)
        with self.assertRaises(ValueError): checked_source('http://example.test/a.tif')


if __name__=='__main__': unittest.main()
