"""Build a diagnostic single-pit track and compare settled wheel loads to its road."""
import argparse
import configparser
import csv
import io
import json
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np
from dev.check_ac_package import check, road_height


def marker(profile, station, road):
    with profile.open(encoding='utf-8-sig', newline='') as stream:
        values=list(csv.DictReader(stream))
    chain=np.array([float(v['distance_m']) for v in values])
    xyz=np.array([[float(v['x_m']),float(v['z_m']),-float(v['y_m'])] for v in values])
    if not (len(chain)>=2 and np.isfinite(xyz).all() and np.all(np.diff(chain)>0)
            and chain[0]<=station<=chain[-1]):
        raise ValueError('Profil ou abscisse incompatible.')
    i=min(len(chain)-2,chain.searchsorted(station,side='right')-1)
    fraction=(station-chain[i])/(chain[i+1]-chain[i])
    pos=xyz[i]+fraction*(xyz[i+1]-xyz[i])
    front=xyz[i+1]-xyz[i]
    front[1]=0
    if np.linalg.norm(front)<1e-6:
        raise ValueError('Direction de route indéfinie.')
    front/=np.linalg.norm(front)
    floor=road_height(road,pos)
    if abs(pos[1]-floor)>0.25:
        raise ValueError('Profil incompatible avec le KN5.')
    pos[1]=floor+.5
    matrix=np.eye(4)
    matrix[2,:3]=front
    matrix[0,:3]=np.cross(matrix[1,:3],front)
    matrix[3,:3]=pos
    return matrix


def build(archive,profile,station,codec,destination):
    check(archive,codec,stage=True)
    name=destination.stem
    if not name.startswith('rf_probe_') or not name.isascii() or not name.replace('_','').isalnum() or len(name)>32:
        raise ValueError('Identifiant de sonde rf_probe_ requis (32 caractères au maximum).')
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp, zipfile.ZipFile(archive) as src:
        root,=[p[:-len('/models.ini')] for p in src.namelist() if p.endswith('/models.ini')]
        key=root+'/'+root+'.kn5'
        model=Path(temp)/'track.kn5'
        model.write_bytes(src.read(key))
        scene=codec.read(model)
        children=scene['root'].children
        road=np.concatenate([n.vertices['pos'][n.indices.reshape(-1,3)] for n in children
                            if n.cls==2 and n.name.lstrip('0123456789')!=n.name and
                            n.name.lstrip('0123456789').startswith('ROAD')]).astype(float)
        pose=marker(profile,station,road)
        pit,=[n for n in children if n.name=='AC_PIT_0']
        pit.matrix=pose.ravel()
        codec.write(model,[(k,data) for k,active,data in scene['textures'] if active],scene['materials'],scene['root'])
        again=codec.read(model)
        for before,after in zip(children,again['root'].children,strict=True):
            if codec.node_bytes(before)!=codec.node_bytes(after):
                raise ValueError(f'Nœud modifié à la réécriture : {before.name}')
        zip_path=Path(temp)/'probe.zip'
        with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as out:
            for entry in src.namelist():
                if entry==key:
                    out.write(model,name+'/'+name+'.kn5')
                elif entry==root+'/models.ini':
                    cfg=configparser.ConfigParser()
                    cfg.optionxform=str
                    cfg.read_string(src.read(entry).decode())
                    cfg['MODEL_0']['FILE']=name+'.kn5'
                    buf=io.StringIO()
                    cfg.write(buf,space_around_delimiters=False)
                    out.writestr(name+'/models.ini',buf.getvalue())
                elif entry.startswith(root+'/') and not entry.endswith('/'):
                    out.writestr(name+entry[len(root):],src.read(entry))
            out.writestr(name+'/probe.json',json.dumps(dict(station_m=station,pit_xyz=pose[3,:3].tolist(),
                                                            source=archive.name)))
        check(zip_path,codec,stage=True)
        os.link(zip_path,destination)


def settled(samples,pit):
    if not samples:
        return dict(observed=False,reason='Aucun échantillon LIVE.')
    # Discard loading and settling; demand a continuous, advancing final two seconds.
    last=samples[-1]['elapsed_s']
    samples=[s for s in samples if s['elapsed_s']>=last-2.25]
    t=np.array([s['elapsed_s'] for s in samples])
    if len(t)<5 or t[-1]-t[0]<2 or np.any(np.diff(t)<=0) or np.any(np.diff(t)>.5):
        return dict(observed=False,reason='Fenêtre temporelle insuffisante.')
    if any(b['packet']==a['packet'] for a,b in zip(samples,samples[1:])):
        return dict(observed=False,reason='Télémétrie figée.')
    p=np.asarray([s['world_xyz'] for s in samples])
    loads=np.asarray([s['wheel_load_n'] for s in samples])
    speeds=np.asarray([s['speed_kmh'] for s in samples])
    if not all(np.isfinite(v).all() for v in (p,loads,speeds)):
        raise ValueError('Télémétrie non finie.')
    lateral=np.linalg.norm((p-pit)[:,[0,2]],axis=1)
    above=p[:,1]-pit[1]+.5
    return dict(observed=bool(np.all(loads>0) and max(lateral)<2 and min(above)>0 and max(above)<2 and
                              max(speeds)<1),samples=len(t),min_wheel_n=float(loads.min()),
                max_horizontal_offset_m=float(lateral.max()),min_height_above_spawn_road_m=float(above.min()),
                max_height_above_spawn_road_m=float(above.max()),max_speed_kmh=float(speeds.max()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    cmd=p.add_subparsers(dest='command',required=True)
    make=cmd.add_parser('build')
    for k in ('archive','profile','destination','codec'):
        make.add_argument(k,type=Path)
    make.add_argument('--station',required=True,type=float)
    measure=cmd.add_parser('measure')
    measure.add_argument('archive',type=Path)
    measure.add_argument('capture',type=Path)
    a=p.parse_args()
    if a.command=='build':
        import sys
        sys.path.insert(0,str(a.codec.resolve().parent))
        import kn5
        build(a.archive,a.profile,a.station,kn5,a.destination)
    else:
        with zipfile.ZipFile(a.archive) as z:
            meta=json.loads(z.read(a.archive.stem+'/probe.json'))
        run=json.loads((a.capture/'session.json').read_text('utf-8-sig'))
        if run['track']!=a.archive.stem:
            raise ValueError('Capture et sonde incompatibles.')
        obs=[json.loads(line) for line in (a.capture/'telemetry.jsonl').read_text().splitlines()]
        result=settled(obs,meta['pit_xyz'])
        print(json.dumps(dict(station_m=meta['station_m'],**result)))
        raise SystemExit(0 if result['observed'] else 2)

