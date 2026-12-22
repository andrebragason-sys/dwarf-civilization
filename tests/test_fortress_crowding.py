"""Clearing up when the map gets crowded (0.100.351; owner 2026-12-21 22:28)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from unittest.mock import MagicMock

import fortress_cleanup as fc
import fortress_herd as fh


class Crowding(unittest.TestCase):
    def test_lingering_harmless_clouds_go_and_dangerous_ones_never(self):
        lua = fc.SOURCE
        for t in ('Miasma=true', 'Steam=true', 'Mist=true', 'MaterialDust=true', 'Smoke=true', 'ItemCloud=true'):
            self.assertIn(t, lua)
        for t in ('Fire=true', 'Dragonfire=true', 'Web=true', 'MaterialGas=true', 'MaterialVapor=true'):
            self.assertNotIn(t, lua.split('LINGER_TYPES=')[1].split('}')[0])
        self.assertIn("local linger=crowded_flows and 1 or (p.linger_days or 3)", lua)

    def test_the_cleanup_passes_its_caps(self):
        steward = MagicMock()
        steward._run.return_value = 'CLEANUP_RESULT:{"flows": 51876, "flows_aged": 40000, "smoke_aged": 10}'
        fc.run(steward, {'save': 's', 'site': 1}, True, 0)
        sent = steward._run.call_args[0][1]
        self.assertIn('local p=', sent)
        self.assertEqual((fc.FLOW_CAP, fc.LINGER_DAYS, fc.UNIT_CAP), (20000, 3, 600))

    def test_dead_creatures_go_daily_on_a_crowded_map_and_officers_keep_their_lock(self):
        lua = fc.SOURCE
        self.assertIn("#df.global.world.units.active>(p.unit_cap or 600)", lua)
        self.assertIn('r.MANAGE_PRODUCTION or r.ACCOUNTING or r.HEALTH_MANAGEMENT', lua)

    def test_a_crowded_map_culls_harder_but_keeps_the_kennel_cap(self):
        self.assertIn('if crowded then keep=math.min(keep,p.keep_crowded or 4);most=math.max(most,p.most_crowded or 8) end', fh.SOURCE)
        self.assertEqual(fh.CAPS['DOG'], 50)
        steward = MagicMock()
        steward._run.return_value = 'HERD_RESULT:{"kinds": {}, "marked": [], "crowded": true, "units": 944}'
        self.assertTrue(fh.run(steward, {'save': 's', 'site': 1}, True)['crowded'])

    def test_a_list_full_of_dead_flows_asks_once_for_a_reload(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        with patch.object(fc, 'idle', return_value=False), patch.object(fc, 'due', return_value=True), \
                patch.object(fc, 'run', return_value={'flows': 51876, 'flows_dead': 51854, 'active_units': 937}):
            fc.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
            fc.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 2})
        told = [k for k in c.loop.event.call_args_list if k[0][0] == 'reload_wanted']
        self.assertEqual(len(told), 1)


    def test_a_stuck_work_order_check_asks_for_a_reload(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        def told():
            return [k for k in c.loop.event.call_args_list if k[0][0] == 'reload_wanted']
        with patch.object(fc, 'idle', return_value=False), patch.object(fc, 'due', return_value=True):
            for day in range(fc.ORDERS_STUCK_DAYS):
                with patch.object(fc, 'run', return_value={'flows': 20, 'flows_dead': 20, 'manager_timer': 2, 'orders': 51}):
                    fc.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': day})
            self.assertEqual(told(), [])
            with patch.object(fc, 'run', return_value={'flows': 20, 'flows_dead': 20, 'manager_timer': 2, 'orders': 51}):
                fc.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 99})
            self.assertEqual(len(told()), 1)
            self.assertEqual(told()[0][1]['reason'], 'work orders stuck')
            # The check runs again after the reload: the ask is withdrawn.
            with patch.object(fc, 'run', return_value={'flows': 0, 'flows_dead': 0, 'manager_timer': 6, 'orders': 47}):
                fc.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 100})
            self.assertNotIn('reload_told', c.a['skills']['cleanup'])

    def test_where_the_clouds_are(self):
        self.assertIn('out.flow_where={}', fc.SOURCE)
        self.assertIn('out.manager_timer=df.global.plotinfo.manager_timer', fc.SOURCE)

if __name__ == '__main__':
    unittest.main()
