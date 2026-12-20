import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_strangemood as fs

# 0.100.302: the wool chain runs in every step; these tests watch the moods alone.
fs.wool = lambda steward, snapshot, act, for_mood: {'queued': []}

SNAP = {'save': 'x', 'site': 1, 'year': 262, 'tick': 1000}


def controller():
    events = []
    loop = SimpleNamespace(event=lambda name, **k: events.append(name), save=lambda: None)
    return SimpleNamespace(a={'skills': {}}, loop=loop, steward=None), events


class StrangeMoodTests(unittest.TestCase):
    def test_lacking(self):
        mood = {'demands': [{'what': 'bar (metal)', 'need': 2, 'held': 0, 'free': 1, 'freed': 0},
                            {'what': 'rough gem', 'need': 1, 'held': 1, 'free': 0, 'freed': 0},
                            {'what': 'bone', 'need': 3, 'held': 0, 'free': 0, 'freed': 3}]}
        self.assertEqual(fs.lacking(mood), ['bar (metal)'])

    def test_told_once_then_over(self):
        c, events = controller()
        mood = {'id': 7, 'name': 'Ducim Delethavuz "Polishmine", Armorer', 'mood': 'Fey', 'skill': 'FORGE_ARMOR',
                'workshop': 'Workshop', 'demands': [{'what': 'bar (metal)', 'need': 2, 'held': 0, 'free': 0, 'freed': 0}]}
        with mock.patch.object(fs, 'idle', return_value=False), mock.patch.object(fs, 'due', return_value=True):
            with mock.patch.object(fs, 'run', return_value={'moods': [mood]}):
                text = fs.step(c, SNAP)
                self.assertIn('Ducim Delethavuz is taken by a fey mood', text)
                self.assertIn('lacks', text)
                self.assertIsNone(fs.step(c, SNAP))
            with mock.patch.object(fs, 'run', return_value={'moods': []}):
                fs.step(c, SNAP)
        self.assertEqual(events, ['strange_mood', 'strange_mood_short', 'strange_mood_over'])

    def test_a_workshop_kept_free_is_told_once(self):
        c, events = controller()
        got = {'moods': [{'id': 9, 'name': 'Thûkut Aludfikod "Brotherglaze", Butcher', 'mood': 'Fey', 'skill': 'GLASSMAKER',
                          'workshop': False, 'demands': []}],
               'reserved': [{'id': 41, 'kind': 'GlassFurnace', 'cleared': 3, 'for_unit': 9}]}
        with mock.patch.object(fs, 'idle', return_value=False), mock.patch.object(fs, 'due', return_value=True), \
                mock.patch.object(fs, 'run', return_value=got):
            text = fs.step(c, SNAP)
            self.assertIn('a glassfurnace is kept free for the mood (3 waiting job(s) taken off it)', text)
            self.assertNotIn('kept free', fs.step(c, SNAP) or '')
        self.assertIn('strange_mood_workshop', events)


    def test_wants_plant_cloth_chain(self):
        from types import SimpleNamespace
        import fortress_strangemood as fsm
        c = SimpleNamespace(a={'skills': {'strangemood': {'seen': {'1': {'short': ['cloth (plant)']}},
                                                           'plant': {'thread_plants': 5, 'plant_thread': 0}}}})
        self.assertEqual(fsm.wants(c), {'process_thread': 2})
        c.a['skills']['strangemood']['plant']['plant_thread'] = 3
        self.assertEqual(fsm.wants(c), {'process_thread': 2, 'weave_plant': 1})
        c.a['skills']['strangemood']['seen'] = {}
        self.assertEqual(fsm.wants(c), {})
        self.assertIn('THREAD', fsm.SOURCE)
        self.assertIn('tiletype_special.DEAD', fsm.SOURCE)  # 0.100.194: dead shrubs are never marked.
        self.assertIn('designation_priority', fsm.SOURCE)


if __name__ == '__main__':
    unittest.main()
