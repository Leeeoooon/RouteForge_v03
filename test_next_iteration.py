import tempfile
import unittest
from pathlib import Path
from dev.ac_discover import discover
from dev.ac_stage_check import inspect

class NextIterationTests(unittest.TestCase):
    def test_custom_steam(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            game=root/'steamapps/common/assettocorsa'
            game.mkdir(parents=True)
            (game/'acs.exe').touch()
            found=discover([root])
            self.assertTrue(any(str(game.resolve())==x['game'] and x['executables'] for x in found['candidates']))
            self.assertFalse(found['game_validated'])

    def test_stage(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'data').mkdir();(root/'ui').mkdir()
            (root/'models.ini').write_text('[MODEL_0]\nFILE=demo.kn5\n')
            (root/'demo.kn5').write_bytes(b'sc6969'+b'\x00'*32)
            (root/'data/surfaces.ini').write_text('[SURFACE_0]\nKEY=ROAD\n')
            (root/'ui/ui_track.json').write_text('{"name":"Demo"}')
            self.assertTrue(inspect(root)['ok'])
            self.assertFalse(inspect(root)['game_validated'])
            (root/'demo.kn5').write_bytes(b'bad')
            self.assertFalse(inspect(root)['ok'])
            (root/'models.ini').write_text('[MODEL_0]\nFILE=../demo.kn5\n')
            self.assertFalse(inspect(root)['ok'])

if __name__=='__main__':unittest.main()
