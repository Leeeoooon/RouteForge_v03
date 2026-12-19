"""Estimate candidate road-height anchors and bracket unsupported LiDAR intervals.
No automatic edit to the source road. Stationing is Lambert-93 XY distance.
"""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from cliff_probe import axis, bounds, cloud_points, project, MAX_POINTS


def estimate(points, road, *, bin_m=5., half_width=1.5, max_residual=2.,
             min_returns=5, max_mad=.25, max_gap=400., start_m=0., end_m=None):
    p=np.asarray(points,dtype=float); road=np.asarray(road,dtype=float)
    if (p.ndim!=2 or p.shape[1]!=4 or len(p)>MAX_POINTS or road.ndim!=2 or
            road.shape[1]!=3 or not 2<=len(road)<=20000 or
            not np.isfinite(p).all() or not np.isfinite(road).all()):
        raise ValueError('Invalid point cloud or reference axis')
    if not (1<=bin_m<=20 and .25<=half_width<=3 and .1<=max_residual<=5 and
            type(min_returns) is int and 3<=min_returns<=100 and .01<=max_mad<=1 and
            0<max_gap<=500):
        raise ValueError('Invalid diagnostic settings')
    lengths=np.linalg.norm(np.diff(road[:,:2],axis=0),axis=1)
    if np.any(lengths<.001): raise ValueError('Degenerate reference segment')
    stations=np.r_[0,np.cumsum(lengths)]; end_m=float(stations[-1]) if end_m is None else end_m
    if not (math.isfinite(start_m) and math.isfinite(end_m) and 0<=start_m<end_m<=stations[-1]):
        raise ValueError('Invalid station interval')
    n=math.ceil((end_m-start_m)/bin_m)
    if n>20000:raise ValueError('Too many bins; restrict interval')
    # Only unique ground and bridge-deck returns can become candidate anchors.
    p=np.unique(p[np.isin(p[:,3],[2,17])],axis=0)
    if len(p)*len(road)>250_000_000:raise ValueError('Projection budget exceeded; restrict ROI')
    q=project(p,road)
    inside=(q[:,3]<=half_width)&(q[:,0]>=start_m)&(q[:,0]<=end_m)
    p,q=p[inside],q[inside]
    residual=p[:,2]-q[:,2]
    idx=np.minimum(n-1,np.floor((q[:,0]-start_m)/bin_m).astype(int))
    order=np.argsort(idx,kind='stable'); idx=idx[order]; residual=residual[order]; q=q[order]
    cuts=np.searchsorted(idx,np.arange(n+1))
    rows=[]
    for i in range(n):
        lo=start_m+i*bin_m; hi=min(lo+bin_m,end_m)
        z=residual[cuts[i]:cuts[i+1]]; s=q[cuts[i]:cuts[i+1],0]
        ok=np.abs(z)<=max_residual; z,s=z[ok],s[ok]
        center=(lo+hi)/2
        row=dict(start_m=lo,end_m=hi,station_m=center,reference_z_m=float(np.interp(center,stations,road[:,2])),
                 corridor_returns=int(cuts[i+1]-cuts[i]),accepted_returns=len(z),status='unsupported')
        if len(z)>=min_returns:
            median=float(np.median(z)); mad=float(np.median(np.abs(z-median)))
            coverage=float(np.ptp(s))
            row.update(median_residual_m=median,mad_m=mad,station_span_m=coverage)
            if mad<=max_mad and coverage>=.4*(hi-lo):
                row.update(status='candidate_anchor',estimated_z_m=row['reference_z_m']+median)
        rows.append(row)
    gaps=[];i=0
    while i<n:
        if rows[i]['status']=='candidate_anchor': i+=1; continue
        j=i
        while i<n and rows[i]['status']!='candidate_anchor':i+=1
        g=dict(start_m=rows[j]['start_m'],end_m=rows[i-1]['end_m'],bins=i-j,status='unbracketed')
        if j>0 and i<n:
            a,b=rows[j-1],rows[i]; span=b['station_m']-a['station_m']
            grade=100*(b['estimated_z_m']-a['estimated_z_m'])/span
            g.update(before=a,after=b,bracket_length_m=span,grade_pct=grade,
                     status='interpolation_candidate' if span<=max_gap else 'gap_exceeds_limit')
            if span<=max_gap:
                for r in rows[j:i]:
                    t=(r['station_m']-a['station_m'])/span
                    r['interpolated_z_m']=a['estimated_z_m']+t*(b['estimated_z_m']-a['estimated_z_m'])
        gaps.append(g)
    return dict(station_crs='EPSG:2154',candidate_anchors=sum(r['status']=='candidate_anchor' for r in rows),
                bin_m=bin_m,half_width_m=half_width,max_residual_m=max_residual,min_returns=min_returns,
                max_mad_m=max_mad,max_gap_m=max_gap,rows=rows,gaps=gaps,
                note='Anchors are reference-gated estimates, not surveyed road heights. Unsupported bins may reflect filtering, sparse returns, occlusion or missing coverage. Interpolation is not a measurement; no source profile changed.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',type=Path,required=True);p.add_argument('--project',type=Path,required=True)
    p.add_argument('--cloud',type=Path,nargs='+',required=True);p.add_argument('--assume-ign69',action='store_true')
    p.add_argument('--start-m',type=float,required=True);p.add_argument('--end-m',type=float,required=True)
    p.add_argument('--max-gap',type=float,default=400.);p.add_argument('-o','--output',type=Path,required=True)
    a=p.parse_args(argv)
    case=json.loads(a.case.read_text(encoding='utf-8-sig'))
    road=axis(json.loads(a.project.read_text(encoding='utf-8-sig')))
    points,sources=cloud_points(a.cloud,bounds(case),a.assume_ign69)
    r=estimate(points,road,start_m=a.start_m,end_m=a.end_m,max_gap=a.max_gap)
    r.update(sources=sources,roi_l93=bounds(case),source_points=len(points))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:r[k] for k in ('candidate_anchors','gaps')},ensure_ascii=False))


if __name__=='__main__':main()
