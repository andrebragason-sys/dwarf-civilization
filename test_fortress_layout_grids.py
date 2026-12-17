import json
import tempfile
import unittest
from pathlib import Path

import fortress_layout_bundle as lb
import fortress_levelplan as lp
import fortress_floorplans as fp


class LayoutGridsTest(unittest.TestCase):
    def tearDown(self):
        fp.from_files()

    def write(self, types):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'layouts.js'
        lb.save_bundle(types, path)
        return path

    def test_the_file_holds_every_built_in_plan(self):
        types = lb.read_bundle()
        self.assertEqual([e['key'] for e in types['levels']], list(lp.BUILTIN))
        self.assertEqual([e['key'] for e in types['floors']], list(fp.BUILTIN))
        for e in types['levels'] + types['floors']:
            self.assertEqual(lp.grid_problems(lb.grid_of(e)), [], e['key'])
        self.assertEqual(fp.POOLS, fp.BUILTIN_POOLS)

    def test_an_edited_plan_replaces_the_built_in_one(self):
        types = json.loads(json.dumps(lb.read_bundle()))
        plan = types['floors'][[e['key'] for e in types['floors']].index('parade')]
        plan['grid'] = [r + '#' for r in plan['grid']]
        fp.from_files(self.write(types))
        self.assertEqual(len(fp.make('parade')[0]), len(fp.BUILTIN['parade']()[0]) + 1)

    def test_a_removed_level_plan_is_not_chosen(self):
        types = json.loads(json.dumps(lb.read_bundle()))
        types['levels'] = [e for e in types['levels'] if e['key'] != 'martial']
        fp.from_files(self.write(types))
        key, why = lp.choose({}, {'MARTIAL_PROWESS': 40})
        self.assertNotEqual(key, 'martial')
        self.assertIn('removed', why)
        self.assertIn('martial', lp.PLANS)  # a level laid out by it can still be finished

    def test_a_broken_plan_is_skipped_and_pools_come_from_the_tags(self):
        types = json.loads(json.dumps(lb.read_bundle()))
        new = json.loads(json.dumps(types['floors'][0]))
        new.update(key='floors10', name='Copy', pools=['homes'])
        broken = json.loads(json.dumps(new))
        broken.update(key='floors11', grid=[r.replace('X', '#') for r in broken['grid']], pools=['homes'])
        types['floors'] += [new, broken]
        fp.from_files(self.write(types))
        self.assertIn('floors10', fp.POOLS['homes'])
        self.assertNotIn('floors11', fp.POOLS['homes'])
        self.assertEqual(fp.POOLS['homes'][:3], fp.BUILTIN_POOLS['homes'])


if __name__ == '__main__':
    unittest.main()
