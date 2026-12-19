"""Crop a native 50 cm IGN/CRAIG terrain raster for a RouteForge project.
No reprojection, upsampling, interpolation or modification of the road profile.
"""
import argparse
import json
import math
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import numpy as np
import rasterio
from rasterio.windows import Window, from_bounds
from cliff_probe import axis

LAYER = 'CRAIG_MNT_LIDAR_HD_50CM'
DATASET = 'https://www.data.gouv.fr/datasets/mnt-lidar-hd-grille-au-pas-de-50-cm-auvergne-rhone-alpes-2025-2027'
MAX_PIXELS = 8_000_000


def route_bounds(project, margin=None):
    p = axis(project)
    opts = project.get('settings', {})
    terrain = float(opts.get('terrain_width', 50))
    half = float(opts.get('width', 6))/2
    shoulder = float(opts.get('shoulder', 8))
    if not (10 <= terrain <= 250 and 1.5 <= half <= 8 and 1 <= shoulder <= 30):
        raise ValueError('Invalid route settings')
    required = 1.03*(terrain+half+shoulder)+2
    margin = required if margin is None else float(margin)
    if not math.isfinite(margin) or not required <= margin <= 350:
        raise ValueError('Margin must cover terrain and shoulders (up to 350 m)')
    lo, hi = p[:,:2].min(axis=0)-margin, p[:,:2].max(axis=0)+margin
    return (*lo,*hi)


def checked_source(source):
    """Avoid an accidental full department download if HTTP Range is unsupported."""
    if not source.startswith(('http://','https://')):
        return source
    if urlsplit(source).scheme != 'https':
        raise ValueError('HTTPS required for a remote COG')
    req = Request(source,headers={'Range':'bytes=0-63','Accept-Encoding':'identity',
                                  'User-Agent':'RouteForge/50cm-crop'})
    with urlopen(req,timeout=20) as res:
        if res.status != 206 or not res.headers.get('Content-Range','').startswith('bytes 0-63/'):
            raise ValueError('Server did not confirm a 64-byte range; use a local GeoTIFF tile')
        if urlsplit(res.geturl()).scheme != 'https':
            raise ValueError('Non-HTTPS redirect rejected')
        return '/vsicurl/'+res.geturl()


def crop(source, project, output, margin=None):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a new GeoTIFF path')
    if output.suffix.lower() not in ('.tif','.tiff'):
        raise ValueError('GeoTIFF output required')
    output.parent.mkdir(parents=True,exist_ok=True)
    target_bounds = route_bounds(project, margin)
    temp = None
    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',
                          GDAL_HTTP_TIMEOUT='30', GDAL_HTTP_MAX_RETRY='1'):
            with rasterio.open(checked_source(str(source))) as src:
                if (src.crs is None or src.crs.to_epsg() not in (2154,5698) or src.count!=1 or
                        abs(src.transform.a-.5)>1e-8 or abs(src.transform.e+.5)>1e-8 or
                        abs(src.transform.b)>1e-8 or abs(src.transform.d)>1e-8):
                    raise ValueError('Native north-up 50 cm Lambert-93 MNT required')
                w=from_bounds(*target_bounds, transform=src.transform)
                x0,y0=math.floor(w.col_off),math.floor(w.row_off)
                x1,y1=math.ceil(w.col_off+w.width),math.ceil(w.row_off+w.height)
                if x0<0 or y0<0 or x1>src.width or y1>src.height:
                    raise ValueError('Raster does not cover the whole requested route rectangle')
                window=Window(x0,y0,x1-x0,y1-y0)
                if window.width*window.height>MAX_PIXELS:
                    raise ValueError('Crop exceeds 8 million pixels; split route into sections')
                data=src.read(1,window=window,masked=True).astype('float32')
                if not np.isfinite(data.compressed()).all() or not data.count():
                    raise ValueError('Invalid or empty terrain crop')
                # Reject gaps rather than interpolate or hide incomplete coverage.
                if np.ma.getmaskarray(data).any():
                    raise ValueError('Nodata inside crop; select complete coverage')
                if data.min() < -500 or data.max()>5000:
                    raise ValueError('Unexpected elevation range; verify source and units')
                with tempfile.NamedTemporaryFile(dir=output.parent,suffix='.tif',delete=False) as f:
                    temp=Path(f.name)
                with rasterio.open(temp,'w',driver='GTiff',width=int(window.width),
                        height=int(window.height),count=1,dtype='float32',crs='EPSG:2154',
                        transform=src.window_transform(window),nodata=-99999,
                        tiled=True,compress='deflate') as dst:
                    dst.write(data.filled(-99999),1)
                    dst.update_tags(provider='IGN / CRAIG (source declared by operator)',
                        layer=LAYER,source=str(source),dataset=DATASET,
                        licence='https://www.etalab.gouv.fr/licence-ouverte-open-licence/',
                        vertical_crs='NGF-IGN69 (operator must verify dataset)',
                        native_pixel_m='0.5',processing='pixel-aligned crop, no resampling')
        # Publish complete file without clobbering a concurrently created output.
        os.link(temp,output)
    finally:
        if temp is not None: temp.unlink(missing_ok=True)
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path,required=True)
    p.add_argument('--source',required=True,help='Local GeoTIFF or explicit HTTPS COG URL from official catalog')
    p.add_argument('-o','--output',type=Path,required=True)
    p.add_argument('--margin',type=float)
    args=p.parse_args()
    project=json.loads(args.project.read_text(encoding='utf-8-sig'))
    print(crop(args.source,project,args.output,args.margin))


if __name__=='__main__': main()
