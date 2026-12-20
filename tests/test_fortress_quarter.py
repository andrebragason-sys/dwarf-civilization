import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.90: the deep main fortress on the approved plans, a level per leader of the day."""
import unittest

import fortress_levelplan as lp
import fortress_quarter as fq
import fortress_rooms as fr

START = {'x': 50, 'y': 37, 'z': 128}


def chooser(plans):
    seq = iter(plans)
    return lambda k: (next(seq), 'test', 'Urist')


class Plans(unittest.TestCase):
    def test_every_approved_plan_passes_the_layout_validator(self):
        for key, make in lp.PLANS.items():
            self.assertEqual(lp.check(make()), [], key)
        self.assertNotIn('wary', lp.PLANS)  # Not approved.

    def test_leader_of_the_day_chooses(self):
        self.assertEqual(lp.choose({}, {'MARTIAL_PROWESS': 30})[0], 'martial')
        self.assertEqual(lp.choose({'ORDERLINESS': 70}, {})[0], 'orderly')
        self.assertEqual(lp.choose({'ORDERLINESS': 70}, {'MARTIAL_PROWESS': 30})[0], 'martial')  # Precedence.
        self.assertEqual([lp.choose({}, {}, k)[0] for k in range(4)], ['A', 'B', 'C', 'A'])

    def test_every_room_has_a_way_from_the_stair_to_its_door(self):
        for key, make in lp.PLANS.items():
            g = make()
            for s in lp.slots(g):
                self.assertEqual(g[s['way'][0][1]][s['way'][0][0]], 'X', key)
                last = s['way'][-1]
                self.assertEqual(abs(last[0] - s['door'][0]) + abs(last[1] - s['door'][1]), 1, key)


class Quarter(unittest.TestCase):
    def test_rooms_find_their_kind_and_a_new_level_comes_when_full(self):
        memory = {}
        q = fq.Quarter(memory)
        pick = chooser(['A', 'C', 'B'])
        for name in ('deep_hall', 'homes1', 'hall2', 'hospital', 'tavern', 'works', 'offices'):
            self.assertTrue(q.give(name, pick), name)
        self.assertEqual(len(memory['quarter']['levels']), 1)            # Plan A holds them all.
        kinds = {n: [lp.slots(q.grid(0))[sid]['kind'] for _, sid in memory['quarter']['given'][n]['rooms']]   # the level's own plan
                 for n in ('homes1', 'hall2', 'hospital', 'tavern', 'works', 'offices')}
        self.assertEqual(kinds['homes1'], ['B'] * 8)
        self.assertEqual((kinds['hall2'], kinds['hospital'], kinds['tavern'], kinds['works']), (['H'], ['M'], ['D'], ['W']))
        self.assertEqual(kinds['offices'], ['O', 'O'])
        self.assertTrue(q.give('homes2', pick))
        self.assertTrue(q.give('homes3', pick))                          # 20 bedrooms on A: a new level.
        self.assertEqual([l['plan'] for l in memory['quarter']['levels']], ['A', 'C', 'B'])
        self.assertEqual(memory['quarter']['given']['homes3']['level'], 2)  # C has none; B has 48.

    def test_records_doors_walls_and_stairs_line_up(self):
        memory = {}
        q = fq.Quarter(memory)
        pick = chooser(['A', 'B', 'C', 'A', 'B', 'C'])
        for name in ('deep_hall', 'homes1', 'hospital', 'hall3', 'smithy'):
            q.give(name, pick)
        recs = q.records(START, 123)
        homes = recs['homes1']
        self.assertEqual(len(homes['cells']), 8)
        for cell in homes['cells']:
            self.assertEqual([f['type'] for f in cell['furniture']], ['Door', 'Bed', 'Cabinet', 'Box'])
            dug = {(t['x'], t['y']) for t in cell['tiles']}
            self.assertFalse(dug & {(t['x'], t['y']) for t in cell['sides']})   # Rock left round each bedroom.
        hosp = recs['hospital']
        self.assertEqual((hosp['zones'][0]['type'], hosp['zones'][0]['code']), ('MeetingHall', 'm{location=hospital}'))  # 0.100.143
        self.assertEqual(hosp['furniture'][0]['type'], 'Door')
        # A room on the second level is reached by the stair on the quarry shaft (rule 5).
        level1 = recs['hall3']['tiles']
        stair = [t for t in level1 if t.get('dig')]
        # 0.100.225: a level laid from now on also has the northwest stair, 28 north and 7 west of the main one.
        self.assertEqual([(t['x'], t['y'], t['z'], t['dig']) for t in stair],
                         [(50, 37, 123, 'DownStair'), (50, 37, 122, 'UpStair'), (50 + lp.NW_STAIR[1], 37 + lp.NW_STAIR[0], 122, 'UpDownStair')])
        shops = [f for f in recs['smithy']['furniture'] if f['type'] in ('Workshop', 'Furnace')]
        self.assertEqual([f['subtype'] for f in shops], ['MetalsmithsForge', 'Jewelers'])

    def test_quarter_is_full_after_its_levels(self):
        memory = {}
        q = fq.Quarter(memory)
        pick = lambda k: ('C', 'test', None)   # No bedrooms at all.
        # 0.100.140: the levels are full, then a wing of compact bedrooms is joined to one of them.
        self.assertTrue(q.give('homes1', pick))
        self.assertEqual(len(memory['quarter']['levels']), fq.LEVELS)
        self.assertEqual(memory['quarter']['wings_added'][0]['side'] in ('E', 'W'), True)

    def test_the_mine_starts_below_the_quarter_on_its_stair(self):
        plan = {'start': START, 'quarry_z': 123, 'mine_z': 123 - fq.LEVELS}
        mines = fr.quarter_mines(plan)
        tiles = mines['mine1']['tiles']
        stair = [(t['z'], t['dig']) for t in tiles if t.get('dig')]
        self.assertEqual(stair[0], (123, 'DownStair'))                   # Cut from the stone level down...
        self.assertEqual(stair[-1], (123 - fq.LEVELS - 1, 'UpStair'))     # ...to the first mine level.
        self.assertEqual([z for z, _ in stair], list(range(123, 123 - fq.LEVELS - 2, -1)))  # In order, top first.
        gallery = [t for t in tiles if not t.get('dig')]
        self.assertTrue(all(t['z'] == 123 - fq.LEVELS - 1 for t in gallery))
        self.assertTrue(all((t['x'], t['y']) == (50, 37) for t in tiles if t.get('dig')))
        self.assertEqual(fr.mine_x({'rooms': {'quarter_mode': True}}, START), 50)
        self.assertEqual(fr.mine_x({}, START), 102)

    def test_old_forts_keep_what_they_began_and_plan_the_rest_below(self):
        records = {'homes1': {'status': 'done'}, 'hall3': {'status': 'flooded'}}
        self.assertEqual(fr.quarter_mode({}, records), 'below')
        self.assertNotIn('hall3', records)                      # Met water: planned again on a new level.
        self.assertEqual(fr.quarter_mode({}, {'deep_hall': {'status': 'flooded'}}), 'full')
        q = fq.Quarter({}, shift=1)
        q.give('hall3', chooser(['B']))
        self.assertEqual(q.m['given']['hall3']['level'], 0)     # The workshop street on the first new level.
        stair = [(t['z'], t['dig']) for t in q.records(START, 122, 123)['hall3']['tiles'] if t.get('dig')]
        self.assertEqual(stair, [(123, 'DownStair'), (122, 'UpStair'), (122, 'UpDownStair')])  # Reached from the old stone level; NW stair


if __name__ == '__main__':
    unittest.main()
