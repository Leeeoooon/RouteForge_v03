"""Reproduce the D6 experiment; retain the original OSRM / RGE ALTI project."""
import csv
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlencode

import shapely as sh
from shapely.geometry import shape
from pyproj import Transformer
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import app
import engine
import ign
import inputs
from scenery import WFS


def section(features, xy):
    roads = [shape(f['geometry']) for f in features
             if f['properties'].get('cpx_numero') == 'D6'
             and f['properties'].get('etat_de_l_objet') == 'En service']
    if not roads or not all(g.has_z for g in roads):
        raise ValueError('Axe 3D de la D6 incomplet.')
    axis = sh.line_merge(sh.MultiLineString(roads))
    if axis.geom_type != 'LineString':
        raise ValueError('Axe D6 discontinu ou embranché.')
    points = [sh.Point(*v) for v in xy]
    stations = [axis.project(p) for p in points]
    if stations[-1] < stations[0]:
        return section(features, xy[::-1])[::-1]
    if any(b<a-.5 for a,b in zip(stations,stations[1:])) or max(p.distance(axis) for p in points)>8:
        raise ValueError('Correspondance ambigüe entre le tracé et la D6.')
    path = [axis.interpolate(stations[0]).coords[0]]
    distance = 0
    for a,b in zip(axis.coords,list(axis.coords)[1:]):
        distance += math.dist(a[:2],b[:2])
        if stations[0]<distance<stations[-1]:
            path.append(b)
    path.append(axis.interpolate(stations[-1]).coords[0])
    if not all(len(p)==3 and math.isfinite(p[2]) and -500<p[2]<5000 for p in path):
        raise ValueError('Z absent ou invalide sur la D6.')
    if sh.hausdorff_distance(sh.LineString(path),sh.LineString(xy),densify=.25)>8:
        raise ValueError('Les deux itinéraires divergent.')
    return path


def main():
    out = ROOT/'outputs'
    out.mkdir(exist_ok=True)
    project = json.loads((ROOT/'examples/carroz_balme.json').read_bytes())
    original = project['route']
    rge = ign.acquire(original,project['settings'],ROOT/'rasters')
    with rasterio.open(rge) as src:
        bbox = ','.join(map(str,src.bounds))+',EPSG:2154'
    params = dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='BDTOPO_V3:troncon_de_route',
                  srsName='EPSG:2154',bbox=bbox,outputFormat='application/json',count=1000)
    url = WFS+'?'+urlencode(params)
    data = app.fetch(url)
    if len(data['features']) != int(data['numberMatched']):
        raise ValueError('Réponse BD TOPO tronquée.')
    to_grid = Transformer.from_crs(4326,2154,always_xy=True)
    to_geo = Transformer.from_crs(2154,4326,always_xy=True)
    xy = [to_grid.transform(*p) for p in original['geo']]
    line = section(data['features'],xy)
    route = inputs.route_from_coords([[*to_geo.transform(x,y),z] for x,y,z in line],10)
    route['source']='IGN BD TOPO, D6, axe 3D photogrammétrique interpolé ; Licence Ouverte 2.0. '+url
    settings = {**project['settings'],'lidar_mnt':True,'shoulder':1}
    lidar = ign.acquire(route,settings,ROOT/'rasters')
    ign.acquire_ortho(lidar)
    target = dict(project,name='carroz_d6_3d',route=route,raster=lidar.name,settings=settings)
    (out/'carroz_d6_3d.json').write_text(json.dumps(target,ensure_ascii=False),encoding='utf-8')
    center = sh.LineString(line)
    with rasterio.open(lidar) as src, (out/'carroz_comparaison.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f)
        writer.writerow(['index','station_m','lon','lat','rge_api_m','lidar_mnt_m','bdtopo_axis_m','offset_xy_m'])
        for i,(p,z,sample,station) in enumerate(zip(xy,original['altitudes'],src.sample(xy,masked=True),engine.stations(original['points']))):
            if sample.mask.any():
                raise ValueError('MNT LiDAR incomplet sur le tracé.')
            pt=sh.Point(*p)
            writer.writerow([i,station,*original['geo'][i],z,float(sample[0]),center.interpolate(center.project(pt)).z,pt.distance(center)])

if __name__=='__main__':
    main()
