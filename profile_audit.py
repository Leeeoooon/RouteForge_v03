"""Read-only longitudinal profile audit for RouteForge project JSON (metres)."""
import argparse
import bisect
import json
import math
from pathlib import Path


def audit(project, threshold=20.0, window=30.0):
    """Flag suspect grades; never replace source elevations or assert accuracy."""
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError('Le seuil de pente doit être positif et fini.')
    if not math.isfinite(window) or window <= 0:
        raise ValueError('La fenêtre doit être positive et finie.')
    route = project.get('route', project)
    points = route.get('points', [])
    if len(points) < 2 or any(len(p) != 3 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
            for v in p) for p in points):
        raise ValueError('Au moins deux points XYZ finis sont nécessaires.')
    stations = [0.0]
    raw = []
    z = [p[2] for p in points]
    for i, (a, b) in enumerate(zip(points, points[1:])):
        d = math.hypot(b[0]-a[0], b[1]-a[1])
        if d < .001:
            raise ValueError(f'Segment horizontal trop court : {i}.')
        stations.append(stations[-1]+d)
        raw.append(100*(b[2]-a[2])/d)

    def elevation(s):
        i = min(len(z)-2, bisect.bisect_right(stations, s)-1)
        t = (s-stations[i])/(stations[i+1]-stations[i])
        return z[i]+t*(z[i+1]-z[i])

    length = stations[-1]
    span = min(window, length)
    # Full-width windows even near endpoints, evaluated at source vertices.
    averaged = []
    for s in stations:
        lo = min(max(0.0, s-span/2), length-span)
        hi = lo+span
        averaged.append(100*(elevation(hi)-elevation(lo))/span)
    geo = route.get('geo')
    geo = geo if isinstance(geo, list) and len(geo) == len(points) else None
    regions = []
    for i, grade in enumerate(raw):
        if abs(grade) <= threshold:
            continue
        if regions and regions[-1]['end_index'] == i:
            region = regions[-1]
            region['end_index'] = i+1
            if abs(grade) > abs(region['peak_grade_pct']):
                region['peak_grade_pct'] = grade
        else:
            regions.append({'start_index': i, 'end_index': i+1,
                            'peak_grade_pct': grade})
    for region in regions:
        a, b = region['start_index'], region['end_index']
        region.update(start_m=stations[a], end_m=stations[b],
                      length_m=stations[b]-stations[a],
                      max_window_grade_pct=max(map(abs, averaged[a:b+1])))
        if geo is not None:
            region.update(start_lonlat=geo[a], end_lonlat=geo[b])
    alt = route.get('altitudes')
    mismatch = None
    if isinstance(alt, list) and len(alt) == len(z) and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in alt):
        mismatch = max(abs((v-alt[0])-(h-z[0])) for v, h in zip(alt, z))
    return dict(source=route.get('source'), length_m=length, point_count=len(points),
                threshold_pct=threshold, requested_window_m=window, effective_window_m=span,
                max_raw_grade_pct=max(map(abs, raw)),
                max_window_grade_pct=max(map(abs, averaged)),
                flagged_segments=sum(abs(g)>threshold for g in raw),
                total_segments=len(raw),
                flagged_length_m=sum(r['length_m'] for r in regions),
                altitude_relative_mismatch_max_m=mismatch,
                regions=regions,
                note='Seuil indicatif, non mesure de précision. Fenêtres évaluées aux sommets source; aucune altitude corrigée.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('--threshold', type=float, default=20.0)
    parser.add_argument('--window', type=float, default=30.0)
    parser.add_argument('-o', '--output', type=Path)
    parser.add_argument('--strict', action='store_true', help='Code 2 si une pente brute dépasse le seuil.')
    args = parser.parse_args(argv)
    try:
        result = audit(json.loads(args.project.read_text(encoding='utf-8-sig')), args.threshold, args.window)
        content = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n'
        if args.output:
            if args.output.resolve() == args.project.resolve():
                raise ValueError('Le rapport ne peut pas écraser le projet source.')
            args.output.write_text(content, encoding='utf-8')
        else:
            print(content, end='')
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    return 2 if args.strict and result['flagged_segments'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
