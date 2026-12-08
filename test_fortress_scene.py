import unittest
import fortress_scene
import fortress_pictures as fp

LAND = {'biome': 'SAVANNA_TEMPERATE', 'surface': {'grass': 50}, 'stone': [{'name': 'siltstone', 'colour': 7}],
        'trees': {'OAK': 4}, 'weather': 'None', 'ever': {'caverns': True}}


class SceneTest(unittest.TestCase):
    def test_prompt_names_only_what_is_there(self):
        scene = {'outside': False, 'tick': 0, 'buildings': {'Table': 2, 'Chair': 3},
                 'dwarves': [{'id': 1, 'name': 'Urist McTest', 'band': 'unhappy',
                              'feeling': {'emotion': 'Grief', 'about': 'Death'}}]}
        text = fortress_scene.prompt('library', scene, LAND, 'x')
        self.assertIn('2 tables', text)
        self.assertIn('3 chairs', text)
        self.assertIn('grief at a death', text)
        self.assertIn('mostly unhappy', text)
        for absent in ('wall', 'flag', 'cloud', 'squad', 'bookcase', 'Water'):
            self.assertNotIn(absent, text)

    def test_outside_without_weather_has_no_clouds_or_rain(self):
        scene = {'outside': True, 'tick': 0, 'buildings': {'Hatch': 1}, 'floor': {'GRASS_LIGHT': 9}}
        text = fortress_scene.prompt('portrait', scene, LAND, 'x')
        self.assertNotIn('falling', text)
        self.assertNotIn('Trees', text)  # None near the gate in this reading.
        fortress_scene.draw('portrait', scene, LAND)

    def test_draw_counts_dwarves(self):
        scene = {'outside': False, 'tick': 0, 'dwarves': [{'id': i, 'name': 'D%d' % i} for i in range(3)]}
        fortress_scene.draw('followed', scene, LAND)

    def test_beast_not_in_sight_waits(self):
        self.assertEqual(fp.scene_place('beast', 'beast:Ovus, Forgotten Beast', {'beast': 'Ovus, Forgotten Beast'}, {}),
                         {'name': 'Ovus', 'radius': 14})

    def test_landscape_has_no_clouds_in_clear_weather(self):
        c = fp.Canvas(1)
        calls = []
        c.cloud = lambda *a, **k: calls.append(a)
        fp.landscape(c, fp.land_look(LAND, 0))
        self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()
