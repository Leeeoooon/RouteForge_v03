import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

from dev.check_ac_package import check
from dev.practice_contact import marker, settled


class ContactTests(unittest.TestCase):
    def test_ac_rejects_casefolded_model_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            with zipfile.ZipFile(p,'w') as archive:
                archive.writestr('abc/models.ini','[MODEL_0]\nfile=abc.kn5\n')
            with self.assertRaisesRegex(ValueError,'FILE majuscule'):
                check(p,None)

    def test_spawn_uses_collision_height_and_curve_direction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profile.csv'
            p.write_text('distance_m,x_m,y_m,z_m\n0,0,0,0\n10,0,10,1\n')
            road=np.array([[[-1,0,0],[1,0,0],[0,1,-10]]])
            pose=marker(p,5,road)
            np.testing.assert_allclose(pose[3,:3],[0,1,-5])
            np.testing.assert_allclose(pose[2,:3],[0,0,-1])
            with self.assertRaises(ValueError):
                marker(p,15,road)

    def test_contact_needs_fresh_position_and_four_loaded_wheels(self):
        pit=np.array([0,.5,0])
        obs=[dict(elapsed_s=i*.2,packet=i,world_xyz=[0,.6,0],wheel_load_n=[2000]*4,speed_kmh=.03)
             for i in range(13)]
        self.assertTrue(settled(obs,pit)['observed'])
        obs[-1]['wheel_load_n'][0]=0
        self.assertFalse(settled(obs,pit)['observed'])
        self.assertFalse(settled(obs[:2],pit)['observed'])
        self.assertFalse(settled(obs,[50,.5,0])['observed'])


    def test_crc_of_ancillary_file_checked_before_codec(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            with zipfile.ZipFile(p,'w',zipfile.ZIP_STORED) as archive:
                archive.writestr('abc/models.ini','[MODEL_0]\nFILE=abc.kn5\nPOSITION=0,0,0\nROTATION=0,0,0')
                archive.writestr('abc/abc.kn5',b'fixture')
                archive.writestr('abc/data/surfaces.ini','[SURFACE_0]\nKEY=ROAD\nFRICTION=1')
                archive.writestr('abc/ATTRIBUTIONS.txt',b'unique fixture text')
            p.write_bytes(p.read_bytes().replace(b'unique fixture text',b'unique fixture typo'))
            with self.assertRaises(zipfile.BadZipFile):
                check(p,None)

    def test_wheel_paths_detect_one_sided_hole(self):
        from dev.check_ac_package import road_height
        from dev.wheel_support import audit
        with tempfile.TemporaryDirectory() as d:
            profile=Path(d)/'profile.csv'
            profile.write_text('distance_m,x_m,y_m,z_m\n0,0,0,0\n10,10,0,0\n')
            # Only the left half of an eastbound road has a collision surface.
            road=np.array([[[0,0,0],[10,0,0],[0,0,-2]],[[10,0,0],[10,0,-2],[0,0,-2]]],float)
            paths=audit(road,profile,road_height)['paths']
            self.assertEqual(paths['left']['unsupported'],0)
            self.assertEqual(paths['right']['first_ranges_m'],[[0.,10.]])
