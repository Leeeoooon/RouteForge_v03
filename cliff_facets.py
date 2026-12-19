"""Inspection mesh: local planar patches on steep class-2 returns. No hole filling."""
import argparse
import json
from pathlib import Path
import math
import numpy as np
from pyproj import Transformer
from shapely import MultiPoint
import engine
from cliff_probe import bounds
from copc_roi import query, catalog_assets


def patches(points):
    """Use only convex-hull vertices of observations inside each 2 m 3D voxel."""
    ground = points[points[:,3]==2,:3]
    if not len(ground):
        return [], []
    cells = np.floor(ground/2).astype('int64')
    order = np.lexsort(cells.T)
    cuts = np.flatnonzero(np.any(np.diff(cells[order],axis=0),axis=1))+1
    vertices, faces = [], []
    for group in np.split(ground[order],cuts):
        if len(group)<8:
            continue
        centered = group-group.mean(axis=0)
        values,axes = np.linalg.eigh(centered.T@centered/len(group))
        if values[1]<.04 or values[0]>.01 or abs(axes[2,0])>.7:
            continue
        xy = centered@axes[:,1:]
        hull = MultiPoint(xy).convex_hull
        if hull.area<.15:
            continue
        index = {tuple(p):i for i,p in enumerate(xy)}
        ring = [group[index[p]].tolist() for p in list(hull.exterior.coords)[:-1]]
        start = len(vertices)
        vertices.extend(ring)
        faces.extend([[start,start+i,start+i+1] for i in range(1,len(ring)-1)])
    return vertices,faces


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('catalog','case','project','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    args=parser.parse_args()
    assets=catalog_assets(json.loads(args.catalog.read_bytes()))
    urls=[u for u in assets if '0979_6556_' in u and '_IGN69.copc.laz' in u]
    if len(urls)!=1:
        raise ValueError('Dalle 0979_6556 IGN69 requise.')
    case=json.loads(args.case.read_bytes())
    box=bounds(case)
    x,y=(box[0]+box[2])/2,(box[1]+box[3])/2
    roi=[x-35,y-35,x+35,y+35]
    points,meta=query(urls[0],roi,True)
    vertices,faces=patches(points)
    if not faces:
        raise ValueError('Aucune facette suffisamment documentée.')
    route=json.loads(args.project.read_bytes())['route']
    lon0,lat0=route['geo'][0]
    xx,yy,z=np.asarray(vertices).T
    lon,lat=Transformer.from_crs(2154,4326,always_xy=True).transform(xx,yy)
    scale=math.pi*engine.R/180
    xyz=np.column_stack(((lon-lon0)*scale*math.cos(math.radians(route.get('projection_lat',lat0))),
                         (lat-lat0)*scale,z-route['altitudes'][0]))
    mesh=dict(name='CLIFF_OBSERVED',material='rock',vertices=xyz.tolist(),faces=faces,uv=[[0,0]]*len(xyz))
    result=dict(mesh=mesh,roi=roi,source=meta,reference=[lon0,lat0,route['altitudes'][0],route.get('projection_lat',lat0)],
                licence='IGN Licence Ouverte 2.0',description='Facettes estimées sur retours sol. Lacunes conservées.')
    with args.output.open('x',encoding='utf8') as f:
        json.dump(result,f,separators=(',',':'))
    print(len(points),'retours ;',len(faces),'triangles')
if __name__=='__main__':
    main()
