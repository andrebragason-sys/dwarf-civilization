"""An older save loaded, and bedroom blocks dug as halls (0.100.477)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import copy
import json
import tempfile
import unittest
from unittest.mock import MagicMock

import fortress_quarter as fq
import fortress_reload as fl
from fortress_chronicle import Chronicle

AT = {'x': 112, 'y': 119, 'z': 46}


class Reload(unittest.TestCase):
    def test_the_notes_go_back_with_the_clock(self):
        c = MagicMock()
        year = 403200
        now = 289 * year + 5000
        c.a = {'skills': {'rooms': {'done_checked': {'mess7': now + 900}, 'ids': [7]}, 'world': {'season': 1156, 'n': 2},
                          'stocks': {'checked_at': now + 800, 'until': now + 850, 'old': now - 5, 'far': now + 5000}}}
        fl.step(c, {'year': 289, 'tick': 5000})
        s = c.a['skills']
        self.assertEqual(s['stocks'], {'checked_at': now, 'until': now + 850, 'old': now - 5, 'far': now + 5000})
        self.assertNotIn('done_checked', s['rooms'])
        self.assertEqual(s['world'], {'n': 2})
        self.assertEqual(c.loop.event.call_args[0][0], 'clock_went_back')
        c.loop.event.reset_mock()
        fl.step(c, {'year': 289, 'tick': 5600})
        c.loop.event.assert_not_called()
        fl.step(c, {'year': 289, 'tick': 100})
        self.assertEqual(c.loop.event.call_args[1]['by'], 5500)

    def test_the_chronicle_goes_on_after_a_reload(self):
        with tempfile.TemporaryDirectory() as d:
            ch = Chronicle(_pl.Path(d))
            snap = lambda save, tick, *ids: {'save': save, 'site': 5, 'year': 289, 'tick': tick, 'citizens': tick,
                                             'reports': [{'year': 289, 'id': i, 'tick': tick} for i in ids]}
            ch.capture(snap('region1', 100, 1))
            ch.capture(snap('region1', 900, 2))
            ch.capture(snap('autosave 2', 400, 2))
            self.assertEqual([s['tick'] for s in ch.data['years']['289']['samples']], [100, 400])
            self.assertEqual([(e['id'], e['tick']) for e in ch.data['years']['289']['events']], [(1, 100), (2, 400)])
            with self.assertRaises(ValueError):
                ch.capture(dict(snap('autosave 2', 500), site=6))


class Blocks(unittest.TestCase):
    def quarter(self):
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}}, 0, AT, 240)
        pick = lambda k: ('A', 't', 'L')
        for n in ['deep_hall', 'tavern', 'mess1', 'mess2', 'mess3', 'mess4']:
            q.give(n, pick)
        return q, pick

    def test_four_unwanted_bedrooms_become_a_hall(self):
        q, pick = self.quarter()
        before = {n: copy.deepcopy(r) for n, r in q.records(AT, 44, 45).items()}
        got = q.merge('D', None)
        self.assertIsNotNone(got)
        k, sid = got[0]
        slot = next(s for s in q.slots(k) if s['id'] == sid)
        x0, y0, x1, y1 = slot['box']
        self.assertGreaterEqual((x1 - x0 + 1) * (y1 - y0 + 1), 35)
        self.assertEqual(slot['kind'], 'D')
        self.assertEqual(len(slot['tiles']), (x1 - x0 + 1) * (y1 - y0 + 1))
        self.assertEqual(json.dumps(q.records(AT, 44, 45), sort_keys=True), json.dumps(before, sort_keys=True))   # nothing given moves
        q.m['given']['mess5'] = {'level': k, 'rooms': got}
        rec = q.records(AT, 44, 45)['mess5']
        self.assertTrue(any(f['type'] == 'Table' for f in rec['furniture']))
        tiles = {(t['x'], t['y'], t['z']) for t in rec['tiles']}
        self.assertGreater(len(tiles), len(slot['tiles']))
        others = [q.merge('H', None) for _ in range(60)]
        self.assertIn(None, others)                                   # and bedrooms enough are left
        free = sum(s['kind'] == 'B' and s['id'] not in q.taken(n) for n in range(len(q.m['levels'])) for s in q.slots(n))
        self.assertGreaterEqual(free, fq.SPARE)
        ids = [(n, s['id']) for n in range(len(q.m['levels'])) for s in q.slots(n)]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == '__main__':
    unittest.main()
