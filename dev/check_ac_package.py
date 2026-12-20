"""Check the staged Practice archive with the Map2Lap KN5 reader, outside the game."""
import argparse
import configparser
import io
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

import numpy as np
from PIL import Image


def road_height(triangles, point):
    triangles=np.asarray(triangles,dtype=float)
    a=triangles[:,0]
    b,c=triangles[:,1]-a,triangles[:,2]-a
    x,z=point[0]-a[:,0],point[2]-a[:,2]
    det=b[:,0]*c[:,2]-b[:,2]*c[:,0]
    valid=np.abs(det)>1e-10
    u=np.divide(x*c[:,2]-z*c[:,0],det,out=np.zeros_like(det),where=valid)
    v=np.divide(b[:,0]*z-b[:,2]*x,det,out=np.zeros_like(det),where=valid)
    keep=valid&(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
    if not keep.any():
        raise ValueError('Marqueur hors du maillage physique ROAD.')
    heights=(a[:,1]+u*b[:,1]+v*c[:,1])[keep]
    return float(heights[np.argmin(abs(heights-point[1]))])


def check(path,codec,stage=False,profile=None):
    with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory() as d:
        if len(set(z.namelist()))!=len(z.infolist()):
            raise ValueError('Entrées ZIP ambiguës.')
        ini,=[p for p in z.namelist() if p.endswith('/models.ini')]
        prefix=ini[:-len('models.ini')]
        config=configparser.ConfigParser()
        config.optionxform=str
        config.read_string(z.read(ini).decode())
        if not config.has_option('MODEL_0','FILE'):
            raise ValueError('Clé AC FILE majuscule requise dans MODEL_0.')
        filename=config['MODEL_0']['FILE']
        if filename != Path(prefix).name+'.kn5':
            raise ValueError('Le dossier du circuit et le KN5 doivent porter le même nom.')
        if not all(config.has_option('MODEL_0',k) for k in ('POSITION','ROTATION')):
            raise ValueError('Clés AC POSITION et ROTATION majuscules requises.')
        local=Path(d)/'track.kn5'
        with z.open(prefix+filename) as compressed,local.open('wb') as output:
            shutil.copyfileobj(compressed,output,length=256*1024)
        model_bytes=local.stat().st_size
        surfaces=configparser.ConfigParser()
        surfaces.optionxform=str
        surfaces.read_string(z.read(prefix+'data/surfaces.ini').decode())
        keys={s['KEY'] for s in surfaces.values() if 'KEY' in s and s.getfloat('FRICTION')>0}
        checked={ini,prefix+filename,prefix+'data/surfaces.ini'}
        for entry in z.infolist():
            if entry.filename not in checked and not entry.is_dir():
                # zipfile verifies the CRC on EOF, including ancillary source files.
                with z.open(entry) as stream:
                    while stream.read(256*1024):
                        pass
        data=codec.read(local)
    if data['end']!=data['size']:
        raise ValueError('Longueur KN5 incohérente.')
    textures={name:raw for name,active,raw in data['textures'] if active}
    for material in data['materials']:
        if material.shader!='ksPerPixel':
            raise ValueError('Shader non pris en charge par ce contrôle.')
        for slot,_,tex in material.maps:
            with Image.open(io.BytesIO(textures[tex])) as img:
                if img.format!='DDS':
                    raise ValueError('Texture DDS attendue.')
                img.load()
    nodes={n.name:n for n in data['root'].children}
    physical=[n for n in nodes.values() if n.cls==2 and n.name[0].isdigit()]
    if any(not any(n.name.lstrip('0123456789').startswith(k) for k in keys) for n in physical):
        raise ValueError('Surface physique sans définition.')
    road=np.concatenate([n.vertices['pos'][n.indices.reshape(-1,3)] for n in physical if 'ROAD' in n.name]).astype(float)
    def position(name):
        return np.asarray(nodes[name].matrix).reshape(4,4)[3,:3]
    heights={}
    for name in ('AC_START_0','AC_PIT_0','AC_HOTLAP_START_0'):
        pos=position(name)
        heights[name]=round(pos[1]-road_height(road,pos),3)
        if not 0<heights[name]<1:
            raise ValueError(f'Hauteur de départ à contrôler : {name}')
    gates=['AC_TIME_0','AC_TIME_1']
    if stage:
        gates+=['AC_AB_START','AC_AB_FINISH']
    for gate in gates:
        left,right=position(gate+'_L'),position(gate+'_R')
        center=(left+right)/2
        road_height(road,center)
        if np.linalg.norm(left-right)<2:
            raise ValueError('Porte de chronométrage trop étroite.')
    result=dict(model_bytes=model_bytes,shaders=sorted({m.shader for m in data['materials']}),
                textures=len(textures),surfaces=sorted(keys),spawn_above_road_m=heights,gates=gates)
    if profile is not None:
        if __package__:
            from .wheel_support import audit
        else:
            from wheel_support import audit
        result['wheel_support']=audit(road,profile,road_height)
    return result


if __name__=='__main__':
    import sys
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('zip',type=Path)
    p.add_argument('--codec',type=Path,required=True)
    p.add_argument('--stage',action='store_true')
    p.add_argument('--profile',type=Path,help='Échantillonner le support des roues sur le profil exporté')
    a=p.parse_args()
    sys.path.insert(0,str(a.codec.resolve().parent))
    import kn5
    print(json.dumps(check(a.zip,kn5,a.stage,a.profile),ensure_ascii=False,indent=2))
