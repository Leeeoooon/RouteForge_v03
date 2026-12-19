import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from export_preflight import verify,MARKERS


def fixture():
    settings={'width':6}; stats={'vertices':3,'triangles':1}
    scene=dict(settings=settings,stats=stats,warnings=[],meshes=[dict(name='1ROAD',material='asphalt',vertices=[[0,0,0],[1,0,0],[0,1,0]],uv=[[0,0],[1,0],[0,1]],faces=[[0,1,2]])],markers=[dict(name=n,position=[0,0,0],heading=0) for n in sorted(MARKERS)])
    return {'project.json':json.dumps({'settings':settings}),'scene.json':json.dumps(scene),'quality.json':json.dumps({'stats':stats,'warnings':[]}),
        'track.obj':'mtllib track.mtl\no 1ROAD\nusemtl asphalt\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\ns 1\nf 1/1 2/2 3/3\n',
        'track.mtl':'newmtl asphalt\nmap_Kd texture/asphalt.png\n','texture/asphalt.png':'fixture',
        'build_blender.py':'','ATTRIBUTIONS.txt':'test','ac_template/models.ini':'[MODEL_0]\nFILE=sample.kn5\n',
        'ac_template/data/surfaces.ini':'','ac_template/ui/ui_track.json':'{}'}


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.path=Path(tmp.name)/'build.zip'

    def write(self,files):
        with zipfile.ZipFile(self.path,'w') as z:
            for n,v in files.items():z.writestr('sample/'+n,v)

    def test_valid(self):
        self.write(fixture());r=verify(self.path);self.assertEqual(r['triangles'],1);self.assertFalse(r['game_validated']);self.assertFalse(r['kn5_present'])

    def test_geometry_changed(self):
        f=fixture();f['track.obj']=f['track.obj'].replace('v 1 0 0','v 2 0 0');self.write(f)
        with self.assertRaisesRegex(ValueError,'geometry'):verify(self.path)

    def test_missing_texture(self):
        f=fixture();del f['texture/asphalt.png'];self.write(f)
        with self.assertRaisesRegex(ValueError,'texture'):verify(self.path)

    def test_wrong_quality(self):
        f=fixture();f['quality.json']='{"stats":{},"warnings":[]}';self.write(f)
        with self.assertRaisesRegex(ValueError,'metadata'):verify(self.path)

    def test_wrong_kn5(self):
        f=fixture();f['ac_template/models.ini']='[MODEL_0]\nFILE=wrong.kn5\n';self.write(f)
        with self.assertRaisesRegex(ValueError,'KN5 target'):verify(self.path)

    def test_path(self):
        f=fixture();f['../bad']='test';self.write(f)
        with self.assertRaisesRegex(ValueError,'Unsafe'):verify(self.path)

if __name__=='__main__':unittest.main()
