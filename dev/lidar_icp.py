"""Local point-to-point ICP for prealigned metric XYZ clouds; SciPy required."""
import numpy as np
from scipy.spatial import cKDTree

def cloud(value):
    a=np.asarray(value,dtype=float)
    if a.ndim!=2 or a.shape[1]!=3 or len(a)<3 or not np.isfinite(a).all():
        raise ValueError('Expected finite Nx3 cloud with at least three points')
    return a

def align(source,target,check_source,check_target,*,max_distance=1.0,trim=0.8,iterations=40,tolerance=1e-5,max_points=100000):
    a,b,c,d=map(cloud,(source,target,check_source,check_target))
    if c.shape!=d.shape:raise ValueError('Holdout correspondences must match')
    if not np.isfinite([max_distance,trim,tolerance]).all() or not (max_distance>0 and 0<trim<=1 and tolerance>0 and 1<=iterations<=200 and max_points>=3):
        raise ValueError('Invalid ICP configuration')
    # Deterministic sampling; callers should supply spatially balanced points.
    if len(a)>max_points:a=a[np.linspace(0,len(a)-1,max_points,dtype=int)]
    if len(b)>max_points:b=b[np.linspace(0,len(b)-1,max_points,dtype=int)]
    tree=cKDTree(b);r=np.eye(3);t=np.zeros(3);history=[];converged=False
    def pairs(x):
        dist,idx=tree.query(x,k=1)
        keep=np.flatnonzero(dist<=max_distance)
        if len(keep)<3:raise ValueError('Insufficient overlap')
        keep=keep[np.argsort(dist[keep])[:max(3,int(len(keep)*trim))]]
        return keep,idx[keep],dist
    for _ in range(iterations):
        x=a@r+t;i,j,_=pairs(x)
        p,q=x[i],b[j];pc=p-p.mean(0);qc=q-q.mean(0)
        if min(np.linalg.matrix_rank(pc),np.linalg.matrix_rank(qc))<2:raise ValueError('Degenerate correspondences')
        u,_,vt=np.linalg.svd(pc.T@qc)
        fix=np.eye(3);fix[-1,-1]=np.sign(np.linalg.det(u@vt))
        dr=u@fix@vt;dt=q.mean(0)-p.mean(0)@dr
        r=r@dr;t=t@dr+dt
        updated=a@r+t;k,_,dist=pairs(updated)
        rmse=float(np.sqrt(np.mean(dist[k]**2)));history.append(rmse)
        displacement=float(np.max(np.linalg.norm(updated-x,axis=1)))
        if displacement<tolerance:converged=True;break
    residual=c@r+t-d
    return dict(rotation_row_vector=r.tolist(),translation_m=t.tolist(),converged=converged,iterations=len(history),trimmed_rmse_m=history[-1],inlier_fraction=float(np.mean(dist<=max_distance)),holdout_rmse_m=float(np.sqrt(np.mean(np.sum(residual**2,axis=1)))),holdout_vertical_rmse_m=float(np.sqrt(np.mean(residual[:,2]**2))),holdout_max_m=float(np.linalg.norm(residual,axis=1).max()),note='Local alignment only; convergence does not establish accuracy. Verify holdout provenance and overlap.')
