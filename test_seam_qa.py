import copy
import unittest
from seam_qa import plan,conform


def mesh(name,v,f):return dict(name=name,vertices=v,uv=[p[:2] for p in v],faces=f)


def fixture(gap=0):
    return [mesh('1GRASS_LEFT',[[0,0,0],[4,0,4],[0,-2,0]],[[0,2,1]]),
            mesh('1GRASS_TERRAIN',[[0,0,0],[2,0,2+gap],[4,0,4],[2,2,2]],[[0,1,3],[1,2,3]])]


def signed_area(m):
    total=0
    for f in m['faces']:
        a,b,c=[m['vertices'][i] for i in f]
        total+=((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
    return total


class SeamTests(unittest.TestCase):
    def test_t_junction_repaired(self):
        m=fixture();old=copy.deepcopy(m)
        r,_=plan(m);self.assertEqual(r['t_junction_edges'],1)
        result,report=conform(m)
        self.assertEqual(m,old);self.assertEqual(report['after']['t_junction_edges'],0)
        self.assertIn([2,0,2],result[0]['vertices'])
        self.assertAlmostEqual(signed_area(result[0]),signed_area(m[0]))
        for v,uv in zip(result[0]['vertices'],result[0]['uv']):
            self.assertEqual(v[:2],uv);self.assertAlmostEqual(v[2],v[0])

    def test_height_mismatch_refused(self):
        r,_=plan(fixture(.5));self.assertGreater(r['height_mismatch_pairs'],0)
        self.assertAlmostEqual(r['max_height_mismatch_m'],.5)
        with self.assertRaises(ValueError):conform(fixture(.5))

    def test_no_touch(self):
        m=fixture();m[1]['vertices']=[[x,y+5,z] for x,y,z in m[1]['vertices']]
        r,_=plan(m);self.assertEqual(r['t_junction_edges'],0)
        self.assertEqual(conform(m)[0],m)

    def test_sceneries_not_ground(self):
        m=fixture();m[1]['name']='1ROCK'
        self.assertEqual(plan(m)[0]['t_junction_edges'],0)

    def test_budget(self):
        self.assertFalse(plan(fixture(),pair_budget=1)[0]['complete'])

    def test_shared_equal_boundary(self):
        m=[mesh('1ROAD',[[0,0,0],[2,0,0],[0,-1,0]],[[0,2,1]]),
           mesh('1GRASS_LEFT',[[0,0,0],[2,0,0],[0,1,0]],[[0,1,2]])]
        self.assertEqual(plan(m)[0]['split_vertices'],0)
        self.assertEqual(conform(m)[0],m)

    def test_nonmanifold(self):
        m=fixture();m[0]['faces']*=3
        self.assertGreater(plan(m)[0]['nonmanifold_index_edges'],0)
        with self.assertRaises(ValueError):conform(m)

    def test_invalid_face(self):
        m=fixture();m[0]['faces']=[[0,1,99]]
        with self.assertRaises(ValueError):plan(m)

if __name__=='__main__':unittest.main()
