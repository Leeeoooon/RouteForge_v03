import unittest
import numpy as np
from types import SimpleNamespace
import xml.etree.ElementTree as ET
from dev.osm_guardrails import candidates
from dev.build_kn5 import parts
from cliff_probe import project

class IterationTests(unittest.TestCase):
    def test_return_projection_tie_preserves_first_segment(self):
        road=np.array([[0,0,10],[5,0,20],[0,0,30]],dtype=float)
        self.assertTrue(np.allclose(project(np.array([[2,1,0]]),road),[[2,1,14,1]]))

    def test_barrier_with_missing_node_is_not_joined(self):
        doc=ET.fromstring('<osm><node id="a" lon="6" lat="46.00004"/><node id="b" lon="6.0001" lat="46.00004"/><way id="1"><nd ref="a"/><nd ref="missing"/><nd ref="b"/><tag k="barrier" v="guard_rail"/></way></osm>')
        proj={'route':{'geo':[[6,46],[6.0001,46]]}}
        self.assertEqual(candidates(proj,doc)['candidates'],[])
        doc.find('way').remove(doc.find("way/nd[@ref='missing']"))
        self.assertTrue(candidates(proj,doc)['candidates'][0]['runs'])

    def test_lod_never_applied_to_physics(self):
        class Codec:
            VERTEX=np.dtype([('pos','f4',3),('normal','f4',3),('uv','f4',2),('tangent','f4',3)])
            @staticmethod
            def Node(*args,**kw):
                return SimpleNamespace(**kw)
        m=dict(name='1ROAD',material='asphalt',vertices=[[0,0,0],[1,0,0],[0,1,0]],uv=[[0,0],[1,0],[0,1]],faces=[[0,1,2]])
        original,=parts(Codec,m,0)
        checked,=parts(Codec,m,0,300)
        self.assertEqual(checked.lod_out,0)
        np.testing.assert_array_equal(original.vertices,checked.vertices)
        self.assertGreater(next(parts(Codec,dict(m,name='TREES',material='foliage'),0,300)).lod_out,300)

        trees=dict(m,name='TREES',material='foliage',vertices=[[0,0,0],[1,0,0],[0,1,2],[4,0,0],[5,0,0],[4,1,2]],
                   uv=m['uv']*2,faces=[[0,1,2],[3,4,5]])
        near,far=parts(Codec,trees,0,300)
        self.assertEqual(near.lod_out,far.lod_in)
        self.assertGreater(far.lod_out,far.lod_in)
        self.assertEqual((len(near.indices),len(far.indices)),(6,3))

        paint=dict(trees,name='CENTRELINE_ESTIMATED',material='paint')
        paint_node,=parts(Codec,paint,0,300,120)
        self.assertGreater(paint_node.lod_out,120)
        self.assertEqual(len(paint_node.indices),6)
        protected,=parts(Codec,m,0,300,120)
        self.assertEqual(protected.lod_out,0)
        np.testing.assert_array_equal(original.indices,protected.indices)
