import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.81: the council's proclamation on vampires, and the captain's questioning of the undead suspects."""
import unittest
from types import SimpleNamespace

import fortress_justice as justice
import fortress_tribunal as tribunal

NEVER = 'never seen to eat, drink or sleep in a week'


def sus(i, score, tells=(NEVER,)):
    return {'id': i, 'name': 'Dwarf %d, Armorer' % i, 'score': score, 'tells': list(tells), 'citizen': True}


class UndeadQuestioningTest(unittest.TestCase):
    CAPTAIN = {'role': 'CAPTAIN_OF_THE_GUARD', 'fit': True, 'social': 128}

    def test_only_above_the_bar_and_most_suspected_first(self):
        q = justice.undead_queue([sus(1, 444), sus(2, 5467), sus(3, 1200), sus(4, 9000, ('a scholar who goes armed',))],
                                 {}, 10 ** 6, self.CAPTAIN)
        self.assertEqual([x['id'] for x in q], [2, 3])

    def test_asked_again_only_after_a_season(self):
        memory = {'undead_asked': {'2': 10 ** 6}}
        self.assertEqual(justice.undead_queue([sus(2, 5467)], memory, 10 ** 6 + justice.SEASON - 1, self.CAPTAIN), [])
        self.assertEqual(len(justice.undead_queue([sus(2, 5467)], memory, 10 ** 6 + justice.SEASON, self.CAPTAIN)), 1)

    def test_the_captain_must_be_fit_and_skilled(self):
        self.assertIsNone(justice.captain_fit({'officers': [{'role': 'SHERIFF', 'fit': True, 'social': 99}]}))
        self.assertIsNone(justice.captain_fit({'officers': [dict(self.CAPTAIN, social=37)]}))
        self.assertIsNone(justice.captain_fit({'officers': [dict(self.CAPTAIN, fit=False)]}))
        self.assertTrue(justice.captain_fit({'officers': [self.CAPTAIN]}))
        self.assertEqual(justice.undead_queue([sus(2, 5467)], {}, 10 ** 6, None), [])

    def test_the_relevant_crimes_are_the_drained_deaths(self):
        controller = SimpleNamespace(saga=SimpleNamespace(data={'cast': {
            '17571': {'id': 17571, 'name': 'Tun Kuletgur', 'death': {'cause': 'DRAIN_BLOOD'}},
            '17600': {'id': 17600, 'name': 'Urist', 'death': {'cause': 'STRUCK_DOWN'}}}}))
        crimes = [{'kind': 'Murder', 'victim': 17571}, {'kind': 'Murder', 'victim': 17600}, {'kind': 'Theft', 'victim': 17571}]
        got = justice.drained_crimes(justice.drained_marked(controller, crimes))
        self.assertEqual([c['drained'] for c in got], ['Tun Kuletgur'])


class ProclamationTest(unittest.TestCase):
    REVEALED = {'5': {'role': 'vampire'}, '6': {'role': 'agent'}, '7': {'role': 'vampire'}, '8': {'role': 'vampire'}}

    def test_found_out_vampire_citizens_here_are_expelled(self):
        seen = {'5': {'alive': True, 'citizen': True}, '6': {'alive': True, 'citizen': True},
                '7': {'alive': True, 'citizen': False}, '8': {'alive': False, 'citizen': True}}
        self.assertEqual(tribunal.proclaimed_exiles([5, 6, 7, 8], self.REVEALED, seen, {}), [5])

    def test_a_watched_vampire_is_expelled_and_a_done_exile_left_alone(self):
        seen = {'5': {'alive': True, 'citizen': True}}
        self.assertEqual(tribunal.proclaimed_exiles([5], self.REVEALED, seen, {'5': {'sentence': 'watch'}}), [5])
        self.assertEqual(tribunal.proclaimed_exiles([5], self.REVEALED, seen,
                                                    {'5': {'sentence': 'exile', 'carried': 'exiled'}}), [])
        self.assertEqual(tribunal.proclaimed_exiles([5], self.REVEALED, seen,
                                                    {'5': {'sentence': 'exile', 'carried': 'failed'}}), [5])


if __name__ == '__main__':
    unittest.main()
