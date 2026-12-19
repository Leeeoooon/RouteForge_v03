import json
import math
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

import engine
import scenery

try:
    import shapely
except ImportError:
    shapely = None


@unittest.skipUnless(shapely, 'Shapely facultatif')
class SceneryTests(unittest.TestCase):
    def test_building_and_forest_remain_outside_the_road(self):
        scale = math.pi*engine.R/180
        def feature(bounds,nature,height):
            x0,y0,x1,y1=bounds
            xy=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
            ring=[[6+x/(scale*math.cos(math.radians(46))),46+y/scale] for x,y in xy]
            return dict(geometry=dict(type='Polygon',coordinates=[ring]),height=height,nature=nature)
        route=dict(points=[[0,0,0],[100,0,0]],geo=[[6,46],[6.0013,46]],altitudes=[500,500])
        rows=[[[x,-4,0],[x,4,0]] for x in (0,100)]
        class Sampler:
            def __call__(self,x,y):
                return 0
        with tempfile.TemporaryDirectory() as d:
            sampler=Sampler()
            sampler.ds=SimpleNamespace(name=str(Path(d)/'terrain.tif'))
            data=dict(batiment=[feature((5,8,12,16),'Indifférenciée',9)],
                      zone_de_vegetation=[feature((1,-30,99,30),'Forêt fermée mixte',None)])
            Path(d,'terrain.bdtopo.json').write_text(json.dumps(data),encoding='utf-8')
            house,trees=scenery.meshes(route,rows,sampler,{'terrain_width':30})
        self.assertEqual(len(house['faces']),10)
        self.assertEqual(max(v[2] for v in house['vertices']),9)
        self.assertTrue(trees['faces'])
        self.assertTrue(all(abs(v[1])>=4 for v in trees['vertices']))
