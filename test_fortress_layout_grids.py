import json
import tempfile
import unittest
from pathlib import Path

import fortress_layout_bundle as lb
import fortress_levelplan as lp
import fortress_floorplans as fp
import fortress_greatworks as gw
import fortress_burial as fb


class LayoutGridsTest(unittest.TestCase):
    def tearDown(self):
        fp.from_files()
        gw.from_files()
        fb.from_files()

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

    def test_great_works_and_burial_shapes_come_back_unchanged(self):
        self.assertEqual(gw.OFFERED, list(gw.BUILTIN))
        self.assertTrue(all(gw.WORKS[k] == gw.BUILTIN[k] for k in gw.BUILTIN))
        self.assertEqual(fb.OFFERED, list(fb.ORDER))
        for k in fb.ORDER:
            a, b = fb._shape(k), fb.shape(k)
            self.assertEqual(a[0], b[0], k)
            for i in (1, 2, 3):
                self.assertEqual(sorted(a[i]), sorted(b[i]), k)

    def test_a_removed_great_work_is_not_offered(self):
        types = json.loads(json.dumps(lb.read_bundle()))
        types['greatworks'] = [e for e in types['greatworks'] if e['key'] != 'feast_hall']
        moved = types['greatworks'][0]
        moved['furniture'] = moved['furniture'] + [['Workshop', 'Masons', 5, 12]]  # outside the hall: skipped
        gw.from_files(self.write(types))
        offered = gw.feasible({}, set())
        self.assertNotIn('feast_hall', offered)
        self.assertNotIn(moved['key'], gw.OFFERED)
        self.assertIn('feast_hall', gw.WORKS)  # a hall begun from it can still be furnished

    def test_a_new_burial_shape_is_chosen_by_its_leaning(self):
        types = json.loads(json.dumps(lb.read_bundle()))
        new = json.loads(json.dumps(types['burial'][3]))
        new.update(key='burial7', name='a new hall', leaning='splendour')
        types['burial'] = [new]
        fb.from_files(self.write(types))
        self.assertEqual(fb.chosen_shape({}), 'burial7')
        self.assertEqual(fb.NAMES['burial7'], 'a new hall')
        self.assertTrue(fb.shape('burial7')[1])


if __name__ == '__main__':
    unittest.main()
