"""Regression tests for the IGN coordinate contract and altitude consistency."""
import unittest
from unittest.mock import patch
import app
import engine


class DataIntegrityTests(unittest.TestCase):
    def test_returned_coordinates_rounded(self):
        with patch.object(app, 'fetch', return_value={'elevations': [
            {'lon': 6.1234568, 'lat': 46.0, 'z': 800.2}]}):
            self.assertEqual(app.elevations([[6.123456789, 46]]), [800.2])

    def test_reordered_records_rejected(self):
        with patch.object(app, 'fetch', return_value={'elevations': [
            {'lon': 6, 'lat': 46.001, 'z': 810},
            {'lon': 6, 'lat': 46, 'z': 800}]}):
            with self.assertRaisesRegex(ValueError, 'désordonnés'):
                app.elevations([[6, 46], [6, 46.001]])

    def test_invalid_records(self):
        for response in (None, {}, {'elevations': []}, {'elevations': [800]},
                         {'elevations': [{'z': 800}]},
                         {'elevations': [{'lon': 6, 'lat': 46, 'z': -99999}]},
                         {'elevations': [{'lon': 6, 'lat': 46, 'z': True}]},
                         {'elevations': [{'lon': 6, 'lat': 46, 'z': float('nan')}]}):
            with self.subTest(response=response), patch.object(app, 'fetch', return_value=response):
                with self.assertRaises(ValueError):
                    app.elevations([[6, 46]])

    def test_second_batch_checked(self):
        coords = [[6, 46+i*.00001] for i in range(101)]
        valid = [{'lon': x, 'lat': y, 'z': 800} for x,y in coords[:100]]
        with patch.object(app, 'fetch', side_effect=[{'elevations': valid},
                {'elevations': [{'lon': 6, 'lat': 46, 'z': 810}]}]):
            with self.assertRaisesRegex(ValueError, 'désordonnés'):
                app.elevations(coords)

    def test_absolute_relative_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, 'incohérentes'):
            engine.validate({'points': [[0,0,0], [10,0,2]], 'altitudes': [800,801]})

    def test_altitude_rounding_tolerated(self):
        engine.validate({'points': [[0,0,0], [10,0,1.001]], 'altitudes': [800,801]})


if __name__ == '__main__':
    unittest.main()
