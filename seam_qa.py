"""Numerical seam audit/conforming subdivision for RouteForge ground surfaces.
Does not validate coverage, 3D rock, collision or real-world accuracy.
"""
import argparse
from collections import Counter, defaultdict
import copy
import json
import math
from pathlib import Path
import zipfile

MAX_FACES = 200_000
MAX_PAIRS = 1_000_000
MAX_BYTES = 100_000_000


def role(name):
    if name == '1ROAD':
        return 'road'
    if name in ('1GRASS_RIGHT', '1GRASS_LEFT'):
        return 'shoulder'
    if name.startswith('1GRASS_TERRAIN'):
        return 'terrain'
    return None


def allowed(a, b):
    return {a, b} in ({'road', 'shoulder'}, {'shoulder', 'terrain'}, {'road', 'terrain'})


def _edge(i, j):
    return (min(i, j), max(i, j))


def _boundary(mesh):
    vertices, uv, faces = mesh['vertices'], mesh['uv'], mesh['faces']
    if len(vertices) != len(uv):
        raise ValueError('Missing per-vertex UVs')
    for items, size in ((vertices, 3), (uv, 2)):
        if any(len(p) != size or any(not math.isfinite(x) for x in p) for p in items):
            raise ValueError('Invalid vertex or UV')
    counts = Counter()
    for f in faces:
        if len(f) != 3 or len(set(f)) != 3 or any(type(i) is not int or not 0 <= i < len(vertices) for i in f):
            raise ValueError('Invalid triangle indices')
        counts.update(_edge(f[i], f[(i+1)%3]) for i in range(3))
    return [e for e, n in counts.items() if n == 1], sum(n > 2 for n in counts.values())


def plan(meshes, xy_tol=1e-6, z_tol=1e-4, pair_budget=MAX_PAIRS, targets=None):
    """Detect boundary vertices lying on other ground mesh edges (not arbitrary gaps)."""
    from shapely import Point, LineString, STRtree
    if not (math.isfinite(xy_tol) and 0 < xy_tol <= .01 and math.isfinite(z_tol) and 0 < z_tol <= .05):
        raise ValueError('Invalid numerical tolerances')
    if type(pair_budget) is not int or not 1 <= pair_budget <= MAX_PAIRS:
        raise ValueError('Invalid candidate budget')
    selected = [(i,m,role(m['name'])) for i,m in enumerate(meshes) if role(m['name'])]
    if sum(len(m['faces']) for _,m,_ in selected) > MAX_FACES:
        raise ValueError('Ground mesh face limit exceeded')
    edges, points, refs = [], [], []
    nonmanifold = 0
    for mi,m,r in selected:
        boundary,bad = _boundary(m)
        nonmanifold += bad
        edges.extend((mi,r,a,b) for a,b in boundary)
        for vi in sorted({i for e in boundary for i in e}):
            points.append(Point(m['vertices'][vi][:2]))
            refs.append((mi,r,vi))
    tree = STRtree(points)
    splits = defaultdict(list)
    pairs = gaps = 0
    max_gap = 0.
    examples = []
    complete = True
    for mi,r,a,b in edges:
        v0,v1 = meshes[mi]['vertices'][a],meshes[mi]['vertices'][b]
        dx,dy = v1[0]-v0[0],v1[1]-v0[1]
        length = math.hypot(dx,dy)
        if length <= xy_tol: continue
        line = LineString([v0[:2],v1[:2]])
        for pi in tree.query(line,predicate='dwithin',distance=xy_tol):
            mj,rj,vi = refs[int(pi)]
            if mi == mj or not allowed(r,rj): continue
            if pairs >= pair_budget:
                complete=False
                break
            pairs+=1
            p=meshes[mj]['vertices'][vi]
            t=((p[0]-v0[0])*dx+(p[1]-v0[1])*dy)/(length*length)
            if not -xy_tol/length <= t <= 1+xy_tol/length: continue
            t=max(0.,min(1.,t))
            if math.hypot(p[0]-v0[0]-t*dx,p[1]-v0[1]-t*dy)>xy_tol: continue
            dz=abs(p[2]-(v0[2]+t*(v1[2]-v0[2])))
            if dz>z_tol:
                gaps+=1; max_gap=max(max_gap,dz)
                if len(examples)<30:
                    examples.append(dict(edge_mesh=meshes[mi]['name'],edge=[a,b],other_mesh=meshes[mj]['name'],other_vertex=vi,gap_z_m=dz))
            elif xy_tol/length < t < 1-xy_tol/length:
                splits[(mi,a,b)].append(t)
                if targets is not None:
                    targets[(mi,a,b,t)]=p[:2]
        if not complete: break
    # Merge candidate split positions that are numerically coincident.
    for key,ts in splits.items():
        mi,a,b=key
        length=math.dist(meshes[mi]['vertices'][a][:2],meshes[mi]['vertices'][b][:2])
        unique=[]
        for t in sorted(ts):
            if not unique or (t-unique[-1])*length>xy_tol: unique.append(t)
        splits[key]=unique
    report=dict(complete=complete,ground_meshes=len(selected),boundary_edges=len(edges),
                candidate_pairs=pairs,t_junction_edges=len(splits),split_vertices=sum(map(len,splits.values())),
                height_mismatch_pairs=gaps,max_height_mismatch_m=max_gap,nonmanifold_index_edges=nonmanifold,
                xy_tol_m=xy_tol,z_tol_m=z_tol,examples=examples,
                note='Only near-coincident cross-mesh boundary vertices; not a coverage or collision proof.')
    return report,splits


def conform(meshes, xy_tol=1e-6, z_tol=1e-4):
    """Split long edges with matching boundary vertices, preserve planes/winding/UVs.
    Refuse to alter meshes if any height mismatch or incomplete audit is detected.
    """
    targets={}
    report,splits=plan(meshes,xy_tol,z_tol,targets=targets)
    if not report['complete'] or report['height_mismatch_pairs'] or report['nonmanifold_index_edges']:
        raise ValueError('Seam repair refused: inspect incomplete audit, height mismatches or nonmanifold edges')
    result=copy.deepcopy(meshes)
    by_mesh=defaultdict(dict)
    for (mi,a,b),ts in splits.items(): by_mesh[mi][(a,b)]=ts
    for mi,edges in by_mesh.items():
        m=result[mi]; vertices,uv,faces=m['vertices'],m['uv'],m['faces']
        edge_ids={}
        def add(p,tex):
            i=len(vertices);vertices.append(p);uv.append(tex);return i
        for (a,b),ts in sorted(edges.items()):
            edge_ids[(a,b)]=[add([*targets[(mi,a,b,t)],vertices[a][2]+t*(vertices[b][2]-vertices[a][2])],
                                 [x+(y-x)*t for x,y in zip(uv[a],uv[b])]) for t in ts]
        new=[]
        for f in faces:
            ring=[]
            for i,a in enumerate(f):
                b=f[(i+1)%3]; ring.append(a)
                ids=edge_ids.get(_edge(a,b),[])
                ring.extend(ids if a<b else reversed(ids))
            if len(ring)==3: new.append(f);continue
            center=add([sum(vertices[i][k] for i in f)/3 for k in range(3)],
                       [sum(uv[i][k] for i in f)/3 for k in range(2)])
            new.extend([center,a,ring[(j+1)%len(ring)]] for j,a in enumerate(ring))
            if len(new)>MAX_FACES: raise ValueError('Repair exceeds face budget')
        m['faces']=new
    after,_=plan(result,xy_tol,z_tol)
    if (not after['complete'] or after['t_junction_edges'] or after['height_mismatch_pairs'] or after['nonmanifold_index_edges']):
        raise ValueError('Seam subdivision did not resolve numerical candidates; inspect source')
    return result,dict(before=report,after=after)


def load_scene(path):
    path=Path(path)
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            hits=[i for i in z.infolist() if i.filename.split('/')[-1]=='scene.json']
            if len(hits)!=1 or hits[0].file_size>MAX_BYTES: raise ValueError('Expected one bounded scene.json')
            return json.loads(z.read(hits[0]))
    if path.stat().st_size>MAX_BYTES: raise ValueError('Scene exceeds limit')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene',type=Path);p.add_argument('--strict',action='store_true')
    p.add_argument('--repair-scene',type=Path,help='Write a separate scene JSON, not a complete export ZIP')
    a=p.parse_args();scene=load_scene(a.scene)
    if a.repair_scene:
        meshes,report=conform(scene['meshes']);scene['meshes']=meshes
        # Keep derived scene statistics consistent; only scene JSON is written.
        if 'stats' in scene:
            scene['stats']['vertices']=sum(len(m['vertices']) for m in meshes)
            scene['stats']['triangles']=sum(len(m['faces']) for m in meshes)
        with a.repair_scene.open('x',encoding='utf-8') as f:json.dump(scene,f,allow_nan=False)
        print(json.dumps(report,indent=2));return 0
    report,_=plan(scene['meshes']);print(json.dumps(report,indent=2))
    if not report['complete']:return 3
    return 2 if a.strict and any(report[k] for k in ('t_junction_edges','height_mismatch_pairs','nonmanifold_index_edges')) else 0


if __name__=='__main__':raise SystemExit(main())
