import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.310 (owner 2026-12-21 10:07): a spring cleaning once a year; beasts' bodies dumped and taken from the dump;
crypt halls for our dead with no coffin."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_springclean as sc

ROOT = Path(__file__).resolve().parent.parent
REF = (ROOT / 'lua' / 'refuse.lua').read_text(encoding='utf-8')
SPR = (ROOT / 'lua' / 'springclean.lua').read_text(encoding='utf-8')


class SpringTest(unittest.TestCase):
    def test_once_a_year_in_spring(self):
        self.assertTrue(sc.due_now({}, {'year': 282, 'tick': 50000}))
        self.assertFalse(sc.due_now({'year': 282}, {'year': 282, 'tick': 1000}))
        self.assertTrue(sc.due_now({'year': 282}, {'year': 283, 'tick': 1000}))
        self.assertFalse(sc.due_now({'year': 282}, {'year': 283, 'tick': 200000}))

    def test_step_records_graves_and_tells(self):
        events = []
        c = SimpleNamespace(a={'skills': {}}, steward=None, dry_run=False,
                            loop=SimpleNamespace(event=lambda k, **kw: events.append(k), save=lambda: None))
        got = {'counts': {'our dead': 255, 'other bodies': 95}, 'levels': {'0': 151, '6': 125}, 'marked': 185,
               'unforbidden': 0, 'empty_coffins': 43, 'graves_needed': 212}
        with mock.patch.object(sc, 'idle', return_value=False), mock.patch.object(sc, 'run', return_value=got):
            text = sc.step(c, {'year': 282, 'tick': 50000})
        self.assertEqual(c.a['skills']['springclean']['graves_needed'], 212)
        self.assertIn('255 our dead', text)
        self.assertIn('Elevation 0 (151)', text)
        self.assertIn('crypt halls will be dug', text)
        self.assertEqual(events, ['spring_cleaning'])

    def test_our_dead_never_dumped(self):
        self.assertIn("if kind=='our dead' then", SPR)
        self.assertIn("elseif reach and #dumps>0 and not f.dump then", SPR)


class RefuseTest(unittest.TestCase):
    def test_pets_are_not_people(self):
        self.assertIn('cr.caste[0].flags.CAN_LEARN', REF)

    def test_beasts_bodies_taken_from_the_dump(self):
        self.assertIn('and not (body(i) and person(i)) then', REF)
        self.assertNotIn('f.removed or f.dead_dwarf) then', REF)


class CryptHallTest(unittest.TestCase):
    def test_crypt_hall_has_a_coffin_and_tomb_on_every_place(self):
        import fortress_rooms
        q = {'start': {'x': 95, 'y': 86, 'z': 140}, 'mine_z': 139}
        m = fortress_rooms.memorial_hall(q, 3, 150, 1, 'round')
        c = fortress_rooms.memorial_hall(q, 3, 150, 1, 'round', 'crypt')
        self.assertEqual(c['name'], 'crypthall3s')
        coffins = [f for f in c['furniture'] if f['type'] == 'Coffin']
        self.assertEqual(len(coffins), len(m['places']))
        self.assertEqual(len(c['zones']), len(coffins))
        self.assertTrue(c['burial'])
        src = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn("graves = ((skills.get('springclean') or {}).get('graves_needed') or 0)", src)


class HallSiteTest(unittest.TestCase):   # 0.100.313
    def test_site_hall_from_a_found_site(self):
        import fortress_rooms
        spec = {'site': {'cx': 65, 'cy': 101, 'z': 138, 'way': [{'x': 77, 'y': 101, 'z': 138}, {'x': 78, 'y': 101, 'z': 138}]},
                'shape': 'diamond', 'kind': 'crypt'}
        room = fortress_rooms.site_hall(spec, 'crypthallX1')
        self.assertEqual(room['furniture'][0], dict(x=77, y=101, z=138, type='Door'))
        coffins = [f for f in room['furniture'] if f['type'] == 'Coffin']
        self.assertGreater(len(coffins), 60)
        self.assertTrue(all(c['y'] != 101 for c in coffins))   # The aisle from an east door runs across the middle.
        m = fortress_rooms.site_hall(dict(spec, kind='memorial'), 'memhallX1')
        self.assertEqual(len(m['places']), len(coffins))

    def test_search_wired_and_rests(self):
        src = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn("got = find_hall_site(controller, zs, quarry_plan['start'], shape, hk)", src)
        self.assertIn("memory.get('hall_search_failed', -10 ** 9) >= 100800", src)
        lua = (ROOT / 'lua' / 'hallsite.lua').read_text(encoding='utf-8')
        self.assertIn('if f.hidden then return true end', lua)          # Dug blind, never looked into.
        self.assertIn('while st.zi<=#p.zs and os.clock()-t0<0.3 do', lua)


if __name__ == '__main__':
    unittest.main()
