"""Generate visual-only barrier ribbons from reviewed XYZ polylines (Z up).
Input coordinates must already be in local scene metres, with surveyed base Z.
No inferred elevation, collision geometry or connection across separate runs.
"""
import numpy as np

def ribbon(points, name, height=0.75, depth=0.15):
    p=np.asarray(points,dtype=float)
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<2 or not np.isfinite(p).all():
        raise ValueError('Expected finite XYZ polyline')
    if not np.isfinite([height,depth]).all() or not 0<depth<height:
        raise ValueError('Invalid ribbon dimensions')
    if not name or name[0].isdigit():
        raise ValueError('Visual mesh name must not have numeric prefix')
    lengths=np.linalg.norm(np.diff(p,axis=0),axis=1)
    if (lengths<1e-6).any():raise ValueError('Duplicate points')
    station=np.r_[0,np.cumsum(lengths)]
    vertices=[];uv=[];faces=[]
    for q,s in zip(p,station):
        for z,v in ((height-depth,0),(height,1)):
            vertices.append([float(q[0]),float(q[1]),float(q[2]+z)])
            uv.append([float(s),v])
    for i in range(len(p)-1):
        a=2*i;b=a+2
        faces.extend([[a,b,b+1],[a,b+1,a+1]])
    return dict(name=name,material='guardrail',vertices=vertices,uv=uv,faces=faces)

def build(runs):
    return [ribbon(run['points'],f'guardrail_{i}') for i,run in enumerate(runs)]
