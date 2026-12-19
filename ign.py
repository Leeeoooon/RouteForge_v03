"""Extraits WMS métriques IGN, France métropolitaine (Lambert-93)."""
from datetime import datetime, timezone
import hashlib
import math
import os
from pathlib import Path
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import engine
from raster_cache import valid_mnt, valid_ortho

SERVICE = 'https://data.geopf.fr/wms-r/wms'
LAYER = 'ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES'
LICENCE = 'https://www.etalab.gouv.fr/licence-ouverte-open-licence/'
LIDAR_LAYER = 'IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93'
PIXEL = 5
BLOCK = 512


def footprint(route, settings, pixel=PIXEL):
    from pyproj import Transformer
    points = engine.validate(route)
    geo = route.get('geo', [])
    if route.get('demo') or len(geo) != len(points):
        raise ValueError('Un tracé réel géoréférencé est nécessaire.')
    if not all(-6 <= lon <= 10 and 41 <= lat <= 52 for lon, lat in geo):
        raise ValueError('Extraction limitée à la France métropolitaine.')
    transform = Transformer.from_crs(4326, 2154, always_xy=True)
    x, y = transform.transform(*zip(*geo))
    opts = engine.settings(settings)
    # Inclut la surlargeur des joints en onglet du moteur et la distorsion locale.
    margin = 1.03 * (opts['terrain_width'] + opts['width'] / 2 + opts['shoulder']) + 2 * pixel
    left, top = math.floor((min(x)-margin)/pixel)*pixel, math.ceil((max(y)+margin)/pixel)*pixel
    width = math.ceil((max(x)+margin-left)/pixel)
    height = math.ceil((top-min(y)+margin)/pixel)
    if width*height > 8_000_000:
        raise ValueError('Emprise trop grande. Choisir un tronçon plus court.')
    return left, top, width, height


def tile(left, top, width, height, layer=LAYER, pixel=PIXEL):
    import numpy as np
    params = dict(SERVICE='WMS', VERSION='1.3.0', REQUEST='GetMap', LAYERS=layer,
                  CRS='EPSG:2154', STYLES='', FORMAT='image/x-bil;bits=32',
                  WIDTH=width, HEIGHT=height,
                  BBOX=f'{left},{top-height*pixel},{left+width*pixel},{top}')
    req = Request(SERVICE+'?'+urlencode(params), headers={'User-Agent':'RouteForge/0.4'})
    size = width*height*4
    with urlopen(req, timeout=40) as response:
        if response.headers.get_content_type() != 'image/x-bil':
            raise ValueError('Le service IGN ne fournit pas de grille altimétrique.')
        raw = response.read(size+1)
    if len(raw) != size:
        raise ValueError('Réponse IGN incomplète.')
    values = np.frombuffer(raw, dtype='<f4').copy().reshape(height, width)
    values[~np.isfinite(values) | (values < -500) | (values > 5000)] = -99999
    return values


def acquire(route, settings, folder):
    try:
        import rasterio
        from rasterio.windows import Window
        from rasterio.transform import from_origin
    except ImportError as exc:
        raise ValueError('Exécuter Installer_Terrain.bat pour utiliser le MNT IGN.') from exc
    from functools import partial
    lidar = settings.get('lidar_mnt') is True
    layer, pixel = (LIDAR_LAYER, 1) if lidar else (LAYER, PIXEL)
    read_tile = partial(tile, layer=layer, pixel=pixel) if lidar else tile
    left, top, width, height = footprint(route, settings, pixel)
    signature = repr((SERVICE, layer, pixel, left, top, width, height, 1))
    key = hashlib.sha256(signature.encode()).hexdigest()[:24]
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    target = folder/f'ign_{key}.tif'
    if target.exists() and valid_mnt(target, key=key, layer=layer, width=width,
                                     height=height, transform=from_origin(left, top, pixel, pixel)):
        return target
    with tempfile.NamedTemporaryFile(dir=folder, suffix='.tif', delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with rasterio.open(temp, 'w', driver='GTiff', width=width, height=height,
                           count=1, dtype='float32', crs='EPSG:2154', nodata=-99999,
                           transform=from_origin(left, top, pixel, pixel),
                           tiled=True, compress='deflate') as ds:
            valid = False
            for row in range(0, height, BLOCK):
                for col in range(0, width, BLOCK):
                    w, h = min(BLOCK, width-col), min(BLOCK, height-row)
                    values = read_tile(left+col*pixel, top-row*pixel, w, h)
                    valid |= bool((values != ds.nodata).any())
                    ds.write(values, 1, window=Window(col, row, w, h))
            if not valid:
                raise ValueError('IGN ne couvre pas cette zone.')
            ds.update_tags(request_id=key, provider='IGN', layer=layer, service=SERVICE,
                           licence=LICENCE, acquired=datetime.now(timezone.utc).isoformat(),
                           description=f'{layer}, terrain nu rééchantillonné à {pixel} m')
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return target

ORTHO_LAYER = 'ORTHOIMAGERY.ORTHOPHOTOS'


def acquire_ortho(path):
    import io
    import rasterio
    from PIL import Image, PngImagePlugin
    path = Path(path)
    target = path.with_suffix('.ortho.png')
    with rasterio.open(path) as src:
        layer = src.tags().get('layer')
        if layer not in (LAYER,LIDAR_LAYER,'CRAIG_MNT_LIDAR_HD_50CM') or src.crs is None or src.crs.to_epsg() != 2154:
            raise ValueError('Acquérir le MNT IGN ou préparer le MNT CRAIG 50 cm avant l’orthophoto.')
        if layer == 'CRAIG_MNT_LIDAR_HD_50CM' and (src.res != (.5,.5) or not src.tags().get('source')):
            raise ValueError('MNT CRAIG 50 cm : résolution ou provenance manquante.')
        left,bottom,right,top = src.bounds
        pixel = max(.5, (right-left)/2048, (top-bottom)/2048)
        width,height = math.ceil((right-left)/pixel), math.ceil((top-bottom)/pixel)
    params = dict(SERVICE='WMS', VERSION='1.3.0', REQUEST='GetMap', LAYERS=ORTHO_LAYER,
                  CRS='EPSG:2154', STYLES='', FORMAT='image/png', TRANSPARENT='TRUE',
                  WIDTH=width, HEIGHT=height, BBOX=f'{left},{bottom},{right},{top}')
    url = SERVICE+'?'+urlencode(params)
    if target.exists() and valid_ortho(target, width=width, height=height,
                                       service_url=url, layer=ORTHO_LAYER, licence=LICENCE):
        return target
    with urlopen(Request(url,headers={'User-Agent':'RouteForge/0.5'}),timeout=45) as res:
        if res.headers.get_content_type() != 'image/png':
            raise ValueError('Orthophoto IGN indisponible.')
        raw = res.read(22_000_001)
    if len(raw)>22_000_000:
        raise ValueError('Orthophoto trop volumineuse.')
    with Image.open(io.BytesIO(raw)) as img:
        if img.format != 'PNG' or img.size != (width,height):
            raise ValueError('Dimensions orthophoto incorrectes.')
        rgba = img.convert('RGBA')
        if rgba.getchannel('A').getextrema()[0] != 255:
            raise ValueError('Couverture orthophoto incomplète.')
        meta = PngImagePlugin.PngInfo()
        for k,v in dict(layer=ORTHO_LAYER,service=url,provider='IGN',licence=LICENCE,
                        acquired=datetime.now(timezone.utc).isoformat()).items():
            meta.add_text(k,v)
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.png',delete=False) as tmp:
            temp = Path(tmp.name)
        try:
            rgba.convert('RGB').save(temp,pnginfo=meta)
            os.replace(temp,target)
        finally:
            temp.unlink(missing_ok=True)
    return target
