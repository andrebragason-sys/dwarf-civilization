import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.83: the harness keeps DFHack's labor engine off (it locked dwarves as specialists)."""
import unittest
from pathlib import Path


class LaborEngineOff(unittest.TestCase):
    def test_labor_service_switches_engine_off(self):
        source = (Path(__file__).resolve().parent.parent / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8')
        body = source.split('def labor_service():', 1)[1].split('def starter_service():', 1)[0]
        self.assertIn("'disable','autolabor'", body)
        self.assertNotIn('labor=True', body)
        self.assertIn("labor_engine_disabled", body)


if __name__ == '__main__':
    unittest.main()
