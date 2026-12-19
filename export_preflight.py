"""Validate the portable RouteForge ZIP before Blender/ksEditor; no extraction.
This does not validate game physics, KN5 or real-world geometry.
"""
import argparse
import configparser
import json
import math
from pathlib import Path, PurePosixPath
import zipfile

MAX_TOTAL=250_000_000
MAX_FILE=100_000_000
MARKERS={'AC_START_0','AC_PIT_0','AC_HOTLAP_START_0','AC_TIME_0_L','AC_TIME_0_R','AC_TIME_1_L','AC_TIME_1_R'}


def same_float(p,q,tol=0.000006):
    return len(p)==len(q) and all(math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol for a,b in zip(p,q))


def verify(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(set(names))!=len(names) or not names:raise ValueError('Empty ZIP or duplicate entries')
        if sum(i.file_size for i in infos)>MAX_TOTAL or any(i.file_size>MAX_FILE for i in infos):raise ValueError('ZIP exceeds uncompressed size budget')
        for n in names:
            if '\\' in n or ':' in n or n.startswith('/') or '..' in PurePosixPath(n).parts:
                raise ValueError('Unsafe ZIP path')
        roots={n.split('/')[0] for n in names}
        if len(roots)!=1 or any('/' not in n for n in names):raise ValueError('Expected one project directory')
        root=roots.pop();files=set(names)
        required=('project.json','scene.json','quality.json','track.obj','track.mtl','build_blender.py',
                  'ATTRIBUTIONS.txt','ac_template/models.ini','ac_template/data/surfaces.ini','ac_template/ui/ui_track.json')
        if any(root+'/'+n not in files for n in required):raise ValueError('Missing required export member')
        if z.testzip() is not None:raise ValueError('ZIP CRC failure')
        def read(n):return z.read(root+'/'+n).decode('utf-8-sig')
        def data(n):return json.loads(read(n))
        scene,project,quality=data('scene.json'),data('project.json'),data('quality.json')
        if scene['settings']!=project['settings'] or scene['stats']!=quality['stats'] or scene['warnings']!=quality['warnings']:
            raise ValueError('Project/scene/quality metadata disagree')
        meshes=scene['meshes'];materials=set();vertices=faces=0
        if len({m['name'] for m in meshes})!=len(meshes) or not any(m['name']=='1ROAD' for m in meshes):
            raise ValueError('Missing road or duplicate mesh names')
        # Validate OBJ against scene in its written order, not just totals.
        expected=[]
        offset=0
        for m in meshes:
            vs,uv,fs=m['vertices'],m['uv'],m['faces']
            if len(vs)!=len(uv):raise ValueError('UV count mismatch')
            materials.add(m['material']);expected.extend([('o',m['name']),('usemtl',m['material'])])
            for k,items,size in [('v',vs,3),('vt',uv,2)]:
                for p in items:
                    if len(p)!=size or not all(math.isfinite(v) for v in p):raise ValueError('Invalid vertex/UV')
                    expected.append((k,p))
            for f in fs:
                if len(f)!=3 or len(set(f))!=3 or any(type(i) is not int or not 0<=i<len(vs) for i in f):raise ValueError('Invalid triangle indices')
                expected.append(('f',' '.join(f'{offset+i+1}/{offset+i+1}' for i in f)))
            offset+=len(vs);vertices+=len(vs);faces+=len(fs)
        actual=[];mtllib=[]
        for line in read('track.obj').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):continue
            k,_,v=line.partition(' ')
            if k=='mtllib':mtllib.append(v.strip())
            elif k in ('v','vt'):actual.append((k,[float(x) for x in v.split()]))
            elif k in ('o','usemtl','f'):actual.append((k,v.strip()))
            elif k!='s':raise ValueError('Unexpected OBJ record '+k)
        if mtllib!=['track.mtl'] or len(expected)!=len(actual):raise ValueError('OBJ structure mismatch')
        for (k,a),(l,b) in zip(expected,actual):
            if k!=l or (not same_float(a,b) if k in ('v','vt') else a!=b):raise ValueError('OBJ geometry differs from scene')
        if scene['stats']['vertices']!=vertices or scene['stats']['triangles']!=faces:raise ValueError('Scene totals disagree')
        defined=set();textures=[]
        for line in read('track.mtl').splitlines():
            k,_,v=line.strip().partition(' ')
            if k=='newmtl':defined.add(v)
            elif k=='map_Kd':
                if root+'/'+v not in files:raise ValueError('Missing diffuse texture '+v)
                textures.append(v)
        if not materials<=defined:raise ValueError('Undefined material')
        markers=scene['markers'];marker_names={m['name'] for m in markers}
        if len(marker_names)!=len(markers) or not MARKERS<=marker_names:raise ValueError('Missing or duplicate required marker')
        if any(len(m['position'])!=3 or not all(math.isfinite(v) for v in m['position']) or not math.isfinite(m['heading']) for m in markers):raise ValueError('Invalid marker transform')
        cfg=configparser.ConfigParser();cfg.read_string(read('ac_template/models.ini'))
        if cfg.get('MODEL_0','FILE',fallback='')!=root+'.kn5':raise ValueError('KN5 target does not match project identifier')
        return dict(status='portable_export_checked',project=root,meshes=len(meshes),vertices=vertices,triangles=faces,
                    markers=len(markers),materials=sorted(materials),textures=len(set(textures)),zip_bytes=Path(path).stat().st_size,
                    kn5_present=root+'/ac_template/'+root+'.kn5' in files,game_validated=False,
                    note='ZIP, metadata, OBJ, UV, textures references and markers checked; no visual/physics/KN5 validation.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('zip',type=Path);a=p.parse_args()
    print(json.dumps(verify(a.zip),indent=2,allow_nan=False))

if __name__=='__main__':main()
