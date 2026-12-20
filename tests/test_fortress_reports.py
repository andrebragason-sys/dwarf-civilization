import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_reports as fr
from fortress_story import Saga


class Loop:
    def __init__(self, directory):
        self.directory, self.events = directory, []

    def event(self, kind, **fields):
        self.events.append((kind, fields))

    def save(self):
        pass


def report(kind, text, rid, tick=100):
    return {'id': rid, 'type': kind, 'text': text, 'year': 261, 'tick': tick}


class ReportTests(unittest.TestCase):
    def test_heaps_are_gathered_and_the_rest_told(self):
        beats = fr.beats_from([
            report('STRUCK_MINERAL', 'You have struck brown jasper!', 1, 10),
            report('STRUCK_ECONOMIC_MINERAL', 'You have struck gypsum!', 2, 11),
            report('GUEST_ARRIVAL', 'Mab Ipdirlu, Human Poet is visiting.', 3, 12),
            report('GUEST_ARRIVAL', 'Ola Ka, Elf Bard is visiting.', 4, 13),
            report('ITEM_ATTACHMENT', 'Lokum Nishvunom, Wrestler has grown attached to a iron battle axe!', 5, 14),
            report('SEASON_WINTER', 'Winter is upon you.', 6, 15)] +
            [report('MASTERPIECE_CRAFTED', 'Solon has created a masterpiece earring %d!' % i, 10 + i, 20 + i) for i in range(6)])
        texts = [b[2] for b in beats]
        self.assertIn('The miners struck brown jasper and gypsum.', texts)
        self.assertIn('Visitors came: Mab Ipdirlu, Human Poet and Ola Ka, Elf Bard.', texts)
        self.assertIn('Lokum Nishvunom, Wrestler has grown attached to a iron battle axe!', texts)
        self.assertNotIn('Winter is upon you.', texts)
        self.assertEqual(sum('masterpiece earring' in t for t in texts), 4)
        self.assertIn('2 more masterpieces were made.', texts)

    def test_reports_and_works_become_beats_once(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        d = Path(folder.name)
        saga = Saga(d)
        saga.data['cast'] = {'1': {'id': 1, 'name': 'Urist'}}
        with (d / 'history.jsonl').open('w') as f:
            f.write(json.dumps({'time': 2000.0, 'event': 'memorial_placed', 'name': 'Ustuth'}) + '\n')
        c = SimpleNamespace(saga=saga, a={'skills': {}}, loop=Loop(d), steward=None, dry_run=False)
        snap = {'save': 's', 'site': 1, 'year': 261, 'tick': 500}
        state = {'last': 7, 'reports': [report('GHOST_ATTACK', 'Ustuth, Ghostly Dwarven Child has risen and is haunting the fortress!', 7)]}
        clock = [2500.0]
        with mock.patch('fortress_reports.read', return_value=state) as read, \
                mock.patch('fortress_reports.idle', return_value=False), \
                mock.patch('fortress_reports.time.time', side_effect=lambda: clock[0]):
            fr.step(c, snap)
            self.assertEqual(read.call_args.args[2], -1)
            kinds = [(b['kind'], b['text']) for b in saga.data['beats']]
            self.assertIn(('report', 'Ustuth, Ghostly Dwarven Child has risen and is haunting the fortress!'), kinds)
            self.assertIn(('work', 'A memorial slab to Ustuth was set up in the hall of the dead.'), kinds)
            clock[0] += 200
            fr.step(c, snap)  # The same again: nothing told twice.
            self.assertEqual(read.call_args.args[2], 7)
        self.assertEqual(len(saga.data['beats']), 2)


class CryTest(unittest.TestCase):
    def test_cries_gathered_with_place_and_who(self):
        import fortress_reports as fr
        cry = 'Snatcher!  Protect the children!'
        rows = [{'type': 'AMBUSH_SNATCHER', 'text': cry, 'year': 262, 'tick': 305446, 'pos': {'x': 1, 'y': 1, 'z': 999},
                 'near': ['Urist Mason, Mason', 'Bomrek']},
                {'type': 'AMBUSH_SNATCHER', 'text': cry, 'year': 262, 'tick': 305470, 'pos': {'x': 1, 'y': 1, 'z': 999}},
                {'type': 'AMBUSH_SNATCHER', 'text': cry, 'year': 262, 'tick': 305471, 'pos': {'x': 1, 'y': 1, 'z': 999},
                 'culprit': {'name': 'Snaga', 'race': 'Goblin', 'profession': 'Snatcher'}}]
        beats = fr.beats_from(rows, {'rooms': {'gate': {'z': 999}}})
        self.assertEqual(len(beats), 1)
        self.assertEqual(beats[0][2], 'Snatcher! Protect the children! (the cry went up 3 times) It was raised outside, '
                         'by the gate, by Urist Mason and Bomrek. They saw Snaga, a goblin snatcher.')

    def test_body_found_where(self):
        import fortress_reports as fr
        beats = fr.beats_from([{'type': 'CITIZEN_DEATH', 'text': 'Kulet, Dwarven Child has been found dead, completely drained of blood!',
                                'year': 262, 'tick': 5, 'pos': {'x': 1, 'y': 1, 'z': 999}, 'near': ['Ast']}],
                              {'rooms': {'gate': {'z': 999}}})
        self.assertTrue(beats[0][2].endswith('The body lay outside, by the gate; nearest were Ast.'))


class BrawlTest(unittest.TestCase):
    def test_one_beat_for_a_brawl(self):
        import fortress_reports as fr
        rows = [{'type': 'CONFLICT_CONVERSATION', 'year': 263, 'tick': 105569 + i,
                 'text': '%s, Planter: This is my fight too.  There is no need to feel vengeful.' % n}
                for i, n in enumerate(['Urist Likotsat', 'Rith Idurmim', 'Urist Likotsat'])]
        rows.append({'type': 'CONFLICT_CONVERSATION', 'year': 263, 'tick': 105580,
                     'text': 'Lolor, Mason: Has the tide turned? I laugh in the face of death!'})
        rows.append({'type': 'BREAK_GRIP', 'year': 263, 'tick': 105581, 'text': 'The mechanic releases the grip.'})
        beats = fr.beats_from(rows, {})
        self.assertEqual(len(beats), 1)
        self.assertTrue(beats[0][2].startswith('A fight broke out and spread: Urist Likotsat, Rith Idurmim and Lolor were drawn in. "This is my fight too."'), beats[0][2])


if __name__ == '__main__':
    unittest.main()


class StoryFilterTests(unittest.TestCase):
    def test_a_siege_operator_is_no_siege(self):
        from fortress_story import blow, threat
        self.assertTrue(blow('The siege operator retches.'))
        self.assertTrue(blow('Sodel Ottemalath, Siege Operator: I cannot just stand by.  There is no time to lose.'))
        self.assertTrue(blow('Id Ralthosbut, Siege Engineer cancels Drink: Interrupted by a goblin ranger.'))
        self.assertFalse(threat('Sodel Ottemalath has become a Siege Operator.'))
        self.assertTrue(threat('A vile force of darkness has arrived!'))
        self.assertFalse(blow('An ambush!  Curse all friends of nature!'))

    def test_a_lone_minor_beat_is_not_dropped_for_room(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        saga = Saga(Path(folder.name))
        for i in range(600):
            saga.beat('death', 261, i, 'Urist %d died.' % i)
        saga.beat('report', 261, 700, 'The miners struck ruby.')
        self.assertEqual(saga.data['beats'][-1]['text'], 'The miners struck ruby.')
        self.assertEqual(len(saga.data['beats']), 600)
