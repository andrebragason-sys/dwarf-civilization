import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_acceptance import step


class AcceptanceTests(unittest.TestCase):
    def run_years(self, versions, deaths=(), stalls=None, first_tick=10):
        with tempfile.TemporaryDirectory() as folder:
            c = SimpleNamespace(a={'watchdog': {'stalls': stalls or {}}}, dry_run=False, loop=MagicMock(), saga=MagicMock())
            c.loop.directory = Path(folder)
            c.saga.need_deaths.return_value = list(deaths)
            messages = []
            with patch('fortress_acceptance.idle', return_value=False):
                for version, (year, tick) in zip(versions, [(255, first_tick), (255, 200000), (256, 5)]):
                    with patch('fortress_capabilities.VERSION', version):
                        messages.append(step(c, {'year': year, 'tick': tick, 'citizens': 18}))
            written = (Path(folder) / 'acceptance.jsonl').read_text()
        return messages, written

    def test_a_quiet_year_passes(self):
        messages, written = self.run_years(['1', '1', '1'])
        self.assertIn('begins', messages[0])
        self.assertIn('PASSED', messages[2])
        self.assertIn('"passed": true', written)

    def test_help_deaths_stalls_or_a_late_start_fail_the_year(self):
        self.assertIn('changed during the year', self.run_years(['1', '2', '2'])[0][2])
        self.assertIn('died of thirst', self.run_years(['1', '1', '1'], deaths=[{'year': 255}])[0][2])
        self.assertIn('stalls', self.run_years(['1', '1', '1'], stalls={'service:well': 1})[0][2])
        self.assertIn('joined this year', self.run_years(['1', '1', '1'], first_tick=100000)[0][2])


if __name__ == '__main__':
    unittest.main()
