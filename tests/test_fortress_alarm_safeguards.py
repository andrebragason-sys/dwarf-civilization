import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.298 (owner 2026-12-20 17:10): the alarm only while a foe can reach the civilians, never longer than two days,
and drink and food inside the Refuge, after 176 dwarves of Brassvessels died of thirst under an alarm that never ended."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
REF = (ROOT / 'lua' / 'refuge.lua').read_text(encoding='utf-8')
PART = DEF.split('0.100.298 (owner', 1)[1].split('0.100.177', 1)[0]


class AlarmNeededTest(unittest.TestCase):
    def test_needed_only_when_a_foe_can_reach_the_civilians(self):
        self.assertIn("local needed=#targets>0 and serious and (civ_near or at_hand or (outdoor and (civ_out>0 or "
                      "not hatch.door_flags.forbidden)))", PART)
        self.assertIn('dx<=25 and dy<=25 and dz<=6 and within(u.pos)', PART)

    def test_soldiers_do_not_count_as_civilians(self):
        self.assertGreaterEqual(PART.count('(not c.military or c.military.squad_id<0)'), 2)

    def test_sounded_only_when_needed_and_lifted_when_safe(self):
        branch = PART.split('elseif #targets>0 and serious then', 1)[1].split('elseif p.act and next(dusty)', 1)[0]
        self.assertIn('if needed and not held then', branch)
        self.assertIn('elseif alarm_on and (held or quiet) and ok and alert.can_clear_alarm() then', branch)
        self.assertLess(branch.index('sound_alarm'), branch.index('clear_alarm'))

    def test_never_more_than_two_days(self):
        self.assertIn('if alarm_on and now-st.alarm_since>=2400 then st.hold_until=now+1200 end', PART)
        self.assertIn('local held=st.hold_until and now<st.hold_until and not at_hand', PART)
        dust = PART.split('elseif p.act and next(dusty) then', 1)[1][:400]
        self.assertTrue(dust.lstrip().split('\n', 2)[1].strip().startswith('if held then'))

    def test_thirst_still_first(self):
        self.assertLess(PART.index('if #thirsty>0 then'), PART.index('elseif #targets>0 and serious then'))


class RefugeCellarTest(unittest.TestCase):
    def test_drink_and_food_piles_and_wells_join_the_refuge(self):
        part = REF.split('-- 1b. The cellar', 1)[1].split('local food,drink,beds', 1)[0]
        self.assertIn('df.global.world.items.other.DRINK', part)
        self.assertIn('df.global.world.items.other.ANY_GOOD_FOOD', part)
        self.assertIn('df.building_type.Stockpile', part)
        self.assertIn('dfhack.buildings.containsTile(b,x,y)', part)
        self.assertIn('df.building_type.Workshop', part)   # drink waiting at the still
        self.assertIn('df.global.world.buildings.other.WELL', part)
        self.assertIn('not f.outside', part)   # only under the roof of the hold
        self.assertIn('if p.act then dfhack.burrows.setAssignedTile(refuge,pos,true) end', part)


if __name__ == '__main__':
    unittest.main()
