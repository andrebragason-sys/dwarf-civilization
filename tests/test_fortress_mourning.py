import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.300 (owner 2026-12-20 17:25): after a mass death the fort goes into mourning and the council chooses slabs,
graves or both; 176 dwarves of Brassvessels had died of thirst and 146 lay without rest."""
import json
import unittest
from types import SimpleNamespace

import fortress_mourning as m


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class Client:
    def __init__(self, reply):
        self.reply = reply

    def chat(self, **kw):
        if self.reply is None:
            raise RuntimeError('no model')
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.reply)))


def controller(unrested, reply=None, skills=None):
    sk = skills or {}
    sk.setdefault('memorial', {'last': {'unrested': unrested, 'ghosts': [{'id': 1}], 'built': 201, 'blank': 2}})
    steward = SimpleNamespace(client=lambda: Client(reply), model='qwen3:8b')
    return SimpleNamespace(a={'skills': sk}, loop=Loop(), steward=steward, dry_run=False)


SNAP = {'citizens': 75, 'year': 279, 'tick': 270000}


class MourningTest(unittest.TestCase):
    def setUp(self):
        self._due, self._idle = m.due, m.idle
        m.due = lambda memory, now, pace, key='checked_at': True
        m.idle = lambda c: False

    def tearDown(self):
        m.due, m.idle = self._due, self._idle

    def test_threshold(self):
        self.assertEqual(m.threshold(20), 10)
        self.assertEqual(m.threshold(200), 50)

    def test_council_chooses(self):
        c = controller(146, {'choice': 'memorials', 'reason': 'the ghosts first'})
        msg = m.step(c, SNAP)
        sk = c.a['skills']
        self.assertTrue(sk['mourning']['active'])
        self.assertEqual(sk['mourning']['answer']['by'], 'council')
        self.assertEqual(m.memorials_at_once(sk), 12)
        self.assertEqual(m.crypts_wanted(sk), 0)
        self.assertIn('146 of the fallen', msg)
        self.assertEqual(c.loop.events[-1][0], 'mourning_begun')

    def test_character_decides_without_the_model(self):
        c = controller(146, None)
        m.step(c, SNAP)
        sk = c.a['skills']
        self.assertEqual(sk['mourning']['answer']['by'], 'character')
        self.assertIn(m.answer(sk), m.CHOICES)
        self.assertEqual(c.loop.events[0][0], 'mourning_council_failed')

    def test_few_dead_no_mourning(self):
        c = controller(5, {'choice': 'both', 'reason': 'x'})
        self.assertIsNone(m.step(c, SNAP))
        self.assertFalse(c.a['skills'].get('mourning', {}).get('active'))
        self.assertEqual(m.memorials_at_once(c.a['skills']), 3)

    def test_ends_when_all_rest(self):
        sk = {'mourning': {'active': True, 'answer': {'choice': 'both', 'unrested': 146}}}
        c = controller(2, None, sk)
        self.assertIn('puts off its mourning', m.step(c, SNAP))
        self.assertFalse(sk['mourning']['active'])
        self.assertEqual(m.crypts_wanted(sk), 0)

    def test_asked_again_when_the_dead_grow_by_half(self):
        sk = {'mourning': {'active': True, 'answer': {'choice': 'memorials', 'unrested': 40}}}
        c = controller(60, {'choice': 'graves', 'reason': 'bury them'}, sk)
        m.step(c, SNAP)
        self.assertEqual(m.answer(sk), 'graves')
        self.assertEqual(m.crypts_wanted(sk), 6)
        self.assertEqual(c.loop.events[-1][0], 'mourning_asked_again')


class WiringTest(unittest.TestCase):
    def test_memorial_engraves_as_many_as_mourning_allows(self):
        import fortress_memorial
        sk = {'mourning': {'active': True, 'answer': {'choice': 'memorials'}},
              'memorial': {'last': {'unrested': 146, 'ghosts': [], 'blank': 0}}}
        self.assertEqual(fortress_memorial.wants(SimpleNamespace(a={'skills': sk})), {'slab': 12})
        sk['mourning']['active'] = False
        self.assertEqual(fortress_memorial.wants(SimpleNamespace(a={'skills': sk})), {'slab': 3})

    def test_crypt_laid_west_too(self):
        import fortress_rooms
        q = {'start': {'x': 100, 'y': 100, 'z': 120}, 'mine_z': 110}
        east = fortress_rooms.overflow_crypt(q, 3, 130)
        west = fortress_rooms.overflow_crypt(q, 3, 130, side=-1, name='mcrypt3w')
        self.assertEqual(west['name'], 'mcrypt3w')
        self.assertEqual(len(west['furniture']), 20)
        self.assertTrue(all(t['x'] < 100 for t in west['tiles']))
        self.assertTrue(all(t['x'] > 100 for t in east['tiles']))
        self.assertTrue(all(t['y'] < 100 for t in west['tiles']))

    def test_rooms_plan_the_mourning_crypts(self):
        src = (_pl.Path(__file__).resolve().parent.parent / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn("from fortress_mourning import crypts_wanted", src)
        self.assertIn("plan[cname]['urgent'] = True", src)
        self.assertIn("plan['burial_hall'] = dict(plan['burial_hall'], urgent=True)", src)
        # 0.100.301: begun crypts count toward the number chosen (six were dug when 'both' asked for three).
        part = src.split('from fortress_mourning import crypts_wanted', 1)[1].split("if wanted_crypts and 'burial_hall'", 1)[0]
        self.assertLess(part.index('count += 1'), part.index('if not begun:\n'))


class CryptPlacesTest(unittest.TestCase):
    def test_memorials_between_the_coffins_of_finished_crypts(self):
        import fortress_memorial
        sk = {'quarry': {'plan': {'start': {'x': 100, 'y': 100, 'z': 120}, 'mine_z': 110}},
              'rooms': {'quarter_top': 130, 'overflow_slots': {'mcrypt3w': [3, -1, -1], 'mcrypt4e': [4, 1, -1]},
                        'rooms': {'mcrypt3w': {'status': 'done'}, 'mcrypt4e': {'status': 'digging'}}}}
        got = fortress_memorial.crypt_places(sk)
        self.assertEqual(len(got), 20)   # Only the finished crypt; four coffin rows, five gaps each.
        import fortress_rooms
        crypt = fortress_rooms.overflow_crypt(sk['quarry']['plan'], 3, 130, side=-1, name='mcrypt3w')
        graves = {(f['x'], f['y']) for f in crypt['furniture']}
        self.assertFalse(any((t['x'], t['y']) in graves for t in got))
        self.assertTrue(all(t['x'] in {g[0] for g in graves} for t in got))   # Aisles kept clear.


if __name__ == '__main__':
    unittest.main()
