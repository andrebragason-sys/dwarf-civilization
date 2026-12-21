import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_sightings as fs


def creature(i, name, z=130, prof='Thief', race='goblin', kind='invader', witnesses=None):
    return {'id': i, 'name': name, 'kind': kind, 'race': race, 'profession': prof, 'pos': {'x': 1, 'y': 2, 'z': z},
            'witnesses': witnesses if witnesses is not None else
            [{'name': 'Urist Mason, Mason'}, {'name': 'Bomrek "Cog", Child', 'child': True}]}


class SightingTests(unittest.TestCase):
    def skills(self):
        return {'rooms': {'gate': {'z': 142}}, 'city': {'site': {'top_z': 128, 'bottom_z': 124}}}

    def test_a_snatcher_seen_and_its_end(self):
        memory = {}
        out = fs.sentences(self.skills(), memory, {'seen': [creature(7, 'Snaga Thief, Goblin Thief')], 'known': []})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0], 'A goblin thief was seen on the civic floor: Snaga Thief; nearest to it were Urist Mason and Bomrek.')
        self.assertIn('nearest to it were Urist Mason and Bomrek', out[0])
        self.assertEqual(fs.known_ids(memory), [7])
        # Seen again: not told again.
        self.assertEqual(fs.sentences(self.skills(), memory, {'seen': [creature(7, 'Snaga Thief')], 'known': []}), [])
        out = fs.sentences(self.skills(), memory, {'seen': [], 'known': [{'id': 7, 'state': 'dead', 'killer': 'Rampartbolt, militia commander'}]})
        self.assertEqual(out, ['Snaga Thief is dead, killed by Rampartbolt.'])
        self.assertEqual(fs.known_ids(memory), [])

    def test_a_crowd_is_told_together(self):
        seen = [creature(i, 'G%d' % i, prof='Spearman') for i in range(5)]
        out = fs.sentences(self.skills(), {}, {'seen': seen, 'known': []})
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].startswith('5 goblin (invader) were seen'))

    def test_places(self):
        s = self.skills()
        from unittest.mock import patch
        # The real forts' depth names (depth.json) are kept out: the test is about the words without them.
        with patch('fortress_paths.glob2', return_value=[]):
            self.assertEqual(fs.place(s, 142), 'outside, by the gate')
            self.assertEqual(fs.place(s, 126), 'in the grand city')
            self.assertEqual(fs.place(s, 100), '42 levels below the gate')

    def test_a_gone_creature(self):
        memory = {'creatures': {'9': {'name': 'Ovus, Forgotten Beast', 'state': 'here'}}}
        out = fs.sentences(self.skills(), memory, {'seen': [], 'known': [{'id': 9, 'state': 'gone'}]})
        self.assertEqual(out, ['Ovus is gone from the hold and its lands.'])


if __name__ == '__main__':
    unittest.main()
