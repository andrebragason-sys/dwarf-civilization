import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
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


class BeastLookTest(unittest.TestCase):
    DESCRIPTIONS = {
        'Ovus': 'A great scaly assassin bug. It has a knobby shell and it squirms and fidgets. Its dark green scales are blocky and set far apart. Beware its deadly blood!',
        'Nire Raniyapife': 'A huge quadruped composed of vomit. It has a curling trunk and it squirms and fidgets. Beware its poisonous sting!',
        'Mukcausa Oshgeth': 'An enormous mantis composed of clear glass. It has a curling trunk and it appears to be emaciated. Beware its webs!',
        'Dusak Löbordushig': 'A gigantic blob composed of salt. It has wings and it squirms and fidgets. Beware its webs!',
        'Twin A': 'A huge blob composed of salt. It has wings. Beware its webs!',
        'Twin B': 'A huge blob composed of salt. It has wings. Beware its webs!'}

    def looks(self):
        import fortress_beastlook as bl
        return bl.unique([bl.look(t, n) for n, t in self.DESCRIPTIONS.items()])

    def test_read_from_the_description(self):
        lk = {l['name']: l for l in self.looks()}
        self.assertEqual(lk['Ovus']['plan'], 'insect')
        self.assertIn('shell', lk['Ovus']['parts'])
        self.assertEqual(lk['Ovus']['cover'], 'scales')
        self.assertEqual(lk['Nire Raniyapife']['plan'], 'quadruped')
        self.assertIn('trunk', lk['Nire Raniyapife']['parts'])
        self.assertEqual(lk['Mukcausa Oshgeth']['plan'], 'mantis')
        self.assertTrue(lk['Mukcausa Oshgeth']['thin'])
        self.assertEqual(lk['Dusak Löbordushig']['plan'], 'blob')
        self.assertIn('webs', lk['Dusak Löbordushig']['beware'])

    def test_no_two_alike(self):
        import fortress_beastlook as bl
        looks = self.looks()
        self.assertEqual(len({bl.signature(l) for l in looks}), len(looks))
        images = set()
        for lk in looks:
            c = fp.Canvas(1)
            bl.draw(c, lk)
            images.add(str(c.px))
        self.assertEqual(len(images), len(looks))

    def test_same_beast_same_look_every_time(self):
        import fortress_beastlook as bl
        a, b = fp.Canvas(1), fp.Canvas(1)
        bl.draw(a, bl.look(self.DESCRIPTIONS['Ovus'], 'Ovus'))
        bl.draw(b, bl.look(self.DESCRIPTIONS['Ovus'], 'Ovus'))
        self.assertEqual(a.px, b.px)

    def test_prompt_uses_the_games_words(self):
        import fortress_beastlook as bl
        looks = {l['name']: l for l in self.looks()}
        scene = {'outside': False, 'tick': 0, 'beasts': [{'name': 'Ovus', 'race': 'FORGOTTEN_BEAST_1'}]}
        text = fortress_scene.prompt('beast', scene, LAND, 'x', {'looks': looks})
        self.assertIn('scaly assassin bug', text)
        self.assertIn('deadly blood', text)
        fortress_scene.draw('beast', scene, LAND, {'looks': looks})


if __name__ == '__main__':
    unittest.main()
