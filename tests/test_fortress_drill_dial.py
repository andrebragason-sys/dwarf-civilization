import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
import fortress_drill as fd


class DrillDialTest(unittest.TestCase):
    def test_wanted(self):
        self.assertEqual(fd.wanted(125, 0, 0), 0)
        self.assertEqual(fd.wanted(125, 13, 0), 1)
        self.assertEqual(fd.wanted(125, 0, 13), 1)
        self.assertEqual(fd.wanted(125, 21, 0), 2)
        self.assertEqual(fd.wanted(125, 63, 5), 3)

    def test_up_at_once_down_a_step_at_a_time(self):
        m = {}
        self.assertEqual(fd.intensity(m, 125, 63, 0, 1000)['name'], 'all rest')
        self.assertEqual(fd.intensity(m, 125, 0, 0, 1100)['name'], 'all rest')  # Too soon to ease.
        self.assertEqual(fd.intensity(m, 125, 0, 0, 1000 + fd.EASE_SECONDS)['name'], 'volunteers rest')
        self.assertEqual(fd.intensity(m, 125, 0, 0, 1000 + 2 * fd.EASE_SECONDS)['name'], 'light')
        self.assertEqual(fd.intensity(m, 125, 40, 0, 1000 + 2 * fd.EASE_SECONDS + 1)['name'], 'all rest')


    def test_one_squad_of_volunteers_more_than_there_are(self):
        """0.100.449."""
        import fortress_bottleneck as fb
        from types import SimpleNamespace
        c = SimpleNamespace(a={'skills': {'defence': {'last': {'volunteers': {'squads': 2}}}, 'moods': {'last': {'citizens': 110}}}})
        fb.drill_squad(c, 'MartialTraining')
        self.assertEqual(c.a['skills']['defence']['volunteers_extra'], 3)
        c.a['skills']['moods']['last']['citizens'] = 50
        fb.drill_squad(c, 'MartialTraining')
        self.assertEqual(c.a['skills']['defence']['volunteers_extra'], 2)
        lua = (_pl.Path(fd.__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        self.assertNotIn('labors.MINE or u.status.labors.BREWER', lua)

    def test_ten_at_the_door_open_another_squad(self):
        """0.100.450."""
        from fortress_skills import volunteers_wanted
        last = lambda **v: {'last': {'volunteers': v}}
        self.assertEqual(volunteers_wanted(last(squads=2, members=20, wanting=24), 110), 3)
        self.assertEqual(volunteers_wanted(last(squads=2, members=17, wanting=24), 110), 2)     # empty places first
        self.assertEqual(volunteers_wanted(last(squads=4, members=40, wanting=24), 110), 4)     # one for every 25 at most
        self.assertEqual(volunteers_wanted(last(squads=3, members=30, wanting=0), 110), 3)      # and what stands is kept
        self.assertEqual(volunteers_wanted({}, 110), 2)

    def test_a_squad_drills_in_its_own_barracks(self):
        """0.100.444: only the first barracks was looked at, and 30 of 55 soldiers never got a drill routine."""
        lua = (_pl.Path(fd.__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        found = lua.index('info.squad_id==squad.id and info.mode.train then assigned=true')
        self.assertLess(found, lua.index('out.barracks_waiting=(out.barracks_waiting or 0)+1'))
        self.assertLess(found, lua.index("r.name=='Staggered training' and squad.cur_routine_idx~=i"))


if __name__ == '__main__':
    unittest.main()
