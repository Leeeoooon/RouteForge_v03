"""Opt-in grade bridge for an explicitly selected low-confidence road interval."""
import argparse
import copy
import csv
import json
import math
from pathlib import Path


def stations(points):
    s = [0.0]
    for a, b in zip(points, points[1:]):
        d = math.hypot(b[0]-a[0], b[1]-a[1])
        if not math.isfinite(d) or d < .001:
            raise ValueError('Invalid horizontal segment')
        s.append(s[-1]+d)
    return s


def bridge(project, start, end, transition=30., name='carroz_d6_approx'):
    """Keep XY and endpoint heights; blend toward a constant longitudinal grade."""
    result = copy.deepcopy(project)
    r = result['route']
    p, z = r['points'], r['altitudes']
    if len(p) != len(z) or not 0 <= start < end < len(p) or end-start < 2:
        raise ValueError('Invalid bridge interval')
    if not all(len(v)==3 and all(math.isfinite(x) for x in v) for v in p) or not all(math.isfinite(v) for v in z):
        raise ValueError('Invalid XYZ or elevations')
    if any(abs((v[2]-p[0][2])-(h-z[0])) > .02 for v,h in zip(p,z)):
        raise ValueError('Inconsistent absolute/relative elevations')
    if result.get('settings',{}).get('smooth',0):
        raise ValueError('Disable additional smoothing for this explicit variant')
    s = stations(p)
    span = s[end]-s[start]
    if not math.isfinite(transition) or not 0 < transition <= span/2:
        raise ValueError('Transition must be positive and no longer than half the interval')
    grade = (z[end]-z[start])/span
    old = z[:]
    def smooth(t):
        t=max(0.,min(1.,t))
        return t*t*(3-2*t)
    for i in range(start+1,end):
        d=s[i]-s[start]
        w=min(smooth(d/transition),smooth((span-d)/transition))
        z[i]=old[i]+w*(old[start]+grade*d-old[i])
        p[i][2]=p[i][2]+z[i]-old[i]
    def max_grade(values):
        return max(100*abs(values[i]-values[i-1])/(s[i]-s[i-1]) for i in range(start+1,end+1))
    result['name']=name
    result['settings']=dict(result.get('settings',{}),smooth=0)
    meta=dict(method='linear_grade_smoothstep_blend',confidence='estimated',
              reference_name=project.get('name'),start_index=start,end_index=end,
              start_m=s[start],end_m=s[end],start_z_m=old[start],end_z_m=old[end],
              grade_pct=100*grade,transition_m=transition,
              max_abs_change_m=max(abs(z[i]-old[i]) for i in range(start,end+1)),
              max_grade_before_pct=max_grade(old),max_grade_after_pct=max_grade(z),
              note='Explicit approximation, not measured LiDAR dropout or clearance')
    r['source']=str(r.get('source',''))+' ; local estimated grade bridge, see profile_bridge'
    r['profile_bridge']=copy.deepcopy(meta)
    result['profile_bridge']=meta
    return result


def diagnose_csv(path, tolerance=2., max_offset=3.):
    """Bracket disagreements in Codex comparison CSV; not raw return visibility."""
    if not all(math.isfinite(x) and x>0 for x in (tolerance,max_offset)):
        raise ValueError('Invalid thresholds')
    rows=[]
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            s=float(r['station_m']); ref=float(r['bdtopo_axis_m']); off=float(r['offset_xy_m'])
            if not all(math.isfinite(x) for x in (s,ref,off)) or off<0 or (rows and s<=rows[-1]['station_m']):
                raise ValueError('Invalid or non-increasing comparison rows')
            try: lidar=float(r['lidar_mnt_m'])
            except (ValueError,TypeError): lidar=math.nan
            valid=math.isfinite(lidar) and -500<=lidar<=5000 and off<=max_offset
            good=valid and abs(lidar-ref)<=tolerance
            rows.append(dict(station_m=s,reference_m=ref,lidar_m=lidar if valid else None,good=good))
    intervals=[]; i=0
    while i<len(rows):
        if rows[i]['good']:
            i+=1; continue
        start=i
        while i<len(rows) and not rows[i]['good']: i+=1
        end=i-1
        item=dict(start_m=rows[start]['station_m'],end_m=rows[end]['station_m'],sample_count=end-start+1)
        if start>0 and i<len(rows):
            a,b=rows[start-1],rows[i]
            length=b['station_m']-a['station_m']
            item.update(before=a,after=b,bracket_length_m=length,
                        estimate_grade_pct=100*(b['reference_m']-a['reference_m'])/length)
        else: item['status']='unbracketed'
        intervals.append(item)
    return dict(tolerance_m=tolerance,max_offset_m=max_offset,rows=len(rows),intervals=intervals,
                note='Stations refer to original comparison route, not the BD TOPO vertex indexes. MNT agreement is not proof of raw LiDAR visibility. No automatic edits.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path); p.add_argument('--start-index',type=int); p.add_argument('--end-index',type=int)
    p.add_argument('--transition',type=float,default=30.); p.add_argument('--name',default='carroz_d6_approx')
    p.add_argument('--comparison-csv',type=Path); p.add_argument('--tolerance',type=float,default=2.)
    p.add_argument('--max-offset',type=float,default=3.); p.add_argument('-o','--output',type=Path,required=True)
    a=p.parse_args()
    if a.comparison_csv:
        if a.project: p.error('Choose one mode')
        result=diagnose_csv(a.comparison_csv,a.tolerance,a.max_offset)
    else:
        if a.project is None or a.start_index is None or a.end_index is None: p.error('Provide project and both indices')
        result=bridge(json.loads(a.project.read_text(encoding='utf-8-sig')),a.start_index,a.end_index,a.transition,a.name)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(a.output)


if __name__=='__main__': main()
