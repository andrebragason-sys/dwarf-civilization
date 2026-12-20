import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import fortress_layout_files as lf


class LayoutFilesTest(unittest.TestCase):
    def test_every_shipped_layout_is_valid(self):
        found = lf.load_all()
        self.assertTrue(found)
        for district, items in found.items():
            for key, data in items.items():
                self.assertEqual(lf.validate(data), [], '%s/%s' % (district, key))

    def test_round_trip_keeps_rooms(self):
        for district, items in lf.load_all().items():
            for key, data in items.items():
                d = lf.from_json(data)
                again = lf.to_json(d, district, key, data)
                self.assertEqual(again['tiles'], [r.replace('C', 'S') for r in data['tiles']] if 'C' in ''.join(data['tiles']) else data['tiles'])
                self.assertEqual(len(again['rooms']), len(data['rooms']))

    def test_broken_files_are_refused(self):
        data = json.loads(json.dumps(next(iter(lf.load_all()['guilds'].values()))))
        row = list(data['tiles'][14]); row[0] = 'R'; data['tiles'][14] = ''.join(row)
        self.assertTrue(any('main street' in p for p in lf.validate(data)))
        data = json.loads(json.dumps(next(iter(lf.load_all()['guilds'].values()))))
        row = list(data['tiles'][5]); row[30] = 'C'; data['tiles'][5] = ''.join(row)
        self.assertTrue(any('not on the edge' in p for p in lf.validate(data)))
        self.assertEqual(lf.validate({'format': 'other'}), ['not a layout file'])

    def test_edge_connector_is_found(self):
        data = json.loads(json.dumps(next(iter(lf.load_all()['guilds'].values()))))
        row = list(data['tiles'][0]); x = next(i for i in range(64) if data['tiles'][1][i] == 'S') if 'S' in data['tiles'][1] else None
        if x is None:
            self.skipTest('no street touching the top edge')
        row[x] = 'C'; data['tiles'][0] = ''.join(row)
        self.assertIn((x, 0), [tuple(c) for c in lf.connectors(data)])
        self.assertFalse(any('not on the edge' in p for p in lf.validate(data)))

    def test_install_adds_new_layout(self):
        import fortress_architect, fortress_district_layouts
        lf.install()
        for district, items in lf.load_all().items():
            if district == 'civic':
                continue
            for key in items:
                self.assertIn(key, fortress_architect.DISTRICTS[district]['layouts'])
                self.assertIn(key, fortress_district_layouts.LAYOUTS[district])

    def test_the_file_is_numbered_by_type(self):
        types = lf.read_bundle()
        for kind, entries in types.items():
            self.assertEqual([e['id'] for e in entries], list(range(len(entries))), kind)
        self.assertEqual([e['key'] for e in types['barracks']], ['drill', 'heroes', 'ready'])

    def test_the_file_decides_the_choices(self):
        import fortress_architect, fortress_district_layouts
        types = json.loads(json.dumps(lf.read_bundle()))
        types['guilds'] = [e for e in types['guilds'] if e['key'] != 'square']
        extra = json.loads(json.dumps(types['guilds'][0]))
        extra.update(key='guilds2', name='Copy')
        types['guilds'].append(extra)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'layouts.js'
            lf.save_bundle(types, path)
            saved = dict(fortress_architect.DISTRICTS['guilds']['layouts'])
            try:
                with unittest.mock.patch.object(lf, 'BUNDLE', path):
                    lf.install(force=True)
                choices = fortress_architect.DISTRICTS['guilds']['layouts']
                self.assertNotIn('square', choices)
                self.assertIn('guilds2', choices)
                self.assertIn('square', fortress_district_layouts.LAYOUTS['guilds'])  # a district built from it still builds
            finally:
                fortress_architect.DISTRICTS['guilds']['layouts'] = saved
                lf.install(force=True)


if __name__ == '__main__':
    unittest.main()
