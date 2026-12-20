"""Solid barriers for explicitly reviewed XYZ runs, in the route's local frame."""
import math
import numpy as np


def surveyed_meshes(route):
    survey=route.get('guardrail_survey')
    if not survey:
        return []
    if not isinstance(survey,dict) or not isinstance(survey.get('runs'),list):
        raise ValueError('Liste de tronçons de glissières requise.')
    if not route.get('geo') or not route.get('altitudes'):
        raise ValueError('Origine géoréférencée requise pour les glissières.')
    expected=[*route['geo'][0],route['altitudes'][0],route.get('projection_lat',route['geo'][0][1])]
    if survey.get('reference')!=expected or survey.get('units')!='m':
        raise ValueError('Repère de glissières incompatible.')
    meshes=[]
    total=0
    for i,run in enumerate(survey['runs']):
        if (not isinstance(run,dict) or run.get('reviewed') is not True or
                not all(isinstance(run.get(key),str) and run[key].strip() for key in ('source_id','licence'))):
            raise ValueError('Source, licence et revue XYZ requises.')
        p=np.asarray(run.get('points'),dtype=float)
        if p.ndim!=2 or p.shape[1]!=3 or len(p)<2 or not np.isfinite(p).all():
            raise ValueError('Tracé XYZ invalide.')
        delta=np.diff(p[:,:2],axis=0)
        length=np.linalg.norm(delta,axis=1)
        if min(length)<.05:
            raise ValueError('Points confondus en plan.')
        station=np.r_[0,np.cumsum(length)]
        total+=len(p)+math.ceil(station[-1]/2)
        if total>25000:
            raise ValueError('Lot de glissières trop grand.')
        direction=delta/length[:,None]
        normals=direction[:,::-1]*[-1,1]
        miter=np.vstack([normals[0],normals[:-1]+normals[1:],normals[-1]])
        denom=np.sum(miter[1:-1]*normals[1:],axis=1)
        if np.any(denom<.5):
            raise ValueError('Coude ambigu : vérifier la continuité du relevé.')
        miter[1:-1]/=denom[:,None]
        vertices=[];faces=[]
        def solid(rings):
            base=len(vertices)
            for ring in rings:
                vertices.extend(ring)
            faces.extend([[base,base+2,base+1],[base,base+3,base+2]])
            for j in range(len(rings)-1):
                for k in range(4):
                    a=base+4*j+k;b=base+4*j+(k+1)%4
                    faces.extend([[a,b,b+4],[a,b+4,a+4]])
            a=base+4*(len(rings)-1)
            faces.extend([[a,a+1,a+2],[a,a+2,a+3]])
        # Dimensions are simulator estimates; the surveyed base XYZ remain intact.
        solid([[[*(q[:2]+n*w),q[2]+h] for w,h in
                [(-.055,.60),(.055,.60),(.055,.75),(-.055,.75)]] for q,n in zip(p,miter)])
        for s in np.linspace(0,station[-1],math.ceil(station[-1]/2)+1):
            j=min(len(length)-1,np.searchsorted(station,s,side='right')-1)
            q=p[j]+(p[j+1]-p[j])*(s-station[j])/length[j]
            solid([[[*(q[:2]+direction[j]*x+normals[j]*y),q[2]+h] for x,y in
                    [(-.04,-.04),(.04,-.04),(.04,.04),(-.04,.04)]] for h in (0,.60)])
        meshes.append(dict(name=f'1WALL_BARRIER_{i}',material='guardrail',vertices=vertices,
                           faces=faces,uv=[[0,0]]*len(vertices)))
    return meshes
