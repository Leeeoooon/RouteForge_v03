import unittest

try:
    from dev.carroz_reference import section
except ImportError:
    section = None


@unittest.skipUnless(section, 'Dépendances terrain facultatives')
class RoadReferenceTests(unittest.TestCase):
    def setUp(self):
        self.features = [dict(properties=dict(cpx_numero='D6',etat_de_l_objet='En service'),
                              geometry=dict(type='LineString',coordinates=[[0,0,20],[10,0,22],[10,10,24]]))]

    def test_clips_in_3d_and_preserves_corner_in_both_directions(self):
        xy = [[2,.1],[10,0],[10,6]]
        expected = [(2,0,20.4),(10,0,22),(10,6,23.2)]
        self.assertEqual(section(self.features,xy),expected)
        self.assertEqual(section(self.features,xy[::-1]),expected[::-1])

    def test_rejects_other_route_or_missing_z(self):
        with self.assertRaises(ValueError):
            section(self.features,[[0,0],[20,20]])
        self.features[0]['geometry']['coordinates'] = [[0,0],[1,1]]
        with self.assertRaises(ValueError):
            section(self.features,[[0,0],[1,1]])
