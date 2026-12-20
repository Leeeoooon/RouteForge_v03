import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import struct

from PIL import Image
from dev import practice_metrics as metrics
import engine


class CaptureTests(unittest.TestCase):
    def test_select_process_and_dominant_chain(self):
        with tempfile.TemporaryDirectory() as folder:
            csv=Path(folder)/'frames.csv'
            csv.write_text('ProcessID,SwapChainAddress,MsBetweenPresents\n2,A,10\n2,A,15\n2,B,33\n3,A,100\n')
            self.assertEqual(metrics.frames(csv,2)['fps'],80)
            self.assertIsNone(metrics.frames(csv,4))

    def test_sample_only_expected_live_track(self):
        static=bytearray(200)
        static[134:140]='abc'.encode('utf-16le')
        graphics=bytearray(264)
        struct.pack_into('<iii',graphics,0,9,2,0)
        struct.pack_into('<f',graphics,156,3.5)
        pages=dict(static=static,graphics=graphics,physics=bytes(248))
        with patch.object(metrics,'snapshot',side_effect=lambda name,size: pages[name]):
            self.assertIsNone(metrics.sample('other'))
            self.assertEqual(metrics.sample('abc')['distance_m'],3.5)
            struct.pack_into('<i',graphics,4,0)
            self.assertIsNone(metrics.sample('abc'))

    def test_pavement_aggregate_is_neutral_and_repeatable(self):
        original=engine.png((58,60,62),2)
        engine.png.cache_clear()
        self.assertEqual(original,engine.png((58,60,62),2))
        with Image.open(io.BytesIO(original)) as img:
            self.assertEqual(img.size,(128,128))
            self.assertTrue(all(g-r==2 and b-g==2 for r,g,b in zip(*[iter(img.tobytes())]*3)))


    def test_coverage_cannot_infer_traversal_from_endpoints(self):
        with tempfile.TemporaryDirectory() as d:
            profile=Path(d)/'profile.csv'
            profile.write_text('distance_m,x_m,y_m,z_m\n0,0,0,0\n100,0,100,2\n')
            samples=[dict(world_xyz=[0,0,0]),dict(world_xyz=[0,2,-100]),dict(world_xyz=[0,50,-40])]
            result=metrics.route_coverage(samples,profile)
            self.assertEqual((result['visited_bins'],result['total_bins'],result['outside_samples']),(2,10,1))

    def test_cliff_texture_preserves_surface_and_gaps(self):
        import numpy as np
        mesh=dict(vertices=[[0,0,0],[0,2,0],[0,0,2],[5,4,0],[6,4,0],[5,5,0]],
                  faces=[[0,1,2],[3,4,5]],uv=[[0,0]]*6)
        result=engine.cliff_texture_coordinates(mesh)
        np.testing.assert_array_equal(np.array(mesh['vertices'])[mesh['faces']],
                                      np.array(result['vertices'])[result['faces']])
        for tri in np.array(result['uv'])[result['faces']]:
            self.assertGreater(abs(np.linalg.det(tri[1:]-tri[0])),0)
        self.assertIs(engine.cliff_texture_coordinates(result),result)
