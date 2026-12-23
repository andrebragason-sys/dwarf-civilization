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
        # 0.100.430: the shafts are over, the eyes stay open.
        answers += [{}, {'aquifer': {'x': 75, 'y': 139, 'z': 38}}]
        self.assertIsNone(fp.step(c, at(21)))
        self.assertIn('met wet rock', fp.step(c, at(27)))
        self.assertEqual(skills['probe']['status'], 'found')

    def test_a_wait_of_a_season_is_a_stall(self):
        c, skills, events, answers = fort()
        dog, said = fw.Watchdog(c), []
        dog.report = lambda k, now, text: said.append(text) or text
        for day in (0, 40, 83):
            dog.services(day * 1200)
        self.assertEqual(said, [])
        dog.services(90 * 1200)
        self.assertEqual(len(said), 1)

    def test_a_shaft_dug_a_level_a_look_is_moving(self):
        """0.100.428: the lake's shaft was given up two levels above the water."""
        c, skills, events, answers = fort(status='digging_pit', plan={'kind': 'lake'}, last={'stage': 2, 'remaining': 1})
        dog, said = fw.Watchdog(c), []
        dog.report = lambda k, now, text: said.append(text) or text
        for day in range(0, 60, 5):
            skills['well']['last'] = {'stage': 2 + day // 5, 'remaining': 1}
            dog.services(day * 1200)
        self.assertEqual(said, [])
        dog.services(80 * 1200)
        self.assertEqual(len(said), 1)

    def test_a_well_over_a_lake_does_not_end_the_search(self):
        """0.100.427 (the owner, 2026-12-23 00:02: "it should do both")."""
        lake = {'kind': 'lake', 'start': {'x': 95, 'y': 130, 'z': 39}, 'well': {'x': 76, 'y': 130, 'z': 39}, 'hatch': {'x': 75, 'y': 130, 'z': 39}}
        c, skills, events, answers = fort(status='digging_access', approach='lake', plan=lake)
        self.assertTrue(fp.wanted(skills))
        answers += [{'shaft': {'x': 48, 'y': 12, 'top': 47}}, {'deepest': 45, 'aquifer': {'x': 49, 'y': 12, 'z': 45}}]
        fp.step(c, at(0))
        said = fp.step(c, at(1))
        self.assertIs(skills['well']['plan'], lake)        # the well begun is finished
        self.assertIn('met wet rock', said)
        self.assertEqual(skills['probe']['status'], 'found')

    def test_wet_rock_met_by_any_digging_ends_the_search(self):
        c, skills, events, answers = fort(status='digging_pit', approach='lake', plan={'kind': 'lake'})
        answers += [{'aquifer': {'x': 75, 'y': 139, 'z': 38}}]
        self.assertIn('the miners met wet rock at 75,139', fp.step(c, at(0)))
        self.assertEqual((skills['probe']['status'], skills['probe']['tried'], skills['well']['plan']), ('found', [], {'kind': 'lake'}))

    def test_rooms_the_wells_corridor_runs_through_are_given_to_nobody(self):
        import fortress_quarter as fq
        c, skills, events, answers = fort()
        memory = skills['rooms']
        memory.update(quarter_top=44, quarter={'levels': [], 'given': {}, 'cores': True})
        q = fq.quarter_of(memory)
        self.assertTrue(q.give('deep_hall', lambda k: ('A', 't', 'L')))
        slot = q.slots(0)[0]
        from fortress_levelplan import to_map
        import fortress_rules
        skills['quarry']['plan']['start'] = {'x': 112, 'y': 119, 'z': 46}
        t = to_map(q.grid(0), {'x': 112, 'y': 119, 'z': 46}, 44)(*slot['tiles'][0])
        c.steward._run = lambda k, code: 'LAKE_RESULT:' + json.dumps({'lake': {'stages': [[dict(t, dig='Default')]]}})
        size, fortress_rules.MAP_W = fortress_rules.MAP_W, 240
        self.addCleanup(setattr, fortress_rules, 'MAP_W', size)
        fp.lake(c, SNAP)
        self.assertIn([0, slot['id']], memory['quarter']['spoiled'])
        self.assertIn(slot['id'], fq.quarter_of(memory).taken(0))


if __name__ == '__main__':
    unittest.main()
