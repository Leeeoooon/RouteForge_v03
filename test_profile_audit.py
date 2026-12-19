import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from profile_audit import audit, main


def route(xs, zs):
    return {'points': [[x, 0, z] for x, z in zip(xs, zs)],
            'altitudes': [800+z for z in zs], 'source': 'synthetic'}


class ProfileAuditTests(unittest.TestCase):
    def test_constant_grade_and_short_window(self):
        r = audit(route([0, 3, 10], [0, .3, 1]))
        self.assertAlmostEqual(r['max_raw_grade_pct'], 10)
        self.assertAlmostEqual(r['max_window_grade_pct'], 10)
        self.assertEqual(r['effective_window_m'], 10)
        self.assertEqual(r['regions'], [])

    def test_spike_and_immutability(self):
        p = {'route': route([0, 10, 11, 12, 40], [0, 0, 2, 0, 0])}
        p['route']['geo'] = [[6+i/10000, 46] for i in range(5)]
        before = copy.deepcopy(p)
        r = audit(p)
        self.assertEqual(p, before)
        self.assertEqual(r['flagged_segments'], 2)
        self.assertAlmostEqual(r['max_raw_grade_pct'], 200)
        self.assertEqual(r['max_window_grade_pct'], 0)
        self.assertEqual(r['flagged_length_m'], 2)
        self.assertEqual(r['regions'][0]['start_lonlat'], p['route']['geo'][1])

    def test_sustained_grade_irregular_spacing(self):
        r = audit(route([0, 1, 21, 33, 75], [0, .5, 10.5, 16.5, 37.5]))
        self.assertAlmostEqual(r['max_window_grade_pct'], 50)
        self.assertEqual(r['flagged_segments'], 4)
        self.assertEqual(len(r['regions']), 1)

    def test_separated_regions_and_descending(self):
        r = audit(route([0, 10, 20, 30], [0, -3, -3, 0]))
        self.assertEqual(len(r['regions']), 2)
        self.assertEqual(r['regions'][0]['peak_grade_pct'], -30)
        self.assertEqual(r['flagged_length_m'], 20)

    def test_mismatch_and_absent_altitudes(self):
        p = route([0, 10], [0, 2])
        p['altitudes'][-1] += 3
        self.assertEqual(audit(p)['altitude_relative_mismatch_max_m'], 3)
        del p['altitudes']
        self.assertIsNone(audit(p)['altitude_relative_mismatch_max_m'])

    def test_invalid(self):
        for p in [route([0, 0], [0, 1]), route([0, 1], [0, math.nan])]:
            with self.assertRaises(ValueError):
                audit(p)
        with self.assertRaises(ValueError):
            audit(route([0, 1], [0, 1]), window=0)

    def test_cli_report_strict_and_source_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            p, out = Path(folder)/'project.json', Path(folder)/'report.json'
            original = json.dumps(route([0, 10], [0, 3]))
            p.write_text(original, encoding='utf-8')
            self.assertEqual(main([str(p), '-o', str(out), '--strict']), 2)
            self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['flagged_segments'], 1)
            with self.assertRaises(SystemExit):
                main([str(p), '-o', str(p)])
            self.assertEqual(p.read_text(encoding='utf-8'), original)


if __name__ == '__main__':
    unittest.main()
