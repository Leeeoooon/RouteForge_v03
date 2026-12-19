import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from mesh_audit import audit,ground_scene,main


class GroundTests(unittest.TestCase):
    def test_explicit_scope(self):
        road=dict(name='1ROAD',vertices=[[0,0,0],[1,0,0],[0,1,0]],faces=[[0,1,2]])
        wall=dict(name='ROCK',vertices=[[0,0,0],[1,0,0],[0,0,2]],faces=[[0,1,2]])
        scene={'meshes':[road,wall]}
        self.assertEqual(audit(scene)['degenerate_xy'],1)
        g,names=ground_scene(scene)
        self.assertEqual(names,['ROCK']);self.assertEqual(audit(g)['degenerate_xy'],0)
        self.assertEqual(len(scene['meshes']),2)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'scene.json';p.write_text(json.dumps(scene))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main([str(p),'--ground-only','--strict']),0)
            self.assertEqual(json.loads(out.getvalue())['excluded_meshes'],['ROCK'])

    def test_empty_ground_rejected(self):
        with self.assertRaises(ValueError):ground_scene({'meshes':[]})

if __name__=='__main__':unittest.main()
