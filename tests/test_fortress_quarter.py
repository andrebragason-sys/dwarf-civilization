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

class Cores(unittest.TestCase):
    """0.100.387: a new fort's main fortress on centre cores, other layouts joined to their main hallway."""
    NAMES = ['deep_hall', 'homes1', 'homes2', 'hall2', 'hospital', 'tavern', 'temple', 'works', 'library', 'offices', 'hall3',
             'foundry', 'smithy', 'kitchens', 'leather', 'cloth', 'farmwork', 'cross', 'homes3', 'ashery', 'bowyer', 'kilns',
             'crafts', 'brewery', 'homes4', 'homes5', 'lower1', 'lower1a', 'larder', 'catacomb', 'array1', 'array2']

    def fort(self, plans='ABCABC', size=240, names=None, anchor=None):
        memory = {'quarter': {'cores': True}}
        at = anchor or {'x': 112, 'y': 119, 'z': 46}
        q = fq.quarter_of(memory, 0, at, size)
        ch = lambda k: (plans[k] if isinstance(plans, (list, tuple, str)) else plans, 'test', 'Urist')
        placed = [n for n in (names or self.NAMES) if q.give(n, ch)]
        return memory, q, placed

    def test_every_leaning_lays_a_sound_fort(self):
        import fortress_cores as fc
        for plans in ('ABCABC', *[[k] * 6 for k in fq.CORE_FOR]):
            memory, q, placed = self.fort(plans)
            self.assertEqual(placed, self.NAMES, plans)
            for k, level in enumerate(memory['quarter']['levels']):
                self.assertIn(level['plan'], fc.CORES)
                g = q.grid(k)
                self.assertEqual(sum(row.count('X') for row in g), 4)
                ids = [s['id'] for s in q.slots(k)]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertGreaterEqual(len(ids), len(lp.slots(q.base(k))))
                self.assertTrue(q.inside(k))
            used = [tuple(r) for gv in memory['quarter']['given'].values() for r in gv['rooms']]
            self.assertEqual(len(used), len(set(used)))
            recs = q.records({'x': 112, 'y': 119, 'z': 46}, 45, 45)
            for name in ('smithy', 'hospital', 'cloth'):
                self.assertTrue(recs[name]['furniture'], name)

    def test_a_joined_layout_moves_no_room(self):
        memory, q, _ = self.fort(names=['deep_hall', 'homes1', 'hall2'])
        at = {'x': 112, 'y': 119, 'z': 46}
        before = q.records(at, 45, 45)
        for want in ('W', 'D'):
            q.add_wing(want)
        self.assertEqual(len(memory['quarter']['levels'][0]['wings']), 2)
        key = lambda r: sorted((t['x'], t['y'], t['z'], t.get('dig')) for t in r['tiles'])
        after = fq.quarter_of(memory, 0, at, 240).records(at, 45, 45)
        for n in before:
            self.assertEqual(key(before[n]), key(after[n]), n)

    def test_every_room_is_reached_over_ground_that_is_dug(self):
        memory, q, placed = self.fort()
        at = {'x': 112, 'y': 119, 'z': 46}
        recs = q.records(at, 45, 45)
        for k in range(len(memory['quarter']['levels'])):
            z, ground = 45 - k, {(112, 119)}
            for n in placed:
                r = recs[n]
                ground |= {(t['x'], t['y']) for t in r['tiles'] if t['z'] == z}
                ground |= {(t['x'], t['y']) for c in r.get('cells', []) for t in c['tiles'] if t['z'] == z}
            seen, todo = {(112, 119)}, [(112, 119)]
            while todo:
                x, y = todo.pop()
                for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if n in ground and n not in seen:
                        seen.add(n)
                        todo.append(n)
            self.assertEqual(ground - seen, set(), k)

    def test_the_great_stair_never_holds_up_the_digging(self):
        memory, q, _ = self.fort()
        at = {'x': 112, 'y': 119, 'z': 46}
        recs = q.records(at, 45, 45)
        cross = recs['cross']['tiles']
        self.assertEqual(len({(t['x'], t['y']) for t in cross if t.get('aside')}), 3)
        square = {(t['x'], t['y']) for t in cross if t.get('aside')}
        self.assertFalse([t for t in cross if not t.get('dig') and (t['x'], t['y']) in square])
        self.assertFalse([t for t in recs['homes1']['tiles'] if t.get('aside')])
        self.assertEqual(max(t['z'] for t in cross), 45)      # never above the first core

    def test_every_hallway_of_a_joined_layout_goes_on(self):
        """0.100.390 (the owner, 15:57): "the hallways from the side layouts are not all connecting to the center one"."""
        import fortress_cores as fc
        C = lp.CONNECTOR
        for core in fc.CORES:
            for key in lp.PLANS:
                for side in 'EW':
                    memory = {'quarter': {'cores': True, 'given': {}, 'levels': [{'plan': core, 'wings': [{'plan': key, 'side': side}]}]}}
                    q = fq.quarter_of(memory, 0)
                    g = q.grid(0)
                    if len(q._pieces[0]) < 2:
                        continue
                    own = next(p for p in q._pieces[0] if p[0] is None)
                    first = own[1] + len(own[3][0]) if side == 'E' else own[1] - C
                    street = lambda x, y: g[y][x] in '=X'
                    for y in range(len(g)):
                        for edge, dx in ((first - 1, 1), (first + C, -1)):
                            run = [v for v in range(len(g)) if street(edge, v)]
                            if y in run:      # some square of its hallway goes on between the two
                                a = b = y
                                while a - 1 in run:
                                    a -= 1
                                while b + 1 in run:
                                    b += 1
                                on = sum(street(edge + dx, v) for v in range(a, b + 1))
                                self.assertGreaterEqual(on, min(3, b - a + 1), (core, key, side, y))
                    squares = {(x, y) for y, row in enumerate(g) for x, c in enumerate(row) if c in '=X'}
                    seen = {next(iter(squares))}
                    todo = list(seen)
                    while todo:
                        x, y = todo.pop()
                        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                            if n in squares and n not in seen:
                                seen.add(n)
                                todo.append(n)
                    self.assertEqual(squares - seen, set(), (core, key, side))
                    self.assertEqual(len(q.slots(0)), len(fq.rooms_of(q.base(0))) + len(fq.rooms_of(q.lay(key))), (core, key, side))

    def test_corner_stairs_line_up_and_stand_in_their_own_rooms(self):
        """0.100.392 (the owner, 2026-12-22 00:23): stairs in the corners of the other layouts, not in hallways."""
        at = {'x': 112, 'y': 119, 'z': 46}
        spots = {'E': set(), 'W': set()}
        import fortress_cores as fc
        for core in fc.CORES:
            for key in lp.PLANS:
                for side in 'EW':
                    memory = {'quarter': {'cores': True, 'given': {}, 'levels': [
                        {'plan': core, 'core': True, 'wings': [{'plan': key, 'side': side, 'corners': True}]}]}}
                    q = fq.quarter_of(memory, 0, at, 240)
                    g = q.grid(0)
                    if len(q._pieces[0]) < 2:
                        continue
                    self.assertEqual(sum(row.count('N') for row in g), 18, (core, key, side))
                    self.assertEqual(len(q.slots(0)), len(fq.rooms_of(q.base(0))) + len(fq.rooms_of(q.lay(key))), (core, key, side))
                    to = lp.to_map(g, at, 45)
                    for (x, y), (dx, dy) in q.corners(0, 0):
                        self.assertEqual({g[y + b][x + a] for a in (-1, 0, 1) for b in (-1, 0, 1)}, {'N'})
                        ring = [(x + a, y + b) for a in range(-2, 3) for b in range(-2, 3) if max(abs(a), abs(b)) == 2]
                        self.assertEqual([(u, v) for u, v in ring if g[v][u] != '#'], [(dx, dy)], (core, key, side))
                        self.assertIn('=', (g[dy][dx + 1], g[dy][dx - 1]))
                        spots[side].add((to(x, y)['x'], to(x, y)['y']))
        self.assertEqual([len(s) for s in spots.values()], [2, 2])       # the same two columns whatever the plans

    def test_corner_stairs_run_from_level_to_level(self):
        memory, q, placed = self.fort()
        at = {'x': 112, 'y': 119, 'z': 46}
        recs = q.records(at, 45, 45)
        kinds = {}
        for n in placed:
            for t in recs[n]['tiles']:
                if t.get('dig'):
                    kinds.setdefault((t['x'], t['y']), {}).setdefault(t['z'], set()).add(t['dig'])
        levels = [k for k, l in enumerate(memory['quarter']['levels']) if any(w['side'] == 'E' and w.get('corners') for w in l.get('wings') or [])]
        self.assertGreater(len(levels), 1)
        for (x, y), _ in q.corners(levels[0], 0):
            t = lp.to_map(q.grid(levels[0]), at, 0)(x, y)
            col = kinds[(t['x'], t['y'])]
            self.assertEqual(set(col), set(range(45 - levels[-1], 45 - levels[0] + 1)))
            self.assertTrue(all('UpDownStair' in col[z] for z in col if z != min(col)), col)
            self.assertEqual(col[min(col)], {'UpStair'})

    def test_no_corner_stair_through_a_floor_joined_before_them(self):
        """Hallcages' first floor got its two layouts before the corner stairs were there."""
        at = {'x': 112, 'y': 119, 'z': 46}
        core = lambda **w: {'plan': 'core_round_cross', 'core': True, 'wings': [dict({'plan': 'craftsman', 'side': 'E'}, **w)]}
        memory = {'quarter': {'cores': True, 'given': {}, 'levels': [core(), core(corners=True), core(corners=True)],
                              'wings_added': [{'level': k, 'side': 'E'} for k in range(3)]}}
        q = fq.quarter_of(memory, 0, at, 240)
        self.assertEqual(q.corner_stairs(at, 45, 0, 0), [])
        self.assertEqual({t['z'] for t in q.corner_stairs(at, 45, 1, 0)}, {44})
        self.assertEqual({(t['z'], t['dig']) for t in q.corner_stairs(at, 45, 2, 0)}, {(44, 'UpDownStair'), (43, 'UpStair')})

    def test_all_the_hallways_are_dug_by_the_second_room(self):
        memory, q, placed = self.fort()
        at = {'x': 112, 'y': 119, 'z': 46}
        recs = q.records(at, 45, 45)
        dug = {(t['x'], t['y'], t['z']) for n in placed for t in recs[n]['tiles']}
        for k, level in enumerate(memory['quarter']['levels']):
            to = lp.to_map(q.grid(k), at, 45 - k)
            for i, _ in enumerate(level.get('wings') or []):
                users = [n for n, gv in memory['quarter']['given'].items() if gv['level'] == k and any(s // 1000 - 1 == i for _, s in gv['rooms'])]
                for between in [True] + [False] * (len(users) > 1):
                    for x, y in q.wing_streets(k, i, between):
                        t = to(x, y)
                        self.assertIn((t['x'], t['y'], t['z']), dug, (k, i, between))

    def test_no_hall_opens_into_the_cavern(self):
        """0.100.397: Hallcages' cavern lies straight under its main fortress."""
        memory = {'quarter': {'cores': True}, 'quarter_top': 44, 'quarter_floor': 41}
        q = fq.quarter_of(memory, 0, {'x': 112, 'y': 119, 'z': 46}, 240)
        ch = lambda k: ('A', 't', 'L')
        placed = [n for n in self.NAMES if q.give(n, ch)]
        self.assertEqual(len(memory['quarter']['levels']), 2)            # z44 and z43; z42 is the rock over it
        self.assertIn('hall3', placed)
        self.assertNotIn('lower1', placed)

    def test_a_hatch_over_a_cavern_met_at_the_first_level(self):
        plan = {'start': {'x': 112, 'y': 119, 'z': 46}}
        memory = {'quarter_top': 44, 'quarter': {'given': {'deep_hall': {'level': 0, 'rooms': []}, 'hall3': {'level': 1, 'rooms': []},
                                                           'cross': {'level': 2, 'rooms': []}, 'hall2': {'level': 0, 'rooms': [[0, 1]]}}}}
        self.assertEqual(fr.first_seal(memory, {'deep_hall': {'status': 'done'}, 'hall3': {'status': 'done'}, 'cross': {'status': 'digging'}}, plan), 43)
        self.assertIsNone(fr.first_seal(memory, {}, plan))

    def test_the_defence_pass_is_told_where_the_hatch_lies(self):
        import fortress_skills as fs
        from types import SimpleNamespace
        sent = []
        steward = SimpleNamespace(_run=lambda kind, source: sent.append(source) or 'DEFENCE_RESULT:{"squads":[]}')
        fs.defence(steward, {'save': 's', 'site': 1}, mine_seal={'x': 1, 'y': 2, 'z': 43})
        payload = bytes(int(n) for n in __import__('re').findall(r'\\(\d{3})', sent[0].split(chr(10), 1)[0])).decode()
        self.assertEqual(__import__('json').loads(payload)['mine_seal'], {'x': 1, 'y': 2, 'z': 43})

    def test_any_landing_place_fits(self):
        """The owner, 2026-12-22 15:17: "the harness has to be adaptive to being able to land wherever"."""
        for size in (96, 144, 192, 288):
            for y in (40, size // 2):
                for x in (40, size - 40):
                    memory, q, placed = self.fort(size=size, anchor={'x': x, 'y': y, 'z': 46})
                    for n in ('deep_hall', 'homes2', 'smithy', 'hospital', 'kitchens', 'farmwork', 'kilns'):
                        self.assertIn(n, placed, (size, x, y))
                    for k in range(len(memory['quarter']['levels'])):
                        self.assertTrue(q.inside(k), (size, x, y, memory['quarter']['levels'][k]))

    def test_a_fort_already_begun_keeps_its_plans(self):
        plans = {'lower1': {'tiles': [{}] * 1000}}
        old = {'levels': [{'plan': 'A'}], 'given': {'lower1': {}}}
        for rec, begun in (({'status': 'digging', 'left': 1000}, False), ({'status': 'digging', 'left': 700}, True), ({'status': 'done'}, True)):
            memory = {'quarter': dict(old)}
            got = fq.begin_cores(memory, {'lower1': rec}, 'full', plans)
            self.assertEqual(got, None if begun else ['lower1'])
            self.assertEqual(bool(memory['quarter']['cores']), not begun)
        self.assertIsNone(fq.begin_cores({'quarter': dict(old)}, {}, 'below', plans))


if __name__ == '__main__':
    unittest.main()
