import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.423 (the owner, 2026-12-22 22:44): "has a well not been built in this fort?" - waits that can end, and trial shafts."""
import json
import unittest
from types import SimpleNamespace

import fortress_probe as fp
import fortress_watchdog as fw

SNAP = {'save': 's', 'site': 1, 'year': 286, 'tick': 370000, 'citizens': 53}


def fort(mine='breached', **well):
    skills = {'quarry': {'status': 'quarried', 'plan': {'quarry_z': 44, 'mine_z': 38, 'start': {'x': 1, 'y': 1, 'z': 45}}},
              'rooms': {'rooms': {'mine1': {'status': mine}}}, 'well': dict({'status': 'waiting_mine'}, **well)}
    events, answers, sent = [], [], []

    def run(kind, code):
        sent.append(code)
        return 'PROBE_RESULT:' + json.dumps(answers.pop(0))
    c = SimpleNamespace(a={'skills': skills}, steward=SimpleNamespace(_run=run),
                        loop=SimpleNamespace(event=lambda k, **d: events.append((k, d)), save=lambda: None))
    return c, skills, events, answers


def at(day):
    return dict(SNAP, tick=1000 + day * 1200)


class Probe(unittest.TestCase):
    def setUp(self):
        self.idle, fp.idle = fp.idle, lambda c: False

    def tearDown(self):
        fp.idle = self.idle

    def test_the_mine_is_waited_for_only_while_it_goes_deeper(self):
        for mine, goes in (('breached', False), ('flooded', False), ('digging', True), ('done', True), (None, True)):
            self.assertEqual(fp.mine_goes_on(fort(mine)[1]), goes, mine)
        self.assertFalse(fp.wanted(fort('digging')[1]))
        self.assertTrue(fp.wanted(fort()[1]))
        self.assertFalse(fp.wanted(fort(plan={'kind': 'tunnel'})[1]))
        self.assertFalse(fp.wanted(fort(status='working')[1]))
        self.assertGreaterEqual(fp.floor_of(fort()[1]), 40)      # The cavern lies under Hallcages' mine at level 38.

    def test_a_shaft_goes_down_until_the_rock_is_wet(self):
        c, skills, events, answers = fort()
        answers += [{'shaft': {'x': 72, 'y': 60, 'top': 47}}, {'marked': 47}, {'deepest': 46},
                    {'deepest': 40, 'ended': 'the cavern lies below'}, {'shaft': {'x': 48, 'y': 12, 'top': 47}},
                    {'deepest': 45, 'aquifer': {'x': 49, 'y': 12, 'z': 45}}]
        said = [fp.step(c, at(d)) for d in range(6)]
        self.assertEqual([e[0] for e in events], ['probe_begun', 'probe_dry', 'probe_begun', 'aquifer_found'])
        self.assertIn('trial shaft 2 met wet rock', said[-1])
        plan = skills['well']['plan']
        self.assertEqual((plan['kind'], plan['start'], plan['explore']['bottom'], len(plan['explore']['watch'])),
                         ('tunnel', {'x': 48, 'y': 12, 'z': 47}, 45, 3))
        self.assertIsNone(fp.step(c, at(9)))

    def test_a_shaft_nobody_digs_is_left_and_the_search_ends(self):
        c, skills, events, answers = fort()
        import fortress_autonomy as fa
        sent, quote = [], fa.lua_string
        fa.lua_string = lambda text: sent.append(json.loads(text)['drop']) or quote(text)
        self.addCleanup(setattr, fa, 'lua_string', quote)
        answers += [{'shaft': {'x': 72, 'y': 60, 'top': 47}}, {'marked': 47}, {'ended': 'nobody dug it any deeper'}, {'none': True}]
        for day in (0, 1, 14, 15):
            last = fp.step(c, at(day))
        self.assertEqual(sent, [False, False, True, False])
        self.assertIn('1 trial shafts found no aquifer', last)
        self.assertFalse(fp.looking(skills))
        self.assertFalse(fp.wanted(skills))

    def test_a_wait_of_a_season_is_a_stall(self):
        c, skills, events, answers = fort()
        dog, said = fw.Watchdog(c), []
        dog.report = lambda k, now, text: said.append(text) or text
        for day in (0, 40, 83):
            dog.services(day * 1200)
        self.assertEqual(said, [])
        dog.services(90 * 1200)
        self.assertEqual(len(said), 1)


if __name__ == '__main__':
    unittest.main()
