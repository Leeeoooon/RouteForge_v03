import io
import json
import unittest
import zipfile
import engine
from seam_qa import plan


class SeamIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.route={'points':[[0,0,0],[17,0,3],[30,0,4]],'altitudes':[100,103,104]}
        self.opts={'terrain_grid':True,'terrain_width':20,'terrain_step':5}
        self.sampler=lambda x,y: 10

    def test_opt_in_and_export_parity(self):
        old=engine.geometry(self.route,self.opts,self.sampler)
        opts=dict(self.opts,conform_seams=True)
        new=engine.geometry(self.route,opts,self.sampler)
        self.assertGreater(plan(old['meshes'])[0]['t_junction_edges'],0)
        self.assertEqual(new['stats']['seam_t_junction_edges_after'],0)
        self.assertEqual(plan(new['meshes'])[0]['height_mismatch_pairs'],0)
        self.assertGreater(new['stats']['triangles'],old['stats']['triangles'])
        self.assertEqual(new['points'],old['points'])
        self.assertEqual(new['markers'],old['markers'])
        self.assertFalse(any('retournés' in w for w in new['warnings']))
        with zipfile.ZipFile(io.BytesIO(engine.package(self.route,opts,'seam_test',self.sampler))) as z:
            self.assertEqual(json.loads(z.read('seam_test/scene.json')),new)
            self.assertEqual(json.loads(z.read('seam_test/quality.json'))['stats'],new['stats'])

    def test_default_unchanged(self):
        g=engine.geometry(self.route,self.opts,self.sampler)
        self.assertNotIn('seam_split_vertices',g['stats'])

if __name__=='__main__':unittest.main()
