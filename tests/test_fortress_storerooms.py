import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.425: goods with nowhere to go get a storeroom in the main fortress where the mine has no side room to give."""
import unittest
from types import SimpleNamespace

import fortress_quarter as fq
import fortress_rooms as rooms
import fortress_storage as fs

LOOSE = {'ammo': 21, 'armor': 188, 'bars_blocks': 1797, 'cloth': 5, 'finished_goods': 382, 'food': 587, 'furniture': 691, 'wood': 317}


def skills(**given):
    return {'rooms': {'quarter_mode': True, 'store_rooms': given, 'rooms': {'deep_hall': {'status': 'done'}, 'mine1': {'status': 'breached'}}},
            'storage': {'kinds': {'food': {'tiles': 9, 'free': 0}}, 'loose': LOOSE}, 'quarry': {'status': 'done', 'plan': {'quarry_z': 44}}, 'core': {'status': 'ready'}}


class Storerooms(unittest.TestCase):
    def test_food_first_then_what_lies_about_most(self):
        s = skills()
        self.assertEqual(fs.quarter_store(s), ('store1', 'food'))
        s['rooms']['store_rooms'] = {'store1': 'food'}
        self.assertEqual(fs.quarter_store(s), ('store2', 'bars_blocks'))
        s['rooms']['store_rooms']['store2'] = 'bars_blocks'
        self.assertIsNone(fs.quarter_store(s))                         # two at a time
        s['rooms']['rooms'].update(store1={'status': 'done'}, store2={'status': 'done'})
        s['storage']['kinds']['food'] = {'tiles': 60, 'free': 30}
        self.assertEqual(fs.quarter_store(s), ('store3', 'bars_blocks'))   # 1797 among two is still the most
        s['storage']['kinds'].update({k: {'tiles': 60, 'free': 30} for k in fs.KINDS})
        self.assertIsNone(fs.quarter_store(s))

    def test_a_mine_with_galleries_keeps_its_storerooms(self):
        s = skills()
        s['rooms']['rooms']['mine1']['status'] = 'done'
        self.assertIsNone(fs.quarter_store(s))

    def test_small_goods_without_a_pile_share_a_roomy_one(self):
        """0.100.442."""
        memory = {'kinds': {'armor': {'tiles': 90, 'free': 81}, 'food': {'tiles': 9, 'free': 0}},
                  'loose': {'armor': 31, 'weapons': 16, 'ammo': 42, 'leather': 3, 'food': 300, 'wood': 298}}
        self.assertEqual(fs.pileless(memory), ['ammo', 'weapons'])       # food and wood never share; three hides can wait
        sent, told = [], []
        c = SimpleNamespace(steward=SimpleNamespace(_run=lambda *a: sent.append(a[1]) or 'SHARE_RESULT:{"shared":{"ammo":34,"weapons":34},"free":81}'),
                            loop=SimpleNamespace(event=lambda k, **d: told.append((k, d))))
        self.assertEqual(fs.share_piles(c, {'save': 's', 'site': 1}, memory), ['ammo', 'weapons'])
        self.assertIn('SHARE_RESULT', sent[0])
        self.assertEqual(told[0][0], 'piles_shared')

    def test_no_food_pile_is_laid_through_the_slow_lists(self):
        """0.100.443: DFHack's food settings held the game 70 seconds at every reading."""
        lua = (fs.ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8')
        self.assertEqual(lua.count("blueprint('place',"), 2)             # both inside lay_pile
        body = lua[lua.index('local function lay_pile'):lua.index('local function zone_at')]
        self.assertEqual(body.count("blueprint('place',"), 2)
        self.assertEqual(lua.count('lay_pile('), 3)
        self.assertNotIn('import_settings', lua)

    def test_a_storeroom_with_no_place_stops_the_asking(self):
        s = skills(store1='food')
        s['rooms']['unplaced'] = ['store1']
        self.assertIsNone(fs.quarter_store(s))

    def test_the_room_is_one_stockpile_and_is_wanted(self):
        memory = {'quarter': {'levels': [], 'given': {}, 'cores': True}, 'store_rooms': {'store1': 'food', 'store2': 'bars_blocks'}}
        q = fq.quarter_of(memory)
        for n in ('deep_hall', 'store1', 'store2'):
            self.assertTrue(q.give(n, lambda k: ('A', 't', 'L')))
        recs = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)
        self.assertEqual([recs[n]['stockpiles'][0]['code'] for n in ('store1', 'store2')], ['f', 'b'])
        pile = recs['store1']['stockpiles'][0]
        self.assertGreaterEqual(pile['w'] * pile['h'], 20)
        s = skills(store1='food', store2='bars_blocks')
        c = SimpleNamespace(a={'skills': s}, loop=SimpleNamespace(event=lambda *a, **k: None))
        want = rooms.wanted(c, {'citizens': 53}, s['rooms'])
        self.assertLess(want.index('store1'), want.index('store2'))

    def test_no_shaft_beyond_a_tunnel_that_met_the_aquifer(self):
        """0.100.438."""
        import fortress_deep as fd
        s = skills()
        s['rooms']['rooms'].update(deepB0={'status': 'done', 'gallery_dropped': 40}, deepB1={'status': 'digging', 'left': 18})
        self.assertEqual(fd.wet_way(s['rooms']['rooms']), 'deepB0')
        told = []
        c = SimpleNamespace(a={'skills': s}, loop=SimpleNamespace(event=lambda k, **d: told.append(k)))
        want = rooms.wanted(c, {'citizens': 53}, s['rooms'])
        self.assertFalse([n for n in want if fd.is_shaft(n)])
        self.assertEqual((s['rooms']['rooms']['deepB1']['status'], told), ('skipped', ['deep_way_wet']))
        rooms.wanted(c, {'citizens': 53}, s['rooms'])
        self.assertEqual(len(told), 1)

    def test_bedrooms_go_on_as_long_as_the_floors_have_any(self):
        """0.100.441: the names ended at 142 bedrooms."""
        s = skills()
        homes = {n: {'status': 'done', 'slots': 4 * k, 'missing': {}} for n, k in
                 [('homes1', 8), ('homes2', 8)] + [('homes%d' % i, 13) for i in range(3, 9)] +
                 [(a, b) for a, b in (('lower1a', 9), ('lower1b', 10), ('lower2a', 9), ('lower2b', 10), ('lower3a', 9), ('lower3b', 10))]}
        s['rooms']['rooms'].update(homes, **{n: {'status': 'done'} for n in ('cross', 'hall2', 'hall3', 'lower1', 'lower2', 'lower3')})
        c = SimpleNamespace(a={'skills': s}, loop=SimpleNamespace(event=lambda k, **d: None))
        got = rooms.bedrooms_coming(s)
        want = rooms.wanted(c, {'citizens': got}, s['rooms'])
        self.assertIn('homes9', want)
        self.assertNotIn('homes10', want)
        self.assertNotIn('homes9', rooms.wanted(c, {'citizens': got - 40}, s['rooms']))
        s['rooms']['rooms']['homes9'] = {'status': 'done', 'slots': 52, 'missing': {}}
        self.assertIn('homes10', rooms.wanted(c, {'citizens': got + 10}, s['rooms']))


if __name__ == '__main__':
    unittest.main()
