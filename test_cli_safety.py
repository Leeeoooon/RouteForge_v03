import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import cli


class CliSafetyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.source = self.folder/'route.json'
        self.original = json.dumps({'points': [[0,0,0],[10,0,1]],
                                    'altitudes': [800,801]})
        self.source.write_text(self.original, encoding='utf-8')

    def run_cli(self, output, *extra):
        with patch('sys.argv', ['cli.py', str(self.source), '-o', str(output), *extra]):
            cli.main()

    def test_project_not_overwritten(self):
        with self.assertRaises(SystemExit):
            self.run_cli(self.source)
        self.assertEqual(self.source.read_text(encoding='utf-8'), self.original)

    def test_raster_not_overwritten(self):
        raster = self.folder/'terrain.tif'
        raster.write_bytes(b'original')
        with self.assertRaises(SystemExit):
            self.run_cli(raster, '--raster', str(raster))
        self.assertEqual(raster.read_bytes(), b'original')

    def test_failed_replace_preserves_existing_export_and_cleans_temp(self):
        target = self.folder/'route.zip'
        target.write_bytes(b'old')
        with patch.object(cli.os, 'replace', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.run_cli(target)
        self.assertEqual(target.read_bytes(), b'old')
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ['route.json','route.zip'])

    def test_valid_export(self):
        target = self.folder/'route.zip'
        self.run_cli(target)
        with zipfile.ZipFile(target) as z:
            self.assertIsNone(z.testzip())


if __name__ == '__main__':
    unittest.main()
