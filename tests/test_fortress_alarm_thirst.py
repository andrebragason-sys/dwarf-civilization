import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.297: the civilian alarm never keeps dwarves from drink. In Malachite 279 the alarm stayed on for weeks (some
lesser foe always in sight from the open cavern), every drink lay outside the Refuge and Inside burrows, and 176
dwarves of Brassvessels died of thirst."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
PART = DEF.split('0.100.297', 1)[1].split('0.100.177', 1)[0]


class AlarmThirstTest(unittest.TestCase):
    def test_thirsty_or_starving_citizens_are_counted(self):
        self.assertIn('c.thirst_timer>=30000', PART)
        self.assertIn('c.hunger_timer>=60000', PART)

    def test_thirst_comes_before_any_foe(self):
        thirst = PART.index('if #thirsty>0 then')
        serious = PART.index('elseif #targets>0 and serious then')
        dust = PART.index('elseif p.act and next(dusty) then')
        self.assertLess(thirst, serious)
        self.assertLess(serious, dust)
        branch = PART[thirst:serious]
        self.assertIn('alert.clear_alarm()', branch)
        self.assertNotIn('sound_alarm', branch)

    def test_lifted_half_a_day_after_the_last_serious_foe(self):
        self.assertIn('if needed or next(dusty) then st.last_serious=now end', PART)  # 0.100.298: 'needed'
        self.assertIn('now-st.last_serious>=600', PART)
        self.assertIn('(quiet and alarm_on)', PART)

    def test_lesser_foes_alone_do_not_hold_it(self):
        clear = re.search(r'if \(#targets==0 or quiet\) and alarm_on and ok and alert\.can_clear_alarm\(\)', PART)
        self.assertIsNotNone(clear)


if __name__ == '__main__':
    unittest.main()
