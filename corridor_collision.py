"""Approximate simulation envelope against observed facets, including vertical faces."""
import argparse
import json
import numpy as np
from seam_qa import load_scene


def intersects(triangle,half):
    # Separating-axis test in box coordinates, also catches fully enclosed faces.
    edges=np.roll(triangle,-1,axis=0)-triangle
    axes=np.vstack([np.eye(3),np.cross(edges[0],edges[1]),
                    np.cross(edges[:,None,:],np.eye(3)[None,:,:]).reshape(-1,3)])
    projections=triangle@axes.T
    radius=np.abs(axes)@half
    return bool(np.all((projections.min(axis=0)<=radius+1e-9)&
                       (projections.max(axis=0)>=-radius-1e-9)))


def audit(scene):
    rock=next(m for m in scene['meshes'] if m['name']=='CLIFF_OBSERVED')
    triangles=np.asarray(rock['vertices'])[np.asarray(rock['faces'])]
    lo,hi=triangles.min(axis=1),triangles.max(axis=1)
    points=np.asarray(scene['points'])
    hits=set()
    pairs=0
    for a,b in zip(points,points[1:]):
        forward=b-a
        length=np.linalg.norm(forward)
        forward=forward/length
        side=np.cross(forward,[0,0,1.])
        side/=np.linalg.norm(side)
        up=np.cross(side,forward)
        axes=np.vstack([forward,side,up])
        half=np.array([length/2+2,1,1.5])
        center=(a+b)/2+1.5*up
        radius=half@np.abs(axes)
        candidates=np.where(np.all((hi>=center-radius)&(lo<=center+radius),axis=1))[0]
        pairs+=len(candidates)
        for i in candidates:
            if intersects((triangles[i]-center)@axes.T,half):
                hits.add(int(i))
    return dict(observed_intersecting_faces=len(hits),candidate_pairs=pairs,
                segments=len(points)-1,envelope_m=[4,2,3],first_face_ids=sorted(hits)[:20],
                coverage='Trajet axial, facettes présentes uniquement. Lacunes inconnues.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene')
    from pathlib import Path
    result=audit(load_scene(Path(p.parse_args().scene)))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(2 if result['observed_intersecting_faces'] else 0)
