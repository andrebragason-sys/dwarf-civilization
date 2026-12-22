"""The refuse pit (0.100.325): a garbage chute with an atom smasher, built a step at a time."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_refusepit as fp

PIT = {'x': 80, 'y': 92, 'z0': 151, 'z1': 150, 'dx': 1, 'dy': 0, 'len': 2}


class RefusePitTest(unittest.TestCase):
    def controller(self, memory=None, year=282):
        return SimpleNamespace(a={'skills': {'refusepit': memory or {}, 'springclean': {'year': year}}},
                               steward=MagicMock(), loop=MagicMock(), dry_run=False)

    def snap(self, tick):
        return {'year': 282, 'tick': tick, 'save': 's', 'site': 1}

    def test_site_then_steps_in_order(self):
        c = self.controller()
        with patch('fortress_refusepit.idle', return_value=False), \
                patch('fortress_refusepit.run', return_value={'pit': PIT}):
            self.assertIn('garbage chute', fp.step(c, self.snap(1000)))
        self.assertEqual(c.a['skills']['refusepit']['phase'], 'dig')
        with patch('fortress_refusepit.idle', return_value=False), \
                patch('fortress_refusepit.run', return_value={'cell_dug': True, 'tunnel_dug': False}):
            fp.step(c, self.snap(3000))
        self.assertEqual(c.a['skills']['refusepit']['phase'], 'dig')        # The tunnel is not dug yet.
        with patch('fortress_refusepit.idle', return_value=False), \
                patch('fortress_refusepit.run', return_value={'cell_dug': True, 'tunnel_dug': True}):
            self.assertIsNone(fp.step(c, self.snap(3500)))                   # Within a day: rests.
            fp.step(c, self.snap(5000))
        self.assertEqual(c.a['skills']['refusepit']['phase'], 'chute')

    def test_every_step_knows_when_it_is_done(self):
        self.assertTrue(fp.phase_done('build', {'bridge': 'built', 'door': 'built', 'lever': 'built'}))
        self.assertFalse(fp.phase_done('build', {'bridge': 'built', 'door': 'planned', 'lever': 'built'}))
        self.assertTrue(fp.phase_done('raise', {'raised': True}))
        self.assertFalse(fp.phase_done('raise', {'raised': False}))
        self.assertEqual(fp.ORDER[-1], 'ready')

    def test_a_pit_nobody_can_use_is_found_out_and_rebuilt(self):
        """0.100.419: at Hallcages the pit stood 'ready' for two years and never swallowed a thing."""
        c = self.controller({'pit': PIT, 'phase': 'ready'})
        with patch('fortress_refusepit.idle', return_value=False), patch('fortress_refusepit.run', return_value={'old_bridge': True, 'cell_dug': False, 'tunnel_dug': True}):
            fp.step(c, self.snap(1000))
        memory = c.a['skills']['refusepit']
        self.assertEqual((memory['phase'], memory['form']), ('dig', fp.FORM))
        memory.update(phase='ready', ready_at=0, at=0)
        import json
        now = 282 * 403200 + 1000
        memory['ready_at'] = now
        with patch('fortress_refusepit.idle', return_value=False), patch('fortress_refusepit.run', return_value={'raised': True, 'items': 0, 'units': 0}):
            fp.step(c, self.snap(3000))
            self.assertFalse(memory.get('unused_told'))
            fp.step(c, self.snap(30000))
        self.assertTrue(memory['unused_told'])

    def test_crush_only_with_nobody_in_the_cell(self):
        c = self.controller({'pit': PIT, 'phase': 'ready', 'form': fp.FORM, 'crushed_year': 281})
        calls = []
        def run(steward, snapshot, step, pit=None, act=True, raise_=None, turn=None):
            calls.append((step, raise_))
            if step == 'status':
                return {'raised': True, 'items': 4, 'units': 1}
            return {'pull': 'lower'}
        with patch('fortress_refusepit.idle', return_value=False), patch('fortress_refusepit.run', side_effect=run):
            self.assertIsNone(fp.step(c, self.snap(1000)))
        self.assertEqual(calls, [('status', None)])                           # A dwarf in the cell: no crush.

    def test_crush_after_spring_cleaning_then_raise(self):
        c = self.controller({'pit': PIT, 'phase': 'ready', 'form': fp.FORM, 'crushed_year': 281})
        state = {'raised': True}
        def run(steward, snapshot, step, pit=None, act=True, raise_=None, turn=None):
            if step == 'status':
                return {'raised': state['raised'], 'items': 4, 'units': 0}
            state['raised'] = bool(raise_)
            return {'pull': 'raise' if raise_ else 'lower'}
        with patch('fortress_refusepit.idle', return_value=False), patch('fortress_refusepit.run', side_effect=run):
            self.assertIn('4 things', fp.step(c, self.snap(1000)))
            self.assertFalse(state['raised'])
            fp.step(c, self.snap(3000))
        self.assertTrue(state['raised'])
        self.assertEqual(c.a['skills']['refusepit']['crushed_year'], 282)


if __name__ == '__main__':
    unittest.main()
