"""Align overlapping metric XYZS survey windows. S is common route chainage in metres."""
import argparse
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from dev.lidar_icp import register


class Pass:
    def __init__(self, path_or_array):
        self.data=np.load(path_or_array,mmap_mode='r') if isinstance(path_or_array,Path) else np.asarray(path_or_array)
        if self.data.ndim!=2 or self.data.shape[1]!=4 or not len(self.data):
            raise ValueError('Passage XYZS requis.')
        stations=self.data[:,3]
        if not np.isfinite(stations).all():
            raise ValueError('Abscisse non finie.')
        self.order=np.argsort(stations,kind='stable')
        self.stations=stations[self.order]

    def window(self,lo,hi):
        a,b=self.stations.searchsorted(lo),self.stations.searchsorted(hi,side='right')
        if b-a>2_000_000:
            raise ValueError('Réduire la largeur des tuiles.')
        return self.data[self.order[a:b],:3]


def transform(points,tile):
    return points@np.asarray(tile['rotation_row_vector'])+tile['translation_m']


def correct(block,tiles):
    xyz=block[:,:3]
    result=xyz.copy().astype(float)
    station=block[:,3]
    for i,tile in enumerate(tiles):
        lo,hi=tile['bounds_m']
        mask=(station>=lo)&(station<=hi)
        aligned=transform(xyz[mask],tile)
        if i:
            # Smoothstep blends displacements only where both fits have support.
            prev_end=tiles[i-1]['bounds_m'][1]
            t=np.clip((station[mask]-lo)/(prev_end-lo),0,1)
            w=(t*t*(3-2*t))[:,None]
            aligned=result[mask]+w*(aligned-result[mask])
        result[mask]=aligned
    return result


def estimate(source,target,checks,width,overlap,voxel,gate,tolerance,min_fraction):
    if not (all(math.isfinite(x) for x in (width,overlap,voxel,gate,tolerance,min_fraction))
            and 0<2*overlap<width and tolerance>0 and 0<min_fraction<=1):
        raise ValueError('Recouvrement, tolérance ou fraction invalide.')
    cs,ct=(np.asarray(checks[k],float) for k in ('source','target'))
    if cs.ndim!=2 or cs.shape[1]!=4 or cs.shape!=ct.shape or not np.isfinite([cs,ct]).all():
        raise ValueError('Contrôles XYZS homologues requis.')
    if not np.allclose(cs[:,3],ct[:,3],rtol=0,atol=.001):
        raise ValueError('Abscisses des contrôles incompatibles.')
    start=max(source.stations[0],target.stations[0])
    stop=min(source.stations[-1],target.stations[-1])
    if stop<=start:
        raise ValueError('Aucune étendue commune.')
    tiles=[]
    lo=start
    while lo<stop:
        hi=min(lo+width,stop)
        control=(cs[:,3]>=lo)&(cs[:,3]<=hi)
        xyz=source.window(lo,hi)
        reference=target.window(lo,hi)
        # Exclude every global check neighbourhood, including adjacent tiles and hairpins.
        for_test=~control
        if for_test.any():
            xyz=xyz[cKDTree(cs[for_test,:3]).query(xyz,distance_upper_bound=gate)[0]>=gate]
            reference=reference[cKDTree(ct[for_test,:3]).query(reference,distance_upper_bound=gate)[0]>=gate]
        tile=register(xyz,reference,cs[control,:3],ct[control,:3],voxel,gate)
        control_station=cs[control,3]
        tile['control_station_span_m']=float(np.ptp(control_station))
        tile['largest_unchecked_interval_m']=float(np.diff(np.r_[lo,np.sort(control_station),hi]).max())
        tile['bounds_m']=[float(lo),float(hi)]
        if (not tile['converged'] or tile['retained_source_fraction']<min_fraction or
                tile['holdout']['max_m']>tolerance):
            raise ValueError(f'Tuile {lo:.1f}–{hi:.1f} rejetée : contrôles, convergence ou recouvrement.')
        if tiles:
            seam=source.window(lo,tiles[-1]['bounds_m'][1])
            if len(seam)<6:
                raise ValueError('Raccord sans support suffisant.')
            delta=np.linalg.norm(transform(seam,tile)-transform(seam,tiles[-1]),axis=1)
            tile['seam_max_m']=float(delta.max())
            if tile['seam_max_m']>tolerance:
                raise ValueError(f'Raccord rejeté à {lo:.1f} m.')
        tiles.append(tile)
        if hi==stop:
            break
        lo=hi-overlap
    valid=(cs[:,3]>=start)&(cs[:,3]<=stop)
    residual=correct(cs[valid],tiles)-ct[valid,:3]
    dist=np.linalg.norm(residual,axis=1)
    if dist.max()>tolerance:
        raise ValueError('Contrôle indépendant du raccord rejeté.')
    before=np.linalg.norm(cs[valid,:3]-ct[valid,:3],axis=1)
    return dict(holdout_before_rmse_m=float(np.sqrt(np.mean(before**2))),
                holdout_horizontal_rmse_m=float(np.sqrt(np.mean(np.sum(residual[:,:2]**2,axis=1)))),
                holdout_p95_m=float(np.percentile(dist,95)),mean_bias_xyz_m=residual.mean(axis=0).tolist(),
                tiles=tiles,bounds_m=[float(start),float(stop)],checks=int(valid.sum()),
                holdout_rmse_m=float(np.sqrt(np.mean(dist**2))),holdout_max_m=float(dist.max()),
                vertical_rmse_m=float(np.sqrt(np.mean(residual[:,2]**2))),
                tolerance_m=tolerance,min_fraction=min_fraction,gate_m=gate)


def fused_tiles(stage,source,reference,corrected,support,width):
    """Emit measured reference and supported estimated source with original row identifiers."""
    folder=stage/'fused'
    folder.mkdir()
    dtype=np.dtype([('xyzs','<f8',4),('input_row','<i8'),('pass_id','u1')])
    manifest=dict(passes={'0':'reference measurement','1':'source transformed by estimated alignment'},
                  station_bin_m=width,chunks=[],reference_points=0,aligned_source_points=0)
    for pass_id,survey,coords in ((0,reference,reference.data),(1,source,corrected)):
        first=0
        while first<len(survey.order):
            station=float(survey.stations[first])
            bin_id=math.floor(station/width)
            end=int(survey.stations.searchsorted((bin_id+1)*width))
            if end<=first:
                raise ValueError('Abscisse de fusion hors précision numérique.')
            for offset in range(first,end,100_000):
                ids=survey.order[offset:min(offset+100_000,end)]
                if pass_id:
                    ids=ids[support[ids]]
                if not len(ids):
                    continue
                rows=np.empty(len(ids),dtype=dtype)
                rows['xyzs']=coords[ids]
                if not np.isfinite(rows['xyzs']).all():
                    raise ValueError('Mesure de fusion non finie.')
                rows['pass_id']=pass_id
                rows['input_row']=ids
                filename=f'{len(manifest["chunks"]):06d}.npy'
                np.save(folder/filename,rows,allow_pickle=False)
                manifest['chunks'].append(dict(file=filename,station_bin=bin_id,count=len(ids),pass_id=pass_id))
                key='aligned_source_points' if pass_id else 'reference_points'
                manifest[key]+=len(ids)
            first=end
    (folder/'index.json').write_text(json.dumps(manifest),encoding='utf8')


def write_pass(source,target,report,folder,fusion_width=None):
    """Emit the corrected source with a per-point mask of actual reference support."""
    if fusion_width is not None and not (math.isfinite(fusion_width) and fusion_width>0):
        raise ValueError('Largeur de fusion invalide.')
    folder=Path(folder)
    folder.mkdir()
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage=Path(tmp)/'aligned'
        stage.mkdir()
        dst=np.lib.format.open_memmap(stage/'source_corrected.npy',mode='w+',dtype='float64',shape=source.data.shape)
        supported=None
        try:
            supported=np.lib.format.open_memmap(stage/'reference_support.npy',mode='w+',dtype=bool,shape=(len(dst),))
            for start in range(0,len(dst),100_000):
                block=source.data[start:start+100_000]
                if not np.isfinite(block).all():
                    raise ValueError('Mesure non finie.')
                dst[start:start+len(block)]=block
            for i,tile in enumerate(report['tiles']):
                lo,hi=tile['bounds_m']
                # Each station has one writer. Include both neighbouring fits when blending.
                end=report['tiles'][i+1]['bounds_m'][0] if i+1<len(report['tiles']) else hi
                first=source.stations.searchsorted(lo)
                last=source.stations.searchsorted(end,side='right' if i+1==len(report['tiles']) else 'left')
                tree=cKDTree(target.window(lo,hi))
                for start in range(first,last,100_000):
                    ids=source.order[start:min(start+100_000,last)]
                    corrected=correct(source.data[ids],report['tiles'][max(0,i-1):i+1])
                    distances=tree.query(corrected,distance_upper_bound=report['gate_m'])[0]
                    use=np.isfinite(distances)
                    dst[ids[use],:3]=corrected[use]
                    supported[ids[use]]=True
            if fusion_width is not None:
                fused_tiles(stage,source,target,dst,supported,fusion_width)
            stats=dict(report,points=len(dst),supported_points=int(supported.sum()))
            (stage/'quality.json').write_text(json.dumps(stats,allow_nan=False),encoding='utf8')
        finally:
            del dst,supported
        stage.rename(folder/'aligned')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','reference','checks','out_dir'):
        p.add_argument(name,type=Path)
    p.add_argument('--width',type=float,default=80)
    p.add_argument('--overlap',type=float,default=20)
    p.add_argument('--voxel',type=float,default=.15)
    p.add_argument('--gate',type=float,default=.8)
    p.add_argument('--tolerance',type=float,required=True,help='Independent maximum error and seam tolerance (m)')
    p.add_argument('--min-fraction',type=float,default=.45)
    p.add_argument('--fusion-width',type=float,help='Écrire aussi les passages assemblés en intervalles de cette longueur (m)')
    a=p.parse_args()
    source=Pass(a.source)
    reference=Pass(a.reference)
    result=estimate(source,reference,json.loads(a.checks.read_bytes()),a.width,a.overlap,
                    a.voxel,a.gate,a.tolerance,a.min_fraction)
    result['input_files']={key:getattr(a,key).name for key in ('source','reference','checks')}
    write_pass(source,reference,result,a.out_dir,a.fusion_width)
