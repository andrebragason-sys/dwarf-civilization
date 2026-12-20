import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import pathlib
import tempfile
import unittest

import fortress_pictures as fp


class PictureTests(unittest.TestCase):
    def test_tone_takes_saturation_down_except_special(self):
        red = (220, 30, 30)
        toned = fp.tone(red)
        self.assertLess(max(toned) - min(toned), max(red) - min(red))
        self.assertEqual(fp.tone(red, special=True), red)

    def test_every_scene_draws_a_png(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            for kind in fp.SCENES:
                line = fp.make(d, kind, {'beast': 'Ovus, Forgotten Beast', 'soldiers': 9, 'where': 'cavern', 'child': True,
                                         'blood': True}, 'caption', year=260, tick=5)
                data = (d / line['file']).read_bytes()
                self.assertTrue(data.startswith(b'\x89PNG'))
            self.assertEqual(len((d / 'pictures.jsonl').read_text(encoding='utf-8').splitlines()), len(fp.SCENES))

    def test_the_land_decides_the_scene(self):
        land = {'biome': 'SAVANNA_TEMPERATE', 'region': {'rainfall': 23, 'temperature': 33},
                'surface': {'GRASS_LIGHT': 145, 'TREE': 900, 'WATER': 18, 'STONE': 40},
                'surface_z': {'low': 142, 'mid': 144, 'high': 147}, 'trees': {'APPLE': 30, 'OAK': 20},
                'fungus': {'TOWER_CAP': 14}, 'stone': [{'id': 'SILTSTONE', 'colour': 6, 'count': 300}],
                'ever': {'caverns': [261, 1]}, 'weather': 'None'}
        look = fp.land_look(land, 0)
        self.assertNotEqual(look['relief'], 'mountains')   # No stock mountain on gently rolling savanna.
        self.assertTrue(look['caverns'] and look['water'] > 0)
        self.assertFalse(fp.land_look(dict(land, biome='MOUNTAIN'), 0)['relief'] != 'mountains')
        self.assertTrue(fp.land_look(dict(land, biome='TUNDRA'), 3)['snow'])
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / 'land.json').write_text(fp.json.dumps(land), encoding='utf-8')
            for kind in fp.SCENES:
                line = fp.make(d, kind, {'beast': 'Ovus, Forgotten Beast', 'soldiers': 9, 'where': 'cavern'}, 'c',
                               year=261, tick=5)
                self.assertTrue((d / line['file']).read_bytes().startswith(b'\x89PNG'))

    def test_moments(self):
        skills = {'defence': {'squad': {'members': 40}, 'last': {'threats': [], 'shut_out': [{'name': 'Ovus, Forgotten Beast', 'kind': 'great beast'}]}},
                  'follow': {'people': {'7': {'name': 'Alath, Dwarven Child', 'child': True, 'reasons': ['a child who has killed (Zefon)']}}}}
        found = fp.moments(skills, {'year': 260, 'tick': 200000}, {})
        kinds = {k for _, k, _, _, _ in found}
        self.assertEqual(kinds, {'beast', 'followed'})
        self.assertEqual(fp.moments(skills, {'year': 260, 'tick': 200000}, {'done': [k for k, *_ in found]}), [])


if __name__ == '__main__':
    unittest.main()
