import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.233: an older save of the same fort (after a crash) is a rollback the overseer follows, not another fort."""
import unittest

from fortress_autonomy import verified_autosave

WORLD = {'world': 'Intelligent Arc', 'civ': 995, 'site': 2192}


class RollbackTests(unittest.TestCase):
    def test_an_older_save_of_the_same_fort_is_a_rollback(self):
        before = {'site': 2192, 'year': 274, 'tick': 88980, 'world_identity': WORLD, 'save': 'autosave 3'}
        older = dict(before, year=273, tick=302400, save='autosave 2')
        self.assertEqual(verified_autosave(before, older), 'rollback')

    def test_an_older_save_of_another_world_is_refused(self):
        before = {'site': 2192, 'year': 274, 'tick': 88980, 'world_identity': WORLD}
        other = dict(before, year=273, world_identity=dict(WORLD, world='Elsewhere'))
        self.assertFalse(verified_autosave(before, other))
        self.assertFalse(verified_autosave(before, dict(before, year=273, world_identity=None)))
        self.assertFalse(verified_autosave(before, dict(before, year=273, site=1)))


if __name__ == '__main__':
    unittest.main()
