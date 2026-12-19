"""Rigid alignment of matched metric XYZ control points, not automatic ICP."""
import numpy as np

def points(x):
    a=np.asarray(x,float)
    if a.ndim!=2 or a.shape[1]!=3 or not np.isfinite(a).all():raise ValueError('Invalid XYZ')
    return a

def fit(source,target,check_source,check_target):
    a,b,c,d=map(points,(source,target,check_source,check_target))
    if a.shape!=b.shape or c.shape!=d.shape or len(a)<3 or len(c)<1:raise ValueError('Matched controls and independent checks required')
    ac=a-a.mean(0);bc=b-b.mean(0)
    if min(np.linalg.matrix_rank(ac),np.linalg.matrix_rank(bc))<2:raise ValueError('Collinear controls')
    u,s,vt=np.linalg.svd(ac.T@bc)
    correction=np.eye(3);correction[-1,-1]=np.sign(np.linalg.det(u@vt))
    rotation=u@correction@vt
    translation=b.mean(0)-a.mean(0)@rotation
    def metrics(x,y):
        residual=x@rotation+translation-y
        dist=np.linalg.norm(residual,axis=1)
        return dict(count=len(x),rmse_m=float(np.sqrt(np.mean(dist**2))),max_m=float(dist.max()),vertical_rmse_m=float(np.sqrt(np.mean(residual[:,2]**2))))
    return dict(rotation_row_vector=rotation.tolist(),translation_m=translation.tolist(),fit=metrics(a,b),holdout=metrics(c,d),note='Independent holdout provenance must be verified by caller; no automatic correspondence or accuracy certification.')
