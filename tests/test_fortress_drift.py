import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest
from types import SimpleNamespace

import fortress_rooms as fr
import fortress_workaround as fw


def ctl(output=None):
    events = []
    loop = SimpleNamespace(event=lambda kind, **k: events.append(kind), save=lambda: None)
    steward = SimpleNamespace(_run=lambda *a: output)
    return SimpleNamespace(a={'skills': {'rooms': {}}}, loop=loop, steward=steward), events


GALLERY = {'mine4': {'tiles': [{'x': 95, 'y': 86, 'z': 135, 'dig': 'UpStair'}] +
                     [{'x': 95, 'y': y, 'z': 135} for y in range(56, 117)]}}
SNAP = {'save': 'x', 'site': 1, 'year': 262, 'tick': 0}


class DriftTests(unittest.TestCase):
    def test_a_drift_is_planned_when_asked(self):
        out = 'DRIFT_RESULT:' + json.dumps({'tiles': [{'x': 96 + k, 'y': 58 - k, 'z': 135} for k in range(24)],
                                            'distance': 24})
        c, events = ctl(out)
        memory = {'drift_wanted': 4, 'bypass_abandoned': [{'x': 95, 'y': 70}]}
        said = fr.plan_drift(c, SNAP, memory, dict(GALLERY))
        self.assertIn('exploration drift', said)
        self.assertEqual(memory['drifts'][0]['name'], 'drift1')
        self.assertNotIn('drift_wanted', memory)
        self.assertEqual(len(fr.drift_tiles(memory, 135)), 24)
        self.assertEqual(fr.plan_drift(c, SNAP, dict(memory, drift_wanted=4), dict(GALLERY)), None)  # One a level.

    def test_the_drift_way(self):
        c, _ = ctl()
        c.a['skills']['rooms'] = {'mine_bypass': {'level': 4, 'x': 95, 'y': 106}, 'rooms': {}}
        self.assertIn('drift', fw.drift(c, 'mine8'))
        self.assertEqual(c.a['skills']['rooms']['drift_wanted'], 4)
        c.a['skills']['rooms']['drifts'] = [{'level': 4}]
        with self.assertRaises(RuntimeError):
            fw.drift(c, 'mine8')

    def test_new_stair_allowed_for_a_lake(self):
        c, _ = ctl()
        c.a['skills']['rooms'] = {'mine_bypass': {'level': 4, 'x': 95, 'y': 106},
                                  'rooms': {'mine4': {'status': 'done'},
                                            'mine8': {'status': 'breached', 'breach': 'an underground lake'}}}
        self.assertIn('new shaft', fw.new_shaft(c, 'mine8'))
        self.assertEqual(c.a['skills']['rooms']['rooms']['mine5']['why'], 'new shaft wanted')


if __name__ == '__main__':
    unittest.main()
