import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_follow as ff


class FollowTests(unittest.TestCase):
    def test_child_killer_first_and_reasons_added(self):
        people = {}
        found = [{'id': 1, 'name': 'A, Miner', 'kind': 'a killer of the fort\'s own', 'victims': [{'name': 'X, y'}]},
                 {'id': 2, 'name': 'Alath, Dwarven Child', 'age': 6, 'child': True, 'kind': 'a child who has killed',
                  'victims': [{'name': 'Zefon, Miner'}, {'name': 'Olon, Stonecutter'}]}]
        new, _ = ff.merge(people, found, 100, 260)
        self.assertEqual([p['id'] for p in new], [2, 1])
        self.assertIn('Zefon', people['2']['reasons'][0])
        _, news = ff.merge(people, [{'id': 2, 'name': 'Alath', 'kind': 'gone berserk'}], 200, 260)
        self.assertEqual(news[0][1], 'gone berserk')
        self.assertEqual(len(people['2']['reasons']), 2)

    def test_at_most_max(self):
        people = {}
        found = [{'id': n, 'name': 'D%d' % n, 'kind': 'gone insane'} for n in range(20)]
        ff.merge(people, found, 0, 260)
        self.assertEqual(len(people), ff.MAX)


if __name__ == '__main__':
    unittest.main()
