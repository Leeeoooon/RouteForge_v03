"""Read-only scene metrics and spatial LOD planning; no mesh mutation."""
import argparse
import json
from pathlib import Path
import numpy as np

def measure(scene, cell=100.0):
    if not np.isfinite(cell) or cell<=0: raise ValueError('Invalid cell size')
    rows=[]
    for mesh in scene['meshes']:
        p=np.asarray(mesh['vertices'],dtype=float)
        f=np.asarray(mesh['faces'])
        if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all(): raise ValueError('Invalid vertices')
        if f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in 'iu' or (f<0).any() or (f>=len(p)).any(): raise ValueError('Invalid faces')
        tri=p[f]
        area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
        cells=np.floor(tri.mean(axis=1)[:,:2]/cell).astype(np.int64)
        _,counts=np.unique(cells,axis=0,return_counts=True)
        physical=mesh['name'][:1].isdigit()
        rows.append(dict(name=mesh['name'],vertices=len(p),triangles=len(f),degenerate=int((area<1e-10).sum()),area_m2=round(float(area.sum()),2),physical=physical,lod_candidate=not physical,occupied_cells=len(counts),max_faces_per_cell=int(counts.max()) if len(counts) else 0))
    return dict(meshes=rows,triangles=sum(x['triangles'] for x in rows),visual_candidate_triangles=sum(x['triangles'] for x in rows if x['lod_candidate']),cell_m=cell,game_validated=False,note='LOD candidates require semantic review; no simplification performed.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene',type=Path);p.add_argument('--cell',type=float,default=100)
    a=p.parse_args();print(json.dumps(measure(json.loads(a.scene.read_bytes()),a.cell),indent=2,allow_nan=False))
