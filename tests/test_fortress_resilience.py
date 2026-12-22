import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.96: the harness finds another way when the first fails (Raptorpicks' collapse)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_resilience as fr
import fortress_skills as fs
import fortress_tribunal as ft


class Loop:
    def __init__(self, directory):
        self.events, self.directory = [], Path(directory)

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class Ladders(unittest.TestCase):
    def test_no_drink_and_no_well_asks_for_open_water(self):
        state = {'drink': 0, 'food': 500, 'dwellers': 90, 'working_wells': 0, 'zones': {'water': 0, 'fishing': 0}}
        self.assertEqual(fr.rungs(state), {'water_zone': True})

    def test_a_working_well_or_a_zone_already_made_is_enough(self):
        self.assertEqual(fr.rungs({'drink': 0, 'food': 500, 'dwellers': 90, 'working_wells': 1,
                                   'zones': {'water': 0, 'fishing': 0}}), {})
        self.assertEqual(fr.rungs({'drink': 0, 'food': 500, 'dwellers': 90, 'working_wells': 0,
                                   'zones': {'water': 1, 'fishing': 0}}), {})

    def test_short_food_asks_for_fishing_counting_residents(self):
        state = {'drink': 900, 'food': 120, 'citizens': 38, 'dwellers': 92, 'working_wells': 1,
                 'zones': {'water': 0, 'fishing': 0}}
        self.assertEqual(fr.rungs(state), {'fishing': True})       # 120 is enough for 38, not for 92.


class Threats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_an_openly_named_necromancer_is_found_out_once(self):
        threats = [{'id': 13569, 'name': 'Tirist Langgudushrir "Shinquakes", mayor necromancer', 'role': 'necromancer', 'citizen': True}]
        self.assertEqual(fr.reveal_open(self.dir, threats, 256, 100), ['13569'])
        self.assertEqual(fr.reveal_open(self.dir, threats, 256, 200), [])
        data = json.loads((self.dir / 'revelations.json').read_text(encoding='utf-8'))
        self.assertEqual(data['revealed']['13569']['role'], 'necromancer')
        self.assertIn(13569, fr.unfit({}, self.dir))

    def test_no_office_for_the_unfit_and_an_unfit_holder_is_replaced(self):
        state = {'offices': [{'code': 'SHERIFF', 'holder': {'id': 13569},
                              'candidates': [{'id': 13569, 'name': 'Tirist, sheriff necromancer', 'score': 90},
                                             {'id': 7, 'name': 'Urist, miner', 'score': 40}]},
                             {'code': 'MANAGER', 'holder': None,
                              'candidates': [{'id': 9, 'name': 'Zas, mayor necromancer', 'score': 80},
                                             {'id': 8, 'name': 'Kib, clerk', 'score': 10}]}]}
        self.assertEqual(fs.choose_officers(state, 60, {13569}), {'SHERIFF': 7, 'MANAGER': 8})
        self.assertEqual(fs.choose_officers(state, 60), {'MANAGER': 8})   # Named a necromancer: never chosen.

    def test_the_proclamation_sends_away_necromancers_too(self):
        revealed = {'5': {'role': 'necromancer'}, '6': {'role': 'agent'}, '7': {'role': 'vampire'}}
        seen = {k: {'alive': True, 'citizen': True} for k in revealed}
        self.assertEqual(ft.proclaimed_exiles([5, 6, 7], revealed, seen, {}), [5, 7])


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = SimpleNamespace(a={'skills': {}}, loop=Loop(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_stall_reported_once_changes_nothing_again_it_escalates_once(self):
        self.assertIsNone(fr.escalate(self.c, 'service:trade', 1, 'trade has not moved'))
        # 0.100.121: seen again, the playbook's first way round is taken; meanwhile nothing more is said.
        self.assertIn('Way round stall', fr.escalate(self.c, 'service:trade', 2, 'trade has not moved'))
        self.assertIsNone(fr.escalate(self.c, 'service:trade', 3, 'trade has not moved'))

    def test_a_stuck_well_rule_gives_up_when_no_well_house_can_be_dug(self):
        said = fr.escalate(self.c, 'service:well', 2, 'a mechanism needs hard stone')
        self.assertIn('gives up', said)
        self.assertEqual(self.c.a['skills']['well']['status'], 'exhausted')

    def test_idle_digging_wants_more_miners_each_time(self):
        fr.escalate(self.c, 'digging', 2, 'nobody has dug')
        fr.escalate(self.c, 'digging', 3, 'nobody has dug')
        self.assertEqual(self.c.a['skills']['resilience']['extra_miners'], 4)


class AutosaveGuard(unittest.TestCase):
    def test_the_save_name_is_no_longer_compared(self):
        import fortress_ai
        seen = {}

        class S(fortress_ai.Steward):
            def __init__(self):
                pass

        s = S()
        s.use_bridge = False
        s.interface_lock = __import__('threading').Lock()

        def fake_run(args, **kw):
            seen['code'] = args[-1]
            return SimpleNamespace(returncode=0, stdout='ok', stderr='')
        real = fortress_ai.subprocess.run
        fortress_ai.subprocess.run = fake_run
        s.exe, s.game = 'dfhack-run', '.'
        try:
            s._run('lua', 'if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error() end')
        finally:
            fortress_ai.subprocess.run = real
        self.assertNotIn('save_dir~=p.save', seen['code'])
        self.assertIn('site_id~=p.site', seen['code'])


if __name__ == '__main__':
    unittest.main()


class Floods(unittest.TestCase):
    """0.100.99: Safetytrumpets drowned when a corridor ran beneath a brook."""

    def controller(self, tmp, skills):
        steward = SimpleNamespace(_run=lambda kind, code: 'WATER_WATCH_INSTALLED')
        return SimpleNamespace(a={'skills': skills}, loop=Loop(tmp), steward=steward)

    def test_a_flood_is_told_and_the_well_surveys_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = {'rooms': {'rooms': {'office1': {'status': 'flooded'}, 'office2': {'status': 'flooded'},
                                          'gate': {'status': 'done'}}},
                      'well': {'status': 'exploring_down', 'approach': 'tunnel', 'plan': {'kind': 'tunnel'}, 'checked_at': 5}}
            c = self.controller(tmp, skills)
            memory = {}
            words = fr.flood_watch(c, skills, memory, {'water_watch': {'cleared': 0}})
            self.assertTrue(any('Flood' in w for w in words))
            self.assertEqual(skills['well']['status'], 'unplanned')
            self.assertNotIn('plan', skills['well'])
            self.assertEqual(fr.flood_watch(c, skills, memory, {'water_watch': {'cleared': 0}}), [])  # Told once.

    def test_watch_installed_when_missing_and_its_takings_told(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self.controller(tmp, {})
            memory = {}
            fr.flood_watch(c, {}, memory, {'water_watch': False})
            self.assertIn('water_watch_installed', [e[0] for e in c.loop.events])
            words = fr.flood_watch(c, {}, memory, {'water_watch': {'cleared': 6, 'recent': []}})
            self.assertTrue(any('6 tiles' in w for w in words))

    def test_over_water_is_taken_without_asking(self):
        self.assertEqual(fs.APPROACHES[0], 'over_water')

    def test_watch_script_guards_beneath_and_beside(self):
        src = (Path(__file__).resolve().parent.parent / 'lua' / 'water_watch.lua').read_text(encoding='utf-8')
        self.assertIn("'beneath surface water'", src)
        self.assertIn('Channel', src)
        for m in ('BROOK', 'RIVER', 'POOL', 'FROZEN_LIQUID'):
            self.assertIn(m, src)


class DrinkGuard(unittest.TestCase):
    """0.100.100: Latesmith died of thirst with no still and ten migrants taken in."""

    def test_no_still_forces_the_core_rule_and_holds_migrants(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = {'supply': {'last': {'still': False}}, 'core': {'checked_at': 5}}
            c = SimpleNamespace(a={'skills': skills}, loop=Loop(tmp))
            memory = {}
            words = fr.drink_guard(c, skills, memory, {'drink': 3, 'dwellers': 10, 'working_wells': 0}, True)
            self.assertNotIn('checked_at', skills['core'])
            self.assertEqual(memory['migrant_hold'], 10)
            self.assertTrue(any('still' in w for w in words) and any('migrants' in w for w in words))
            words = fr.drink_guard(c, skills, memory, {'drink': 30, 'dwellers': 10, 'working_wells': 0}, False)
            self.assertNotIn('migrant_hold', memory)

    def test_core_wants_a_still_from_the_start(self):
        import fortress_core as fc
        c = SimpleNamespace(a={'skills': {}})
        self.assertEqual(fc.wanted_workshops(c, {'citizens': 7, 'supplies': {'DRINK': 60}})[0], 'still')

    def test_tunnel_dropped_after_two_dry_tries(self):
        src = (Path(__file__).resolve().parent.parent / 'harness' / 'fortress_skills.py').read_text(encoding='utf-8')
        self.assertIn('two tunnels found no aquifer', src)

    def test_a_tunnel_never_dug_proves_nothing(self):
        """0.100.388: Hallcages stands over a light aquifer; two tunnels the stuck ledger gave up on had 'found none'."""
        import fortress_skills as fs
        from unittest.mock import patch
        gave = {'approach': 'tunnel', 'outcome': 'explored without finding an aquifer', 'start': {'x': 1, 'y': 1, 'z': 47}}
        well = {'status': 'exhausted', 'exhausted_by': 'stuck ledger', 'no_aquifer': True, 'attempts': [dict(gave), dict(gave)]}
        c = SimpleNamespace(a={'skills': {'well': well, 'quarry': {'status': 'quarried', 'plan': {'quarry_z': 45}}}}, steward=None,
                            loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None),
                            lessons=SimpleNamespace(add=lambda *a, **k: None))
        survey = {'wells': [], 'tunnel': {'kind': 'tunnel'}, 'cistern': None}
        with patch('fortress_skills.well', return_value=survey), patch('fortress_skills.idle', return_value=False):
            fs.well_step(c, {'save': 's', 'site': 1, 'year': 284, 'tick': 9000, 'citizens': 7, 'supplies': {'DRINK': 200}})
        self.assertEqual(well['status'], 'waiting_mine')
        self.assertNotIn('no_aquifer', well)
        self.assertNotIn('without finding', well['attempts'][0]['outcome'])

    def test_the_well_house_follows_an_aquifer_the_mine_met(self):
        import fortress_wellhouse as wh
        plan = {'quarry_z': 45, 'mine_z': 39, 'log': [], 'sealed': []}
        self.assertIsNone(wh.aquifer_top(plan, {'rooms': {'mine2': {'status': 'done'}}}))
        self.assertEqual(wh.aquifer_top(plan, {'rooms': {'mine2': {'aquifer_level': True}, 'mine3': {'aquifer_level': True}}}), 37)
