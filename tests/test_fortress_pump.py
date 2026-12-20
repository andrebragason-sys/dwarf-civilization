import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_pump as fp


def controller(rooms=None, pump=None):
    events = []
    loop = SimpleNamespace(event=lambda name, **k: events.append(name), save=lambda: None)
    skills = {'rooms': rooms if rooms is not None else {}}
    if pump is not None:
        skills['pump'] = pump
    return SimpleNamespace(a={'skills': skills}, loop=loop, steward=None), events


BRASS = {'mine_bypass': {'level': 4, 'x': 95, 'y': 70}, 'quarter_top': 145, 'deep_route': 'pump',
         'rooms': {'mine8': {'status': 'breached', 'breach': 'an underground lake'},
                   'mine9': {'status': 'skipped', 'why': 'wet gallery'}}}
SNAP = {'save': 'x', 'site': 1, 'year': 262, 'tick': 1000}


class PumpTests(unittest.TestCase):
    def test_the_bypass_stair_is_the_one(self):
        c, _ = controller(dict(BRASS))
        self.assertEqual(fp.wanted(c), {'x': 95, 'y': 70, 'top': 135})

    def test_no_pump_without_water_or_after_it_is_dry(self):
        c, _ = controller({'mine_bypass': {'level': 4, 'x': 95, 'y': 70}, 'quarter_top': 145, 'rooms': {}})
        self.assertIsNone(fp.wanted(c))
        c, _ = controller(dict(BRASS, deep_route=None))   # 0.100.151: off unless the pump route is chosen.
        self.assertIsNone(fp.wanted(c))
        c, _ = controller(dict(BRASS, pumped_dry={'z': 130}))
        self.assertIsNone(fp.wanted(c))
        c, _ = controller(dict(BRASS, rooms={'mine8': {'status': 'breached', 'breach': 'a cavern'}}))
        self.assertIsNone(fp.wanted(c))

    def test_parts_until_built(self):
        c, _ = controller(pump={'status': 'placing', 'last': {'pipes': 0, 'corkscrews': 1}})
        self.assertEqual(fp.wants(c), {'iron_pipe': 1})
        c, _ = controller(pump={'status': 'pumping', 'last': {'pipes': 0, 'corkscrews': 0}})
        self.assertEqual(fp.wants(c), {})

    def test_from_preparing_to_dry(self):
        rooms = {k: (dict(v) if isinstance(v, dict) else v) for k, v in BRASS.items()}
        rooms['rooms'] = {k: dict(v) for k, v in BRASS['rooms'].items()}
        c, events = controller(rooms)
        with mock.patch.object(fp, 'idle', return_value=False), mock.patch.object(fp, 'due', return_value=True), \
                mock.patch.object(fp, 'run', return_value={'status': 'preparing', 'foot': 130, 'water': 7}):
            self.assertIn('screw pump', fp.step(c, SNAP))
            self.assertTrue(fp.active(c.a['skills']))
            self.assertIsNone(fp.step(c, SNAP))  # Told once.
        with mock.patch.object(fp, 'idle', return_value=False), mock.patch.object(fp, 'due', return_value=True), \
                mock.patch.object(fp, 'run', return_value={'status': 'dry', 'foot': 130, 'water': 1}):
            self.assertIn('dry', fp.step(c, SNAP))
        self.assertEqual(rooms['pumped_dry'], {'x': 95, 'y': 70, 'z': 130})
        self.assertNotIn('mine9', rooms['rooms'])      # Judged again.
        self.assertIn('mine8', rooms['rooms'])         # The lake level stays as it was.
        self.assertEqual(events, ['pump_preparing', 'pump_dry'])
        self.assertFalse(fp.active(c.a['skills']))

    def test_the_side_chosen_is_kept(self):
        c, _ = controller({k: v for k, v in BRASS.items()})
        seen = []
        def fake(steward, snap, spot, act):
            seen.append(spot.get('side'))
            return {'status': 'preparing', 'foot': 130, 'water': 7, 'side': {'dx': 0, 'dy': -1}}
        with mock.patch.object(fp, 'idle', return_value=False), mock.patch.object(fp, 'due', return_value=True), \
                mock.patch.object(fp, 'run', side_effect=fake):
            fp.step(c, SNAP)
            fp.step(c, SNAP)
        self.assertEqual(seen, [None, {'dx': 0, 'dy': -1}])


if __name__ == '__main__':
    unittest.main()
