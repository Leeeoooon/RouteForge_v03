import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from mesh_audit import audit, load_scene

try:
    import shapely
except ImportError:
    shapely = None


def mesh(vertices, faces, name='road'):
    return dict(vertices=vertices, faces=faces, name=name)


@unittest.skipUnless(shapely, 'Installer les dépendances terrain')
class MeshAuditTests(unittest.TestCase):
    def test_shared_edge_not_overlap(self):
        m = mesh([[0,0,0],[1,0,0],[1,1,0],[0,1,0]], [[0,1,2],[0,2,3]])
        r = audit({'meshes':[m]})
        self.assertTrue(r['complete'])
        self.assertEqual(r['overlap_pairs'], 0)
        self.assertEqual(r['reversed_xy'], 0)

    def test_global_overlap_and_vertical_separation(self):
        a = mesh([[0,0,0],[2,0,0],[0,2,0]], [[0,1,2]])
        b = mesh([[0,0,10],[2,0,10],[0,2,10]], [[0,1,2]], 'bridge')
        r = audit({'meshes':[a,b]})
        self.assertEqual(r['overlap_pairs'], 1)
        self.assertAlmostEqual(r['examples'][0]['area_m2'], 2)

    def test_invalid_degenerate_reversed(self):
        m = mesh([[0,0,0],[1,0,0],[0,1,0]], [[0,2,1],[0,0,1],[0,1,9]])
        r = audit({'meshes':[m]})
        self.assertEqual((r['invalid_faces'],r['degenerate_xy'],r['reversed_xy']), (1,1,1))

    def test_budget_not_silent(self):
        m = mesh([[0,0,0],[1,0,0],[0,1,0]], [[0,1,2]]*3)
        r = audit({'meshes':[m]}, pair_budget=1)
        self.assertFalse(r['complete'])
        self.assertEqual(r['tested_pairs'], 1)

    def test_disjoint_meshes(self):
        a = mesh([[0,0,0],[1,0,0],[0,1,0]], [[0,1,2]])
        b = mesh([[5,0,0],[6,0,0],[5,1,0]], [[0,1,2]])
        self.assertEqual(audit({'meshes':[a,b]})['overlap_pairs'],0)

    def test_duplicate_faces(self):
        m = mesh([[0,0,0],[1,0,0],[0,1,0]], [[0,1,2]]*2)
        self.assertEqual(audit({'meshes':[m]})['overlap_pairs'],1)

    def test_zip_reader(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'scene.zip'
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('track/scene.json',json.dumps({'meshes':[]}))
            self.assertEqual(load_scene(p),{'meshes':[]})
            with zipfile.ZipFile(p, 'a') as z:
                z.writestr('other/scene.json','{}')
            with self.assertRaises(ValueError):
                load_scene(p)


if __name__ == '__main__':
    unittest.main()
