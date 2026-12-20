import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_grave as grave


def beat(n, kind, text, year=259, tick=1000, who=()):
    return {'n': n, 'kind': kind, 'text': text, 'year': year, 'tick': tick, 'who': list(who)}


class FairPlayTests(unittest.TestCase):
    def test_no_killer_for_drained_blood(self):
        self.assertEqual(grave.fair('Tun the planter died of drain blood, killed by Eteb "Tradedburies".'),
                         'Tun the planter died of drain blood.')
        self.assertEqual(grave.fair('died of drain blood, by Eteb &quot;X&quot;</li>'), 'died of drain blood</li>')
        self.assertEqual(grave.fair('Urist died of thirst, killed by nobody.'), 'Urist died of thirst, killed by nobody.')
        self.assertEqual(grave.scrub({'a': ['x died of drain blood, killed by Y.']}), {'a': ['x died of drain blood.']})

    def test_merge_keeps_only_announced_or_seen(self):
        observed = {'year': 260, 'tick': 5000, 'beasts': [
            {'id': 1, 'kind': 'titan', 'race': 'swamp titan', 'name': 'Ciwa', 'alive': True, 'on_map': False},
            {'id': 2, 'kind': 'werebeast', 'race': 'werecoati', 'name': 'Gorbe', 'alive': True, 'on_map': True},
            {'id': 3, 'kind': 'forgotten beast', 'race': 'forgotten beast', 'name': 'Ozum', 'alive': True, 'on_map': True,
             'where': {'x': 1, 'y': 2, 'z': 3, 'surface': False}}]}
        rows = [{'text': 'The Swamp Titan Ciwa has come!', 'year': 259, 'tick': 273710},
                {'text': 'The siege operator punches Gorbe in the head!', 'year': 259, 'tick': 9},
                {'text': 'The swamp titan attacks the miner!', 'year': 259, 'tick': 277311}]
        state = grave.merge({}, observed, rows)
        self.assertEqual(sorted(state['known']), ['1', '3'])  # Gorbe was only named in a fight: not ours to know.
        titan = state['known']['1']
        self.assertEqual(titan['first_seen']['date'], '5 Timber, year 259')
        self.assertEqual(titan['status'], 'unseen')
        self.assertIn('not seen since 8 Timber, year 259', grave.beast_words(titan)['now'])
        self.assertEqual(state['known']['3']['status'], 'in sight')
        observed['beasts'][2].update(alive=False, death_seen=True, died={'year': 260, 'tick': 6000}, killed_by='Urist', where=None)
        state = grave.merge(state, observed, rows)
        self.assertEqual(state['known']['3']['status'], 'slain')
        self.assertIn('slain on', grave.beast_words(state['known']['3'])['now'])


class MomentTests(unittest.TestCase):
    def test_moments_group_and_name(self):
        beats = [beat(1, 'threat', 'The Swamp Titan Ciwa has come!', tick=100),
                 beat(2, 'threat', 'The swamp titan attacks the siege operator but She jumps away!', tick=200),
                 beat(3, 'threat', 'An ambush!  Curse them!', tick=50000),
                 beat(4, 'threat', 'An ambush!  Curse them!', tick=50100),
                 beat(5, 'death', 'Udil the trader died of drain blood.', tick=60000),
                 beat(6, 'death', 'Vabok died of drain blood.', tick=60100),
                 beat(7, 'threat', 'Id Ralthosbut has become a Siege Engineer.', tick=70000),
                 beat(8, 'arrival', 'Sodel the siege operator joined the fortress.', tick=70001)]
        found = grave.moments(beats)
        self.assertEqual([m['key'] for m in found], ['titan', 'siege', 'bloodless', 'bloodless'])
        self.assertEqual(found[0]['lines'], ['The Swamp Titan Ciwa has come!'])  # The blows are not the news.
        self.assertEqual(found[1]['count'], 2)


class BloodshedTests(unittest.TestCase):
    def test_killings_inside_the_hold_are_one_moment(self):
        beats = [beat(1, 'death', 'Kib the stonecutter died of struck down, killed by Sina "B", Human Beast Hunter.', 260, 1000),
                 beat(2, 'threat', 'The Forgotten Beast Ovus has come!', 260, 5000),
                 beat(3, 'death', 'Olon died of suffocate, killed by Alath "D", Dwarven Child.', 260, 9000),
                 beat(4, 'death', 'Urist died of bleed, killed by Sethe "R", Elf Bowman.', 260, 9500),
                 beat(5, 'death', 'Tun died of drain blood.', 260, 9600)]
        found = grave.moments(beats)
        self.assertEqual([m['key'] for m in found], ['bloodshed', 'forgotten', 'bloodless'])
        self.assertEqual(found[0]['count'], 2)  # Carried on across the beast's arrival; the elf is not ours.


class ShadowAndStepTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.saga = {'fort_name': 'Phantomstandard', 'cast': {
            '1': {'name': 'Tun', 'profession': 'Planter', 'death': {'year': 258, 'tick': 161060, 'cause': 'DRAIN_BLOOD'}}},
            'beats': [beat(1, 'death', 'Tun the planter died of drain blood.', 258, 161060)]}
        (self.dir / 'saga.json').write_text(json.dumps(self.saga), encoding='utf-8')

    def test_shadows(self):
        rows = grave.shadows(self.dir)
        self.assertEqual(rows[0]['thread'], 'bloodless')
        self.assertIn('no one has seen who or what did it', rows[0]['summary'])

    def test_step_asks_for_tidings_once(self):
        asked = []

        class Scribe:
            def request(self, job_id, kind, facts, job=None, about=None):
                if job_id in [a[0] for a in asked]:
                    return False
                asked.append((job_id, kind, facts, job))
                return True

        saga = SimpleNamespace(data=self.saga, profile=lambda u: None)
        events = []
        controller = SimpleNamespace(scribe=Scribe(), a={}, saga=saga,
                                     loop=SimpleNamespace(directory=self.dir, event=lambda *a, **k: events.append(a)))
        snap = {'year': 260, 'tick': 1000, 'citizens': 124}
        self.assertIsNone(grave.step(controller, snap))  # The first run only marks where it starts.
        self.saga['beats'].append(beat(2, 'threat', 'The Forgotten Beast Ozum has come!', 260, 900))
        self.assertIsNone(grave.step(controller, snap))  # Still unfolding: wait until it has been quiet.
        later = {'year': 260, 'tick': 20000, 'citizens': 124}
        self.assertIn('tidings-forgotten-260-000900', grave.step(controller, later))
        self.assertEqual(asked[0][1], 'tidings')
        self.assertEqual(asked[0][3]['heading'], 'Something from the depths')
        self.assertIsNone(grave.step(controller, later))


if __name__ == '__main__':
    unittest.main()
