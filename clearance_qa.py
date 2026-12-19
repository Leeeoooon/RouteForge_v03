"""Sample vertical gaps between road and explicitly selected obstacle meshes.
Simulation geometry only: no-hit is unknown, not evidence of physical clearance.
"""
import argparse
import json
import math
from pathlib import Path
from seam_qa import load_scene

MAX_FACES = 100_000
MAX_SAMPLES = 200_000
MAX_PAIRS = 1_000_000


def triangles(mesh):
    v = mesh['vertices']
    for i, face in enumerate(mesh['faces']):
        if len(face) != 3 or len(set(face)) != 3 or any(type(j) is not int or not 0 <= j < len(v) for j in face):
            raise ValueError(f'Invalid face {mesh["name"]}:{i}')
        p = [v[j] for j in face]
        if any(len(q) != 3 or any(not math.isfinite(x) for x in q) for q in p):
            raise ValueError('Invalid XYZ')
        yield i, p


def det(p):
    a,b,c=p
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def interpolate(p,x,y):
    a,b,c=p
    d=det(p)
    u=((x-a[0])*(c[1]-a[1])-(y-a[1])*(c[0]-a[0]))/d
    v=((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))/d
    if min(u,v,1-u-v)<-1e-8:
        return None
    return a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])


def audit(scene, obstacle_names, *, step=1., min_gap=3., max_gap=30., contact_tol=.01):
    from shapely import Point, Polygon, STRtree
    if not (math.isfinite(step) and .25 <= step <= 5 and
            math.isfinite(min_gap) and 0 < min_gap <= max_gap <= 100 and
            math.isfinite(contact_tol) and 0 < contact_tol <= .05):
        raise ValueError('Invalid sampling settings')
    if not obstacle_names or '1ROAD' in obstacle_names:
        raise ValueError('Select explicit non-road obstacle mesh names')
    roads=[m for m in scene['meshes'] if m['name']=='1ROAD']
    obstacles=[m for m in scene['meshes'] if m['name'] in obstacle_names]
    if len(roads)!=1 or {m['name'] for m in obstacles}!=set(obstacle_names):
        raise ValueError('Road or selected obstacle mesh missing')
    if sum(len(m['faces']) for m in roads+obstacles)>MAX_FACES:
        raise ValueError('Face budget exceeded; restrict ROI')
    polygons, refs = [], []
    vertical=0
    for m in obstacles:
        for i,p in triangles(m):
            if abs(det(p))<=1e-10:
                vertical+=1; continue
            polygons.append(Polygon([q[:2] for q in p]))
            refs.append((m['name'],i,p))
    tree=STRtree(polygons)
    counts=dict(sample_evaluations=0, hit_samples=0, unknown_samples=0,
                low_gap_samples=0, contact_samples=0, candidate_pairs=0)
    smallest=None; examples=[]; complete=True
    for i,p in triangles(roads[0]):
        if abs(det(p))<=1e-10: raise ValueError('Degenerate road face')
        n=max(1,math.ceil(max(math.dist(p[j][:2],p[(j+1)%3][:2]) for j in range(3))/step))
        if counts['sample_evaluations']+(n+1)*(n+2)//2>MAX_SAMPLES:
            complete=False; break
        for j in range(n+1):
            for k in range(n-j+1):
                u,v=j/n,k/n
                x,y,z=[p[0][q]+u*(p[1][q]-p[0][q])+v*(p[2][q]-p[0][q]) for q in range(3)]
                hits=[]
                for index in tree.query(Point(x,y)):
                    if counts['candidate_pairs']>=MAX_PAIRS:
                        complete=False; break
                    counts['candidate_pairs']+=1
                    name,face,tri=refs[int(index)]
                    h=interpolate(tri,x,y)
                    if h is not None and -contact_tol<=h-z<=max_gap:
                        hits.append((h-z,name,face))
                if not complete: break
                counts['sample_evaluations']+=1
                if not hits:
                    counts['unknown_samples']+=1; continue
                gap,name,face=min(hits)
                counts['hit_samples']+=1
                smallest=gap if smallest is None else min(smallest,gap)
                if gap<=contact_tol: counts['contact_samples']+=1
                if gap<min_gap:
                    counts['low_gap_samples']+=1
                    if len(examples)<30:
                        examples.append(dict(road_face=i,obstacle=name,obstacle_face=face,
                                             xyz=[x,y,z],gap_m=gap))
            if not complete: break
        if not complete: break
    return dict(complete=complete,**counts,min_sampled_gap_m=smallest,
                skipped_vertical_or_xy_degenerate_faces=vertical,
                sample_step_m=step,minimum_target_gap_m=min_gap,max_search_gap_m=max_gap,
                obstacles=sorted(set(obstacle_names)),examples=examples,
                note='Sampled vertical mesh gaps only; no-hit is unknown. Vertical walls, between-sample intersections, collision physics and real clearance are not validated.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene',type=Path);p.add_argument('--obstacle',action='append',required=True)
    p.add_argument('--step',type=float,default=1.);p.add_argument('--min-gap',type=float,default=3.)
    p.add_argument('--max-gap',type=float,default=30.);p.add_argument('--strict',action='store_true')
    a=p.parse_args(argv)
    r=audit(load_scene(a.scene),a.obstacle,step=a.step,min_gap=a.min_gap,max_gap=a.max_gap)
    print(json.dumps(r,indent=2,allow_nan=False))
    if not r['complete']: return 3
    return 2 if a.strict and r['low_gap_samples'] else 0


if __name__=='__main__': raise SystemExit(main())
