"""Décor visuel BD TOPO. Les arbres individuels et formes de toit sont estimés."""
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import engine
from ign import LICENCE, LAYER, LIDAR_LAYER

WFS = 'https://data.geopf.fr/wfs/ows'


def acquire(path):
    import rasterio
    target = Path(path).with_suffix('.bdtopo.json')
    if target.is_file():
        return target
    with rasterio.open(path) as src:
        if src.tags().get('layer') not in (LAYER,LIDAR_LAYER,'CRAIG_MNT_LIDAR_HD_50CM') or src.crs.to_epsg() != 2154:
            raise ValueError('Le décor BD TOPO exige un extrait IGN RouteForge.')
        bbox = ','.join(map(str,src.bounds))+',EPSG:2154'
    data = {'service':WFS,'licence':LICENCE,'provider':'IGN BD TOPO',
            'acquired':datetime.now(timezone.utc).isoformat(),'bbox':bbox}
    for layer in ('batiment','zone_de_vegetation'):
        params = dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='BDTOPO_V3:'+layer,
                      srsName='CRS:84',bbox=bbox,outputFormat='application/json',count=1001)
        with urlopen(Request(WFS+'?'+urlencode(params),headers={'User-Agent':'RouteForge/0.6'}),timeout=45) as res:
            raw = res.read(12_000_001)
        if len(raw)>12_000_000:
            raise ValueError('Réponse BD TOPO trop grande. Réduire la zone.')
        d = json.loads(raw)
        features = d['features']
        if len(features)>1000 or int(d['numberMatched'])!=len(features):
            raise ValueError('Couverture BD TOPO tronquée. Réduire la zone.')
        data[layer] = [{'geometry':f['geometry'],'id':f['id'],'nature':f['properties'].get('nature'),
                        'height':f['properties'].get('hauteur')} for f in features]
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def meshes(route,rows,sampler,opts):
    import numpy as np
    import shapely as sh
    path = Path(sampler.ds.name).with_suffix('.bdtopo.json')
    if not path.exists():
        raise ValueError('Acquérir le décor BD TOPO avant le contrôle.')
    source = json.loads(path.read_bytes())
    axis = sh.LineString([p[:2] for p in route['points']])
    domain = axis.buffer(opts['terrain_width'],cap_style='flat')
    road = sh.union_all([sh.Polygon([a[0][:2],b[0][:2],b[-1][:2],a[-1][:2]]) for a,b in zip(rows,rows[1:])])
    domain = domain.difference(road)
    lon,lat = route['geo'][0]
    scale = math.pi*engine.R/180
    origin = np.array([lon,lat])
    meters = np.array([scale*math.cos(math.radians(route.get('projection_lat',lat))),scale])
    def local(feature):
        return sh.transform(sh.geometry.shape(feature['geometry']),lambda xy:(xy-origin)*meters)
    def batch(name,material):
        return dict(name=name,material=material,vertices=[],uv=[],faces=[])
    def face(m,points):
        n = len(m['vertices'])
        m['vertices'].extend(points)
        m['uv'].extend([[0,0]]*len(points))
        m['faces'].append([n,n+1,n+2])
    walls = batch('BUILDINGS','facade')
    trees = batch('TREES','foliage')
    buildings = []
    for f in source['batiment']:
        for poly in sh.get_parts(local(f)):
            if not poly.is_valid or not domain.covers(poly):
                continue
            poly = sh.orient_polygons(poly)
            buildings.append(poly)
            height = f.get('height')
            h = height if isinstance(height,(int,float)) and 0<height<=200 else 6
            roof = max(sampler(x,y) for x,y in poly.exterior.coords)+h
            for tri in sh.constrained_delaunay_triangles(poly).geoms:
                face(walls,[[x,y,roof] for x,y in sh.orient_polygons(tri).exterior.coords[:-1]])
            for ring in [poly.exterior,*poly.interiors]:
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    az,bz = sampler(*a),sampler(*b)
                    face(walls,[[*a,az],[*b,bz],[*b,roof]])
                    face(walls,[[*a,az],[*b,roof],[*a,roof]])
    forest = sh.union_all([sh.make_valid(local(f)) for f in source['zone_de_vegetation']
                           if (f.get('nature') or '').startswith('Forêt')])
    forest = forest.intersection(domain).difference(sh.union_all(buildings)).buffer(-2)
    if not forest.is_empty:
        xmin,ymin,xmax,ymax = forest.bounds
        for ix in range(math.floor(xmin/14),math.ceil(xmax/14)):
            for iy in range(math.floor(ymin/14),math.ceil(ymax/14)):
                x,y = ix*14+3*math.sin(iy*17+ix),iy*14+3*math.cos(ix*13+iy)
                if not forest.contains(sh.Point(x,y)):
                    continue
                z = sampler(x,y)
                ring = [(x+2,y,z),(x,y+2,z),(x-2,y,z),(x,y-2,z)]
                for a,b in zip(ring,ring[1:]+ring[:1]):
                    face(trees,[a,b,(x,y,z+7)])
    return [m for m in (walls,trees) if m['faces']]
