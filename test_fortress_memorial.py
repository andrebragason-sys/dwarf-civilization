import unittest

import fortress_memorial as fm


class Controller:
    def __init__(self, last):
        self.a = {'skills': {'memorial': {'last': last}}}


class MemorialTests(unittest.TestCase):
    def test_slabs_for_waiting_ghosts(self):
        last = {'ghosts': [{'hf': 1, 'queued': False}, {'hf': 2, 'queued': False}, {'hf': 3, 'queued': True}], 'blank': 0}
        self.assertEqual(fm.wants(Controller(last)), {'slab': 2})
        self.assertEqual(fm.wants(Controller(dict(last, blank=2))), {})

    def test_slabs_for_the_unrested_dead_too(self):
        # 0.100.170: a ghost rose from the unburied dead and killed a dyer before its slab was carved.
        self.assertEqual(fm.wants(Controller({'ghosts': [], 'unrested': 44, 'blank': 1})), {'slab': 2})
        self.assertEqual(fm.wants(Controller({'ghosts': [], 'unrested': 0, 'blank': 0})), {})
        self.assertIn('unrested', fm.SOURCE)
        self.assertIn('corpse_parts', fm.SOURCE)

    def test_places_in_the_hall(self):
        skills = {'city': {'site': {'top_z': 128}, 'style': {'plan': 'ring'}}, 'quarry': {'plan': {'start': {'x': 10, 'y': 50}}},
                  'character': {'profile': {'leanings': {'splendour': 90}}}}
        where = fm.places(skills)
        self.assertTrue(where and all(p['z'] == 131 for p in where))
        self.assertNotIn({'x': 62, 'y': 50, 'z': 131}, where)  # The stair is kept clear.


if __name__ == '__main__':
    unittest.main()
