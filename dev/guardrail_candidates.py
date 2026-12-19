"""Screen surveyed barrier polylines against a metric road axis; never invent barriers.
Input JSON: {"axis":[[x,y],...],"barriers":[{"id":"...", "points":[[x,y],...]}]}.
All coordinates must share a metric CRS. Output candidates only, not meshes.
"""
import argparse
import json
from pathlib import Path
import numpy as np

def screen(data, min_offset=2.5,max_offset=12.0,step=1.0):
    if not 0<=min_offset<max_offset or step<=0:raise ValueError('Invalid corridor')
    axis=np.asarray(data['axis'],float)
    if axis.ndim!=2 or axis.shape[1]!=2 or len(axis)<2 or not np.isfinite(axis).all():raise ValueError('Invalid axis')
    d=np.diff(axis,axis=0);length=np.linalg.norm(d,axis=1)
    if (length<=0).any():raise ValueError('Duplicate axis points')
    chain=np.r_[0,np.cumsum(length)]
    results=[]
    for barrier in data['barriers']:
        p=np.asarray(barrier['points'],float)
        if p.ndim!=2 or p.shape[1]!=2 or len(p)<2 or not np.isfinite(p).all():raise ValueError('Invalid barrier')
        samples=[]
        for a,b in zip(p[:-1],p[1:]):
            n=max(1,int(np.ceil(np.linalg.norm(b-a)/step)))
            if n>100000:raise ValueError('Segment sampling budget exceeded')
            samples.extend(a+(b-a)*t/n for t in range(n))
        samples.append(p[-1])
        runs=[];current=[]
        for q in samples:
            t=np.clip(np.sum((q-axis[:-1])*d,axis=1)/length**2,0,1)
            delta=q-(axis[:-1]+t[:,None]*d)
            dist=np.linalg.norm(delta,axis=1);i=int(dist.argmin())
            side=float(d[i,0]*delta[i,1]-d[i,1]*delta[i,0])
            if min_offset<=dist[i]<=max_offset and abs(side)>1e-8:
                row=dict(x=float(q[0]),y=float(q[1]),station_m=float(chain[i]+t[i]*length[i]),offset_m=float(dist[i]),side='left' if side>0 else 'right')
                if current and (current[-1]['side']!=row['side'] or abs(current[-1]['station_m']-row['station_m'])>max(5,3*step)):
                    if len(current)>1:runs.append(current)
                    current=[]
                current.append(row)
            else:
                if len(current)>1:runs.append(current)
                current=[]
        if len(current)>1:runs.append(current)
        results.append(dict(id=barrier['id'],runs=runs))
    return dict(candidates=results,geometry_generated=False,note='Screened source evidence only; height, road edge, topology and collisions require review.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('-o',type=Path,required=True)
    a=p.parse_args();a.o.write_text(json.dumps(screen(json.loads(a.input.read_bytes())),indent=2,allow_nan=False),encoding='utf-8')
