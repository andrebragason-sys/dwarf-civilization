"""The layout catalogue and the travel score (0.100.354)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_layout_catalog as cat
import fortress_levelplan as lp
import fortress_floorplans as fp


class Catalogue(unittest.TestCase):
    def test_every_layout_is_in_the_catalogue(self):
        for key in list(lp.BUILTIN) + list(fp.BUILTIN):
            self.assertIn(key, cat.PROVIDES, key)
            self.assertTrue(cat.PROVIDES[key], key)

    def test_every_need_can_be_met_by_some_layout(self):
        offered = set().union(*(cat.provides(k) for k in cat.PROVIDES))
        for thing, needs in cat.NEEDS.items():
            for need in needs:
                self.assertIn(need, offered, (thing, need))

    def test_workshops_beside_or_over_their_stores_score_better_than_far_off(self):
        near = {(0, 0, 0): 'guildrow', (0, 0, 1): 'vaults'}
        below = {(0, 0, 0): 'guildrow', (1, 0, 0): 'vaults'}
        far = {(0, 0, 0): 'guildrow', (0, 0, 3): 'vaults'}
        self.assertEqual(cat.score(near)[0], cat.score(below)[0])     # the next cell or the stair: one step either way
        self.assertLess(cat.score(near)[0], cat.score(far)[0])

    def test_the_tavern_feeds_itself_and_wants_homes_near(self):
        alone = cat.score({(0, 0, 0): 'grand_tavern'})
        with_homes = cat.score({(0, 0, 0): 'grand_tavern', (0, 1, 0): 'terraces'})
        self.assertNotIn('kitchens', [n for c, n, s, w in alone[1] if s > 0])
        self.assertLess([s for c, n, s, w in with_homes[1] if n == 'homes' and c == (0, 0, 0)][0],
                        [s for c, n, s, w in alone[1] if n == 'homes'][0])

    def test_placing_puts_stores_beside_workshops_and_homes_by_the_tavern(self):
        keys = ['guildrow', 'vaults', 'grand_tavern', 'terraces', 'terraces', 'parade', 'manor_dining', 'forum', 'cloister']
        plan, total = cat.place(keys, 3, 3)
        where = {}
        for cell, key in plan.items():
            where.setdefault(key, []).append(cell)
        self.assertEqual(cat.distance(where['guildrow'][0], where['vaults'][0]), 1)
        self.assertEqual(min(cat.distance(where['grand_tavern'][0], c) for c in where['terraces'] + where['cloister']), 1)
        self.assertEqual(sorted(plan.values()), sorted(keys))
        self.assertLessEqual(total, cat.score(dict(zip(sorted(plan), keys)))[0])   # no worse than the plain order

    def test_cells_already_laid_stay_and_two_floors_use_the_stair(self):
        fixed = {(0, 1, 1): 'guildrow'}
        plan, _ = cat.place(['vaults'], 3, 3, floors=2, fixed=fixed)
        self.assertEqual(plan[(0, 1, 1)], 'guildrow')
        cell = [c for c, k in plan.items() if k == 'vaults'][0]
        self.assertEqual(cat.distance(cell, (0, 1, 1)), 1)


if __name__ == '__main__':
    unittest.main()
