import unittest
from markings import centerline

class MarkingTests(unittest.TestCase):
    def test_station_phase_and_width_across_rows(self):
        stations=[0,2,11,18]
        rows=[[[s,y,0] for y in (-4,-3,0,3,4)] for s in stations]
        mesh=centerline(rows,stations)
        area=0
        for f in mesh['faces']:
            a,b,c=[mesh['vertices'][i] for i in f]
            signed=((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))/2
            self.assertGreater(signed,0)
            area+=signed
        self.assertAlmostEqual(area,6*.12)
