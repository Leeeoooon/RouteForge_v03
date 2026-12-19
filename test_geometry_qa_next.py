import unittest
from dev.scene_metrics import measure
from dev.guardrail_candidates import screen

class GeometryQA(unittest.TestCase):
    def test_metrics(self):
        mesh=dict(name='1ROAD',vertices=[[0,0,0],[1,0,0],[0,1,0]],faces=[[0,1,2]])
        result=measure(dict(meshes=[mesh]))
        self.assertEqual(result['triangles'],1)
        self.assertEqual(result['visual_candidate_triangles'],0)
        self.assertEqual(result['meshes'][0]['area_m2'],0.5)
    def test_invalid_face(self):
        with self.assertRaises(ValueError):
            measure(dict(meshes=[dict(name='road',vertices=[[0,0,0]],faces=[[0,1,2]])]))
    def test_barrier(self):
        result=screen(dict(axis=[[0,0],[20,0]],barriers=[dict(id='a',points=[[2,4],[8,4]]),dict(id='b',points=[[2,30],[8,30]])]))
        self.assertEqual(len(result['candidates'][0]['runs']),1)
        self.assertEqual(result['candidates'][0]['runs'][0][0]['side'],'left')
        self.assertEqual(result['candidates'][1]['runs'],[])
        self.assertFalse(result['geometry_generated'])
