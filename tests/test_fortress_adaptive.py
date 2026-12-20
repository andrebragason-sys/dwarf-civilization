import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.116: the adaptive build order."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_rooms as fr

PLAN = {'start': {'x': 50, 'y': 50, 'z': 100}, 'dir': [1, 0]}


def controller(skills):
    return SimpleNamespace(a={'skills': skills}, dry_run=False, steward=MagicMock(), loop=MagicMock())


class AdaptiveTests(unittest.TestCase):
    def test_progress_is_kept_and_a_still_room_stalls_after_two_days(self):
        m = {}
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 40}, 0)
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 30}, 1000)
        self.assertFalse(fr.stalled(m, 'hall', 1000 + 2399))
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 30}, 3000)   # No progress: the clock is not reset.
        self.assertFalse(fr.stalled(m, 'hall', 1000 + 2400))                 # But one look is not enough.
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 30}, 3400)
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 30}, 3800)
        self.assertTrue(fr.stalled(m, 'hall', 3800))
        fr.note_progress(m, 'hall', {'status': 'digging', 'left': 29}, 3500)   # Progress again.
        self.assertFalse(fr.stalled(m, 'hall', 3600))

    def test_what_the_fort_is_short_of_comes_first(self):
        names = ['tavern', 'homes8', 'farm2', 'gate']
        got = sorted(names, key=lambda n: fr.priority(n, {}, {}, True, False))
        self.assertEqual(got, ['gate', 'homes8', 'tavern', 'farm2'])
        got = sorted(names, key=lambda n: fr.priority(n, {}, {'tavern': {'status': 'digging'}}, False, True))
        self.assertEqual(got, ['tavern', 'gate', 'farm2', 'homes8'])

    def test_a_flooded_room_is_looked_at_again_after_a_month(self):
        c = controller({})
        m = {}
        records = {'mine5': {'status': 'flooded'}, 'dorm2': {'status': 'flooded'}}
        fr.recheck_lost(c, m, records, 100)
        self.assertIn('mine5', records)
        fr.recheck_lost(c, m, records, 100 + fr.RECHECK)
        self.assertNotIn('mine5', records)          # Tried again.
        self.assertIn('dorm2', records)             # Its stand-ins do its job; it stays lost.

    def test_a_stalled_room_gives_its_crew_to_the_next(self):
        c = controller({'core': {'status': 'ready', 'plan': PLAN, 'dorm': {'placed': 8}},
                        'rooms': {'rooms': {'gate': {'status': 'done'}, 'dorm2': {'status': 'digging', 'left': 20}},
                                  'progress': {'dorm2': {'status': 'digging', 'best': 20, 'at': 0, 'still': 3}}}})
        calls = []

        def fake(steward, snapshot, specs, designate):
            calls.append([s['name'] for s in specs])
            return {'rooms': {s['name']: {'status': 'digging', 'left': 20} for s in specs if s['name'] != 'gate'}}
        with patch('fortress_rooms.idle', return_value=False), patch('fortress_rooms.rooms', side_effect=fake):
            fr.step(c, {'year': 1, 'tick': 5000, 'citizens': 18, 'save': 's', 'site': 1})
        self.assertIn('dorm2', calls[0])          # Its marks stay.
        self.assertIn('pantry', calls[0])         # And the crew goes on.
        kinds = [call.args[0] for call in c.loop.event.call_args_list]
        self.assertIn('room_stalled', kinds)

    def test_a_lost_room_holds_nothing_back(self):
        c = controller({'core': {'status': 'ready'}, 'quarry': {'status': 'quarried', 'plan': {'quarry_z': 90}}})
        memory = {'rooms': {'hall2': {'status': 'done'}, 'hall3': {'status': 'flooded'}}}
        want = fr.wanted(c, {'year': 1, 'tick': 0, 'citizens': 30}, memory)
        self.assertIn('foundry', want)            # It waited for hall3 'done'.


if __name__ == '__main__':
    unittest.main()


class BypassTests(unittest.TestCase):
    QP = {'start': {'x': 95, 'y': 86, 'z': 150}, 'quarry_z': 145, 'mine_z': 139}

    def test_levels_below_the_bypass_take_its_stair(self):
        mines = fr.quarter_mines(self.QP, 145, {'level': 4, 'x': 95, 'y': 110})
        self.assertEqual(mines['mine4']['tiles'][0], {'x': 95, 'y': 86, 'z': 145, 'dig': 'DownStair'})
        five = mines['mine5']['tiles']
        self.assertEqual(five[0], {'x': 95, 'y': 110, 'z': 135, 'dig': 'DownStair'})
        self.assertEqual(five[1], {'x': 95, 'y': 110, 'z': 134, 'dig': 'UpStair'})
        self.assertTrue(all(t['z'] == 134 for t in five[2:]))
        self.assertIn({'x': 95, 'y': 111, 'z': 134}, five)

    def test_water_in_the_shaft_starts_a_bypass_from_the_last_dry_level(self):
        plan = fr.quarter_mines(self.QP, 145)
        records = {'mine4': {'status': 'done'}, 'mine5': {'status': 'flooded'}, 'mine6': {'status': 'flooded'}}
        c = controller({})
        c.steward._run.return_value = 'MINE_BYPASS_RESULT:{"best":{"x":95,"y":115,"z":135},"distance":14,"water":9}'
        memory = {}
        said = fr.mine_bypass(c, {'save': 's', 'site': 1}, memory, records, plan)
        self.assertEqual(memory['mine_bypass'], {'level': 4, 'x': 95, 'y': 115, 'distance': 14})
        self.assertNotIn('mine5', records)
        self.assertNotIn('mine6', records)
        self.assertIn('new stair', said)
        self.assertIsNone(fr.mine_bypass(c, {'save': 's', 'site': 1}, memory, {'mine4': {'status': 'done'},
                                                                                  'mine5': {'status': 'flooded'}}, plan))


class DrownedBypassTests(unittest.TestCase):
    def test_a_drowned_bypass_is_given_up_and_another_chosen_away_from_it(self):
        qp = {'start': {'x': 95, 'y': 86, 'z': 150}, 'quarry_z': 145, 'mine_z': 139}
        plan = fr.quarter_mines(qp, 145, {'level': 4, 'x': 95, 'y': 56})
        records = {'mine4': {'status': 'done'}, 'mine5': {'status': 'done', 'aquifer_level': True},
                   'mine6': {'status': 'flooded', 'aquifer_level': True, 'left': 0}, 'mine8': {'status': 'flooded'}}
        c = controller({})
        c.steward._run.return_value = 'MINE_BYPASS_RESULT:{"best":{"x":95,"y":112,"z":135},"distance":20,"water":20}'
        memory = {'mine_bypass': {'level': 4, 'x': 95, 'y': 56}, 'quarter_top': 145, 'quarter_mode': True}
        said = fr.mine_bypass(c, {'save': 's', 'site': 1, 'year': 1, 'tick': 0}, memory, records, plan)
        self.assertEqual(memory['mine_bypass']['y'], 112)
        self.assertEqual(memory['bypass_abandoned'][0]['y'], 56)
        self.assertNotIn('mine8', records)
        self.assertIn('new stair', said)
        import json
        sent = c.steward._run.call_args[0][1]
        import re
        quoted = sent.split('decode(', 1)[1].split(');', 1)[0].strip('"')
        payload = json.loads(bytes(int(d) for d in re.findall(r'\\(\d{3})', quoted)).decode('utf-8'))
        self.assertTrue(payload['tiles'])
        self.assertTrue(all(max(abs(t['x'] - 95), abs(t['y'] - 56)) >= 8 for t in payload['tiles']))
