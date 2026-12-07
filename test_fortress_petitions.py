import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_petitions as fp


class PetitionTests(unittest.TestCase):
    def test_guilds_are_remembered_and_nothing_without_the_share(self):
        original, act = fp.run, fp.ACT
        fp.ACT = True
        fp.run = lambda steward, snapshot, act, room, reasons: {
            'accepted': [{'kind': 'Location', 'location': 'GUILDHALL', 'profession': 'WOODWORKER'},
                         {'kind': 'Residency', 'reason': 'entertain_people', 'name': 'Tun Orrunzulban'}],
            'skipped': 2, 'waiting': 4}
        try:
            with tempfile.TemporaryDirectory() as d:
                loop = SimpleNamespace(directory=Path(d), events=[], save=lambda: None)
                loop.event = lambda k, **data: loop.events.append(k)
                c = SimpleNamespace(a={'skills': {}}, dry_run=False, loop=loop, steward=None)
                snap = {'year': 260, 'tick': 1200, 'save': 's', 'site': 1}
                self.assertIsNone(fp.step(c, snap))  # No institutions record yet.
                c.a['skills']['institutions'] = {'visitor_room': 1}
                message = fp.step(c, dict(snap, tick=2500))
                self.assertIn('guildhall for the woodworker', message)
                self.assertIn('Tun may live here', message)
                self.assertIn('2 wait', message)
                self.assertEqual(c.a['skills']['petitions']['guilds'], ['WOODWORKER'])
        finally:
            fp.run, fp.ACT = original, act


if __name__ == '__main__':
    unittest.main()
