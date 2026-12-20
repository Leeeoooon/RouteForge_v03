"""Local point-to-point ICP for already roughly aligned, metric survey passes."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from dev.lidar_registration import fit, points


def prepare(cloud, checks, voxel, radius):
    if len(cloud)>2_000_000:
        raise ValueError('Découper le passage en tuiles de deux millions de points au maximum.')
    cloud=points(cloud)
    # Never use holdout points or their local neighbourhood to estimate alignment.
    distance=cKDTree(checks).query(cloud,distance_upper_bound=radius)[0]
    keep=distance>=radius
    if not keep.all():
        cloud=cloud[keep]
    del keep,distance
    if len(cloud)<6:
        raise ValueError('Support insuffisant hors des contrôles.')
    origin=cloud.min(axis=0)
    extents=np.floor((cloud.max(axis=0)-origin)/voxel)
    if not np.all(extents<2**63):
        raise ValueError('Étendue de tuile incompatible avec le pas voxel.')
    shape=[int(v)+1 for v in extents]
    if math.prod(shape)<=np.iinfo(np.int64).max:
        # Row-major keys preserve lexicographic voxel order without sorting XYZ triples.
        keys=np.zeros(len(cloud),dtype=np.int64)
        for k,size in enumerate(shape):
            keys*=size
            keys+=np.floor((cloud[:,k]-origin[k])/voxel).astype(np.int64)
        _,inv,counts=np.unique(keys,return_inverse=True,return_counts=True)
    else:
        cells=np.floor((cloud-origin)/voxel).astype(np.int64)
        _,inv,counts=np.unique(cells,axis=0,return_inverse=True,return_counts=True)
    return np.column_stack([np.bincount(inv,weights=cloud[:,k])/counts for k in range(3)])


def register(source,target,check_source,check_target,voxel=.25,gate=1.,max_iterations=60):
    cs,ct=points(check_source),points(check_target)
    if len(cs)<3 or cs.shape!=ct.shape or min(np.linalg.matrix_rank(x-x.mean(0)) for x in (cs,ct))<2:
        raise ValueError('Trois contrôles homologues indépendants non alignés requis.')
    if not np.isfinite([voxel,gate]).all() or not 0<voxel<=gate or not 1<=max_iterations<=200:
        raise ValueError('Paramètres ICP invalides.')
    a=prepare(source,cs,voxel,gate)
    b=prepare(target,ct,voxel,gate)
    tree=cKDTree(b)
    rotation=np.eye(3);translation=np.zeros(3);converged=False
    def pairs(current):
        dist,j=tree.query(current,distance_upper_bound=gate)
        valid=np.flatnonzero(np.isfinite(dist))
        if len(valid)<6:
            raise ValueError('Recouvrement insuffisant dans le rayon de recherche.')
        # Only the closest source per target, then trim the largest residuals.
        order=valid[np.argsort(dist[valid],kind='stable')]
        _,first=np.unique(j[order],return_index=True)
        ids=order[np.sort(first)]
        ids=ids[:max(6,int(len(ids)*.9))]
        if len(ids)<6:
            raise ValueError('Moins de six correspondances distinctes.')
        return ids,j[ids]
    for iteration in range(1,max_iterations+1):
        ids,j=pairs(a@rotation+translation)
        solution=fit(a[ids],b[j],cs,ct)
        r=np.asarray(solution['rotation_row_vector']);t=np.asarray(solution['translation_m'])
        change=np.max(np.linalg.norm(a[ids]@(rotation-r)+translation-t,axis=1))
        rotation,translation=r,t
        if change<1e-5:
            converged=True
            break
    ids,j=pairs(a@rotation+translation)
    errors=np.linalg.norm(a[ids]@rotation+translation-b[j],axis=1)
    return dict(rotation_row_vector=rotation.tolist(),translation_m=translation.tolist(),
                converged=converged,iterations=iteration,matched=len(ids),source_voxels=len(a),
                target_voxels=len(b),retained_source_fraction=len(ids)/len(a),
                paired_rmse_m=float(np.sqrt(np.mean(errors**2))),holdout=solution['holdout'],
                voxel_m=voxel,gate_m=gate,holdout_exclusion_m=gate,
                note='Local rigid fit; convergence does not establish true alignment. Check control provenance.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('target',type=Path)
    p.add_argument('checks',type=Path,help='JSON source/target XYZ pairs, independent of calibration')
    p.add_argument('--voxel',type=float,default=.25);p.add_argument('--gate',type=float,default=1.)
    p.add_argument('-o',type=Path,required=True)
    args=p.parse_args();checks=json.loads(args.checks.read_bytes())
    report=register(np.load(args.source,mmap_mode='r'),np.load(args.target,mmap_mode='r'),
                    checks['source'],checks['target'],args.voxel,args.gate)
    with args.o.open('x',encoding='utf8') as f:json.dump(report,f,indent=2,allow_nan=False)
    raise SystemExit(0 if report['converged'] else 2)
