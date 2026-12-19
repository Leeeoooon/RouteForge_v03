"""Read-only XY topology audit of RouteForge road/terrain scene meshes."""
import argparse
import json
import math
from pathlib import Path
import zipfile

MAX_FACES = 100_000
MAX_PAIRS = 500_000
MAX_BYTES = 100_000_000


def audit(scene, *, area_tol=1e-6, pair_budget=MAX_PAIRS, examples=30):
    """Detect overlapping triangle interiors, not normal shared edges.

    XY overlap is a review flag, not proof of 3D collision (e.g. bridges).
    The bounded audit explicitly reports when the candidate budget is exhausted.
    """
    from shapely import Polygon, STRtree
    if not math.isfinite(area_tol) or area_tol <= 0:
        raise ValueError('area_tol must be finite and positive')
    if not isinstance(pair_budget, int) or not 1 <= pair_budget <= MAX_PAIRS:
        raise ValueError('Invalid pair budget')
    if not isinstance(examples, int) or not 0 <= examples <= 100:
        raise ValueError('Invalid example limit')
    meshes = scene['meshes']
    total = sum(len(m['faces']) for m in meshes)
    if total > MAX_FACES:
        raise ValueError('Scene exceeds audit face limit; audit smaller sections')
    polygons, refs = [], []
    counts = dict(invalid_faces=0, degenerate_xy=0, reversed_xy=0,
                  overlap_pairs=0, tested_pairs=0)
    issues = []

    def record(kind, **fields):
        if len(issues) < examples:
            issues.append(dict(kind=kind, **fields))

    for mi, mesh in enumerate(meshes):
        vs = mesh['vertices']
        for fi, face in enumerate(mesh['faces']):
            ref = dict(mesh=mi, name=mesh.get('name', ''), face=fi)
            if (not isinstance(face, (list, tuple)) or len(face) != 3 or
                    any(type(i) is not int or not 0 <= i < len(vs) for i in face)):
                counts['invalid_faces'] += 1
                record('invalid_face', **ref)
                continue
            pts = [vs[i] for i in face]
            if any(not isinstance(p, (list, tuple)) or len(p) != 3 or
                   any(type(v) not in (int, float) or not math.isfinite(v) for v in p)
                   for p in pts):
                counts['invalid_faces'] += 1
                record('invalid_vertex', **ref)
                continue
            a, b, c = pts
            signed = ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
            if abs(signed) <= area_tol:
                counts['degenerate_xy'] += 1
                record('degenerate_xy', **ref)
                continue
            if signed < 0:
                counts['reversed_xy'] += 1
                record('reversed_xy', **ref)
            polygons.append(Polygon([p[:2] for p in pts]))
            refs.append(ref)

    complete = True
    if polygons:
        tree = STRtree(polygons)
        for i, poly in enumerate(polygons):
            for j in tree.query(poly):
                j = int(j)
                if j <= i:
                    continue
                if counts['tested_pairs'] >= pair_budget:
                    complete = False
                    break
                counts['tested_pairs'] += 1
                overlap = poly.intersection(polygons[j]).area
                if overlap > area_tol:
                    counts['overlap_pairs'] += 1
                    record('overlap_xy', a=refs[i], b=refs[j], area_m2=overlap)
            if not complete:
                break
    return dict(total_faces=total, area_tolerance_m2=area_tol, complete=complete,
                **counts, examples=issues,
                note='XY overlaps require review; vertical separation, seams and collision are not validated.')


def load_scene(path):
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as archive:
            candidates = [i for i in archive.infolist() if i.filename.split('/')[-1] == 'scene.json']
            if len(candidates) != 1 or candidates[0].file_size > MAX_BYTES:
                raise ValueError('Expected exactly one scene.json within size limit')
            return json.loads(archive.read(candidates[0]))
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Scene exceeds size limit')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def ground_scene(scene):
    """Select only ground surfaces; excluded objects need separate 3D checks."""
    from seam_qa import role
    selected=[m for m in scene['meshes'] if role(m['name'])]
    if not any(m['name']=='1ROAD' for m in selected):
        raise ValueError('Ground-only audit requires 1ROAD')
    return dict(scene,meshes=selected),[m['name'] for m in scene['meshes'] if not role(m['name'])]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path, help='scene.json or exported ZIP')
    parser.add_argument('--pair-budget', type=int, default=MAX_PAIRS)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--ground-only', action='store_true', help='Exclude decor/vertical obstacles; validate them separately in 3D')
    args = parser.parse_args(argv)
    try:
        scene=load_scene(args.scene)
        excluded=[]
        if args.ground_only: scene,excluded=ground_scene(scene)
        result = audit(scene, pair_budget=args.pair_budget)
        result.update(ground_only=args.ground_only,excluded_meshes=excluded)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, ImportError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    if not result['complete']:
        return 3
    if args.strict and any(result[k] for k in ('invalid_faces', 'degenerate_xy', 'reversed_xy', 'overlap_pairs')):
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
