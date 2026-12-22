"""One list of floor pieces (0.100.365; owner 2026-12-22 09:25): the layouts file keeps the main-fortress level plans
and the deep-floor plans as one type, `layouts`, each with a role; the harness still reads them as levels and floors."""
import json
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import tempfile
import unittest
from pathlib import Path

import fortress_layout_bundle as lb
import fortress_levelplan as lp
import fortress_floorplans as fp


class MergeTest(unittest.TestCase):
    def test_the_file_keeps_one_list(self):
        text = lb.BUNDLE.read_text(encoding='utf-8')
        types = json.loads(text[text.index('{'):text.rindex('}') + 1])['types']
        self.assertIn('layouts', types)
        self.assertNotIn('levels', types)
        self.assertNotIn('floors', types)
        roles = {e['role'] for e in types['layouts']}
        self.assertEqual(roles, {'level', 'floor'})

    def test_the_harness_still_reads_levels_and_floors(self):
        types = lb.read_bundle()
        self.assertEqual([e['key'] for e in types['levels']][:3], ['A', 'B', 'C'])
        self.assertIn('grand_tavern', [e['key'] for e in types['floors']])
        self.assertEqual([e['id'] for e in types['floors']], list(range(len(types['floors']))))
        self.assertIn('martial', lp.PLANS)
        self.assertIn('manor_dining', fp.NEW)

    def test_round_trip_and_older_files(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'layouts.js'
            old = {'levels': [{'id': 0, 'key': 'A', 'name': 'a', 'grid': ['#####'] * 5, 'pools': []}],
                   'floors': [{'id': 0, 'key': 'forum', 'name': 'f', 'grid': ['#####'] * 5, 'pools': ['public']}]}
            path.write_text(lb.BUNDLE_PREFIX + json.dumps({'format': lb.BUNDLE_FORMAT, 'types': old}) + ';\n', encoding='utf-8')
            self.assertEqual(lb.read_bundle(path), old)                    # an older file reads as it was
            lb.save_bundle(lb.read_bundle(path), path)                      # and is written back as one list
            raw = json.loads(path.read_text(encoding='utf-8')[len(lb.BUNDLE_PREFIX):].rstrip().rstrip(';'))['types']
            self.assertEqual([(e['key'], e['role']) for e in raw['layouts']], [('A', 'level'), ('forum', 'floor')])
            self.assertEqual(lb.read_bundle(path), old)


if __name__ == '__main__':
    unittest.main()
