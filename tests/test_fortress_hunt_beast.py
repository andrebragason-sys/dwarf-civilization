import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from unittest import mock

import fortress_hunt as hunt


class HuntBeastTest(unittest.TestCase):
    """0.100.284: no hunting while a great beast is about."""

    def controller(self, beast):
        events = []
        loop = types.SimpleNamespace(event=lambda kind, **d: events.append((kind, d)), save=lambda: None)
        a = {'skills': {'supply': {'ranged': {'crossbows': 10}}, 'defence': {'last': {'beast_about': beast}}}}
        return types.SimpleNamespace(a=a, loop=loop, steward=None), events

    def run_step(self, beast):
        c, _ = self.controller(beast)
        seen = {}
        def fake_run(steward, snapshot, want, act):
            seen['want'] = want
            return {'hunters': [], 'started': [], 'stopped': []}
        with mock.patch.object(hunt, 'run', fake_run), mock.patch.object(hunt, 'idle', lambda c: False), \
                mock.patch.object(hunt, 'due', lambda m, n, p: True):
            hunt.step(c, {'citizens': 150, 'tick': 1, 'year': 278})
        return seen['want'], c.a['skills']['hunt']

    def test_beast_holds_hunting(self):
        want, memory = self.run_step(True)
        self.assertEqual(want, 0)
        self.assertEqual(memory.get('held'), 'a great beast is about')

    def test_hunting_without_beast(self):
        want, memory = self.run_step(None)
        self.assertEqual(want, 5)
        self.assertNotIn('held', memory)


if __name__ == '__main__':
    unittest.main()
