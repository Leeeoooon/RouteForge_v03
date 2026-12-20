"""Find unclassified roadside returns worth reviewing; never create a guardrail mesh."""
import argparse
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

from cliff_probe import axis, project
from engine import settings


def groups(cloud,road):
    cloud=np.asarray(cloud)
    if cloud.ndim!=2 or cloud.shape[1]!=4 or len(cloud)>2_000_000 or not np.isfinite(cloud).all():
        raise ValueError('Tuile XY Z classe finie de deux millions de retours au maximum.')
    ground=cloud[cloud[:,3]==2,:3]
    points=cloud[cloud[:,3]==1,:3]
    if len(ground)<8 or not len(points):
        return [],dict(unclassified=len(points),roadside=0,supported_height=0)
    proj=project(points,road)
    mask=(np.abs(proj[:,1])>=2)&(proj[:,3]<=9)
    points,proj=points[mask],proj[mask]
    tree=cKDTree(ground[:,:2])
    keep=[]
    for start in range(0,len(points),4096):
        block=points[start:start+4096]
        distances,ids=tree.query(block[:,:2],k=12,distance_upper_bound=1.5)
        for j in np.flatnonzero(np.isfinite(distances[:,7])):
            near=ground[ids[j,np.isfinite(distances[j])]]-block[j]
            # Ground must surround the return, not just border a hidden cliff face.
            angles=np.sort(np.arctan2(near[:,1],near[:,0]))
            if np.diff(np.r_[angles,angles[0]+2*np.pi]).max()>=np.pi:
                continue
            plane=np.column_stack((near[:,:2],np.ones(len(near))))
            coef,_,rank,_=np.linalg.lstsq(plane,near[:,2],rcond=None)
            if (rank==3 and np.linalg.norm(coef[:2])<=.6 and
                    np.max(np.abs(near[:,2]-plane@coef))<=.1 and .45<=-coef[2]<=1.05):
                keep.append(start+j)
    # Require four or more contiguous one-metre station bins on the same road side.
    # Multiple lateral clusters in a bin are ambiguous and break the run.
    output=[]
    retained=np.asarray(keep,dtype=int)
    for side in (-1,1):
        chosen=retained[side*proj[retained,1]>0]
        if not len(chosen):
            continue
        order=chosen[np.argsort(proj[chosen,0],kind='stable')]
        bins=np.floor(proj[order,0]).astype(int)
        runs=[]
        last_bin,last_offset=None,None
        for ids in np.split(order,np.flatnonzero(np.diff(bins))+1):
            off=proj[ids,1]
            current=int(np.floor(proj[ids[0],0]))
            median=float(np.median(off))
            valid=np.ptp(off)<=.4
            if (not valid or last_bin!=current-1 or
                    (last_offset is not None and abs(median-last_offset)>.45)):
                if len(runs)>=4:
                    output.append(np.concatenate(runs))
                runs=[]
            if valid:
                runs.append(ids)
            last_bin,last_offset=current,median
        if len(runs)>=4:
            output.append(np.concatenate(runs))
    return [(points[idx],proj[idx,:2]) for idx in output],dict(
        unclassified=int(np.count_nonzero(cloud[:,3]==1)),roadside=len(points),supported_height=len(keep))


def inventory(cache,project_path):
    with np.load(cache,allow_pickle=False) as data:
        source=str(data['url'].item())
        project_data=json.loads(project_path.read_bytes())
        road=axis(project_data)
        half_width=settings(project_data.get('settings',{}))['width']/2
        runs,stats=groups(data['cloud'],road)
    convert=Transformer.from_crs(2154,4326,always_xy=True)
    features=[]
    for xyz,sl in runs:
        lon,lat=convert.transform(xyz[:,0],xyz[:,1])
        features.append(dict(type='Feature',geometry=dict(type='MultiPoint',
            coordinates=np.column_stack((lon,lat)).tolist()),properties=dict(
            z_ign69_m=xyz[:,2].tolist(),station_min_m=float(sl[:,0].min()),
            station_max_m=float(sl[:,0].max()),median_signed_offset_m=float(np.median(sl[:,1])),
            assumed_half_width_m=half_width,
            within_simulated_pavement=bool(np.all(np.abs(sl[:,1])<=half_width)),
            classification='unclassified returns; object identity unknown',reviewed=False)))
    return dict(type='FeatureCollection',features=features,statistics=stats,source=source,
                licence='IGN LiDAR HD, Licence Ouverte 2.0',
                note='Screening only. Missing runs do not establish the absence of barriers.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('cache','project','out'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    result=inventory(a.cache,a.project)
    with a.out.open('x',encoding='utf8') as stream:
        json.dump(result,stream,allow_nan=False)
    print(json.dumps(dict(**result['statistics'],review_runs=len(result['features']))))

