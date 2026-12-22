"""The apiary (0.100.363): stone hives made by the craftsdwarf, placed round a room, every other one gathered."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_floorplans as fp
import fortress_rooms as fr
import fortress_stocks as fs


class FakeFloor:
    z = 128

    def at(self, x, y):
        return {'x': x, 'y': y, 'z': self.z}

    def inside(self, s):
        return [self.at(x, y) for x, y in s['tiles']]

    def way(self, s):
        return [self.at(*s['door'])]


class ApiaryTest(unittest.TestCase):
    def test_hives_round_the_walls_half_gathered(self):
        s = {'tiles': [(x, y) for x in range(5) for y in range(5)], 'door': (2, 5)}
        rec = fp.apiary_record(FakeFloor(), s, {'city': True})
        hives = [f for f in rec['furniture'] if f['type'] == 'Hive']
        self.assertEqual(rec['name'], 'city_apiary')
        self.assertEqual(len(hives), 8)
        self.assertEqual(sum(1 for h in hives if h['gather']), 4)
        self.assertFalse([f for f in rec['furniture'] if f['type'] == 'NestBox'])
        self.assertEqual(rec['furniture'][0]['type'], 'Door')

    def test_wanted_only_with_a_hive_in_store(self):
        self.assertTrue(fr.apiary_wanted({'stocks': {'free': {'hive': 1}}}))
        self.assertFalse(fr.apiary_wanted({'stocks': {'free': {}}}))

    def test_hives_are_a_stone_stock_of_the_craftsdwarf(self):
        stock = [x for x in fs.STOCKS if x['key'] == 'hive'][0]
        self.assertEqual(stock['items'], ['TOOL:ITEM_TOOL_HIVE'])
        self.assertEqual(fs.SHOPS['hive'], 'stonecrafter')
        lua = (_pl.Path(__file__).resolve().parent.parent / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
        self.assertIn("hive={ws=W.Craftsdwarfs,job='MakeTool',tool='ITEM_TOOL_HIVE',item='BOULDER'}", lua)

    def test_built_hives_take_colonies(self):
        lua = (_pl.Path(__file__).resolve().parent.parent / 'lua' / 'rooms.lua').read_text(encoding='utf-8')
        self.assertIn("b.hive_flags.do_install=true", lua)


if __name__ == '__main__':
    unittest.main()
