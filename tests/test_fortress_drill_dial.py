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


    def test_a_squad_drills_in_its_own_barracks(self):
        """0.100.444: only the first barracks was looked at, and 40 of 55 soldiers never got a drill routine."""
        lua = (_pl.Path(fd.__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        found = lua.index('info.squad_id==squad.id and info.mode.train then assigned=true')
        self.assertLess(found, lua.index('out.barracks_waiting=(out.barracks_waiting or 0)+1'))
        self.assertLess(found, lua.index("r.name=='Staggered training' and squad.cur_routine_idx~=i"))


if __name__ == '__main__':
    unittest.main()
