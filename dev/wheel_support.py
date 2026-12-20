"""Sample the KN5 collision road under two nominal wheel paths, in AC coordinates."""
import csv
import math
import numpy as np


def audit(road,profile,height_at,step=.5,half_track=.8):
    from shapely import STRtree,box,points
    if not (.1<=step<=5 and .3<=half_track<=1.5):
        raise ValueError('Pas ou demi-voie non pris en charge.')
    with profile.open(encoding='utf-8-sig',newline='') as stream:
        values=list(csv.DictReader(stream))
    chain=np.asarray([float(r['distance_m']) for r in values])
    line=np.asarray([[float(r['x_m']),float(r['z_m']),-float(r['y_m'])] for r in values])
    if len(line)<2 or not np.isfinite(line).all() or not np.all(np.diff(chain)>0):
        raise ValueError('Profil invalide.')
    n=math.ceil((chain[-1]-chain[0])/step)
    if n>200_000:
        raise ValueError('Fractionner le parcours pour le contrôle des roues.')
    stations=np.linspace(chain[0],chain[-1],n+1)
    centers=np.column_stack([np.interp(stations,chain,line[:,i]) for i in range(3)])
    tangent=np.gradient(centers[:,[0,2]],axis=0)
    lengths=np.linalg.norm(tangent,axis=1)
    if min(lengths)<1e-8:
        raise ValueError('Direction de chaussée indéfinie.')
    side=tangent[:,::-1]*[1,-1]/lengths[:,None]
    low=road.min(axis=1)
    high=road.max(axis=1)
    tree=STRtree(box(low[:,0]-1e-6,low[:,2]-1e-6,high[:,0]+1e-6,high[:,2]+1e-6))
    result={}
    for label,sign in [('left',1),('right',-1)]:
        path=centers.copy()
        path[:,[0,2]]+=side*half_track*sign
        heights=np.full(len(path),np.nan)
        for start in range(0,len(path),2048):
            part=path[start:start+2048]
            row,tri=tree.query(points(part[:,[0,2]]))
            order=np.argsort(row,kind='stable')
            for group in np.split(order,np.flatnonzero(np.diff(row[order]))+1):
                if not len(group):
                    continue
                j=row[group[0]]
                try:
                    heights[start+j]=height_at(road[tri[group]],part[j])
                except ValueError:
                    continue
        delta=heights-centers[:,1]
        supported=np.isfinite(delta)&(abs(delta)<1)
        slope_pairs=supported[1:]&supported[:-1]
        missing=np.flatnonzero(~supported)
        breaks=np.split(missing,np.flatnonzero(np.diff(missing)!=1)+1) if len(missing) else []
        result[label]=dict(samples=len(stations),unsupported=len(missing),unsupported_ranges=len(breaks),
            first_ranges_m=[[float(stations[v[0]]),float(stations[v[-1]])] for v in breaks[:12]],
            max_abs_profile_difference_m=float(abs(delta[supported]).max()) if supported.any() else None,
            max_adjacent_height_change_m=float(abs(np.diff(heights)[slope_pairs]).max()) if slope_pairs.any() else None)
    return dict(actual_step_m=float(stations[1]-stations[0]),nominal_half_track_m=half_track,
                profile_height_tolerance_m=1.,paths=result)

