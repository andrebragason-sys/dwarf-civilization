import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_burial as fb


def skills(**leanings):
    base = {k: 50 for k in fb.ORDER}
    base.update(leanings)
    return {'city': {'site': {'top_z': 128}, 'style': {'plan': 'ring'}}, 'quarry': {'plan': {'start': {'x': 10, 'y': 50}}},
            'character': {'profile': {'leanings': base}}}


class BurialTests(unittest.TestCase):
    def test_own_floor_three_above_the_public_floor(self):
        rooms = fb.layout(skills(faith=90))
        # 0.100.97: a necropolis on the approved plans: its street, the hall behind its door, the catacomb's halls.
        self.assertEqual(list(rooms)[:3], ['burial_streets', 'burial_hall', 'burial_catacomb'])
        self.assertEqual(list(rooms)[3:], ['burial_crypt%d' % k for k in range(1, 7)])  # Crypt halls (0.100.80).
        hall = rooms['burial_hall']
        self.assertTrue(all(t['z'] == 131 for t in hall['tiles'] + hall['furniture'] + hall['zones']))
        coffins = [f for f in hall['furniture'] if f['type'] == 'Coffin']
        self.assertGreaterEqual(len(coffins), 20)
        self.assertEqual(len(hall['zones']), len(coffins))
        self.assertTrue(all(z['type'] == 'Tomb' and z['code'] == 'T' for z in hall['zones']))

    def test_shape_follows_the_character_and_is_kept(self):
        s = skills(ways=95)
        self.assertEqual(fb.chosen_shape(s), 'ways')
        fb.remember(s, {'burial_hall': {'status': 'digging'}})
        s['character']['profile']['leanings']['ways'] = 10
        s['character']['profile']['leanings']['arms'] = 95
        self.assertEqual(fb.chosen_shape(s), 'ways')

    def test_every_shape_is_whole_and_reachable(self):
        for kind in fb.ORDER:
            floor, coffins, statues, slabs = fb.shape(kind)
            cells = set(floor) | {(0, 0)}
            seen, todo = {(0, 0)}, [(0, 0)]
            while todo:
                u, v = todo.pop()
                for du in (-1, 0, 1):
                    for dv in (-1, 0, 1):
                        q = (u + du, v + dv)
                        if q in cells and q not in seen:
                            seen.add(q)
                            todo.append(q)
            self.assertEqual(seen, cells, kind)
            self.assertTrue(set(coffins) <= set(floor) and len(coffins) >= 20, kind)

    def test_rock_kept_around_it(self):
        s = skills(splendour=90)
        keep = fb.keep(s)
        floor = {'%d,%d,%d' % (t['x'], t['y'], t['z']) for t in fb.layout(s)['burial_hall']['tiles']}
        self.assertTrue(keep and not (keep & floor))

    def test_nothing_else_planned_on_its_floor(self):
        import fortress_civic, fortress_greatworks
        s = skills()
        s['petitions'] = {'guilds': ['A', 'B', 'C', 'D', 'E', 'F']}
        other = dict(fortress_civic.layout(s))
        other.update(fortress_greatworks.layout(s, [{'key': 'statue_garden', 'slot': 0}]))
        self.assertFalse([n for n, r in other.items() if any(t['z'] == 131 for t in r.get('tiles') or [])])


if __name__ == '__main__':
    unittest.main()


class CatacombTest(unittest.TestCase):
    def test_catacomb_beside_the_hall(self):
        import fortress_burial as b
        for kind in b.ORDER:
            start = b.catacomb_start(kind)
            floor, coffins = b.catacomb_shape(start)
            self.assertEqual(len(coffins), b.CATACOMB)
            hall = b.shape(kind)[0]
            self.assertFalse(floor & hall)  # Its own ground, off the hall's edge.
            self.assertIn((start - 1, 0), hall)  # Joined to the hall's east side.
            self.assertTrue(all(c in floor for c in coffins))

    def test_catacomb_turns_away_from_water(self):
        import fortress_burial as b
        s = {'burial': {'shape': 'splendour'}, 'rooms': {'rooms': {'burial_catacomb': {'status': 'flooded'}}},
             'character': {'profile': {'leanings': {}}}}
        floor, coffins = b.catacomb_cells(s)
        self.assertEqual(s['burial']['catacomb_turn'], 1)
        self.assertNotIn('burial_catacomb', s['rooms']['rooms'])
        hall = b.shape('splendour')[0]
        self.assertFalse(floor & hall)
        self.assertIn((-10, 0), floor)  # West of the hall now.
        for d in b.TURNS:
            s['burial']['catacomb_turn'] = b.TURNS.index(d)
            f, _ = b.catacomb_cells(s)
            self.assertFalse(f & hall)
