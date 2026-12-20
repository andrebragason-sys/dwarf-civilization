import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_rooms as fr


def setup(abandoned=None):
    events = []
    loop = SimpleNamespace(event=lambda kind, **k: events.append(kind), save=lambda: None)
    out = 'MINE_BYPASS_RESULT:' + json.dumps({'best': {'x': 70, 'y': 90, 'z': 135}, 'distance': 20, 'water': 900})
    steward = SimpleNamespace(_run=lambda *a: out)
    c = SimpleNamespace(a={'skills': {'pump': {'status': 'placing'}}}, loop=loop, steward=steward)
    memory = {'mine_bypass': {'level': 4, 'x': 95, 'y': 70, 'distance': 14},
              'bypass_abandoned': list(abandoned or [])}
    records = {'mine1': {'status': 'done'}, 'mine2': {'status': 'done'}, 'mine3': {'status': 'done'},
               'mine4': {'status': 'done'},
               'mine5': {'status': 'done', 'aquifer_level': True}, 'mine6': {'status': 'done', 'aquifer_level': True},
               'mine7': {'status': 'done', 'aquifer_level': True},
               'mine8': {'status': 'breached', 'breach': 'an underground lake', 'aquifer_level': True},
               'mine9': {'status': 'skipped', 'why': 'wet gallery'}}
    plan = {'mine4': {'tiles': [{'x': 94, 'y': 94, 'z': 135, 'dig': 'UpDownStair'}] +
                      [{'x': x, 'y': 90, 'z': 135} for x in range(60, 100)]}}
    return c, events, memory, records, plan


class BypassLakeTests(unittest.TestCase):
    def test_a_lake_below_the_bypass_brings_a_new_stair(self):
        c, events, memory, records, plan = setup()
        said = fr.mine_bypass(c, {'save': 'x', 'site': 1, 'year': 262, 'tick': 0}, memory, records, plan)
        self.assertEqual(memory['mine_bypass']['x'], 70)
        self.assertEqual(memory['bypass_abandoned'][0]['met_lake'], 'mine8')
        self.assertNotIn('mine8', records)       # The new stair's levels are judged afresh.
        self.assertEqual(records['mine4'], {'status': 'done'})
        self.assertEqual(c.a['skills']['pump']['status'], 'given_up')
        self.assertIn('mine_bypass_lake', events)
        self.assertIn('new stair', said)

    def test_after_two_lakes_the_pump_stack(self):
        gone = [{'x': 95, 'y': 70, 'met_lake': 'mine8'}, {'x': 70, 'y': 90, 'met_lake': 'mine8'}]
        c, events, memory, records, plan = setup(gone)
        fr.mine_bypass(c, {'save': 'x', 'site': 1, 'year': 262, 'tick': 0}, memory, records, plan)
        self.assertEqual(memory['deep_route'], 'pump_stack')
        self.assertIn('deep_route', events)
        self.assertEqual(memory['mine_bypass']['x'], 95)   # Kept: the stack goes on the stair already dug.


if __name__ == '__main__':
    unittest.main()
