"""A work of several floors dug step by step (0.100.382). The map here is a stub: tiles are done a while after they are marked."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_worksdig as wd

SITE = {'level': 130, 'turn': 4, 'ox': 132, 'oy': 25, 'door': [141, 23], 'hall': [120, 23], 'well': [137, 15], 'comb': 132,
        'drain': {'ok': True, 'route': {'turn': {'x': 143, 'y': 14, 'z': 126}, 'shaft': {'x': 139, 'y': 14, 'z': 126},
                                        'bottom': {'x': 139, 'y': 14, 'z': 123}}}}


class Map:
    def __init__(self, cavern=123, approved=True):
        self.cavern, self.done, self.inside, self.leak, self.order = cavern, set(), 0, None, []
        self.c = SimpleNamespace(a={'skills': {'worksdig': {'site': SITE, 'approved': approved}}}, loop=MagicMock(), steward=None, dry_run=False)
        self.now = 0

    def look(self, steward, snapshot, step, work, memory, act, seeping):
        tiles = [tuple(t) for t in step['tiles']]
        got = {'done': sum(t in self.done for t in tiles), 'wet_dry': int(self.leak == 'hall'), 'inside': self.inside,
               'wet': int(self.leak == 'works' or any(t[2] >= 131 for t in self.done)),
               'open': any((t[0], t[1]) == (139, 14) and t[2] <= self.cavern for t in self.done)}
        got['left'] = len(tiles) - got['done']
        if act:
            for t in tiles:
                if t not in self.done:
                    self.done.add(t)
                    self.order.append(t)
        return got

    def run(self, times=400):
        with patch.object(wd, 'look', self.look), patch.object(wd, 'idle', return_value=False):
            for _ in range(times):
                self.now += wd.PACE
                wd.step(self.c, {'save': 's', 'site': 1, 'year': 0, 'tick': self.now})
        return self.c.a['skills']['worksdig']


class Digging(unittest.TestCase):
    def test_nothing_is_marked_without_the_owners_yes(self):
        m = Map(approved=False)
        m.run(20)
        self.assertEqual(m.order, [])

    def test_dug_to_the_end_with_the_drain_first(self):
        m = Map()
        self.assertTrue(m.run()['done'])
        cavern = m.order.index((139, 14, 123, 'updown'))
        self.assertGreater(min(i for i, t in enumerate(m.order) if t[2] >= 131), cavern)
        self.assertEqual(m.order[-1][3], 'Wall')
        self.assertEqual(sum(t[3] == 'Well' for t in m.order), 1)
        halls = [t for t in m.order[:63]]
        self.assertEqual({t[1] for t in halls}, {22, 23, 24})           # three tiles wide

    def test_the_drain_goes_on_down_until_it_meets_the_cavern(self):
        m = Map(cavern=120)
        self.assertTrue(m.run()['done'])
        self.assertIn((139, 14, 120, 'updown'), m.order)
        self.assertNotIn((139, 14, 119, 'updown'), m.order)
        self.assertGreater(min(i for i, t in enumerate(m.order) if t[2] >= 131), m.order.index((139, 14, 120, 'updown')))

    def test_no_cavern_no_water(self):
        m = Map(cavern=0)
        self.assertIn('no cavern', m.run()['halted'])
        self.assertFalse([t for t in m.order if t[2] >= 131])

    def test_the_wall_waits_for_the_last_dwarf(self):
        m = Map()
        m.inside = 1
        self.assertFalse(m.run().get('done'))
        self.assertNotIn('Wall', {t[3] for t in m.order})
        m.inside = 0
        self.assertTrue(m.run(5)['done'])

    def test_water_where_it_should_not_be_stops_the_work(self):
        for leak, words in (('works', 'before the wet stone'), ('hall', 'well room')):
            m = Map()
            m.run(3)
            m.leak = leak
            before = len(m.order)
            self.assertIn(words, m.run(5)['halted'])
            self.assertEqual(len(m.order), before)

    def test_every_stair_meets_the_next(self):
        work = wd.plan(SITE)
        kinds = {tuple(t[:3]): t[3] for s in work['steps'] for t in s['tiles'] if t[3] in ('up', 'down', 'updown')}
        for (x, y, z), k in kinds.items():
            if k in ('down', 'updown') and (x, y, z) != tuple(work['foot']):
                self.assertIn(kinds.get((x, y, z - 1)), ('up', 'updown'), (x, y, z))
        self.assertFalse(set(work['own']) & set(work['dry']))


if __name__ == '__main__':
    unittest.main()
