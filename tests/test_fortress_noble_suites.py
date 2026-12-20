import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.230: the rulers' rooms are the nobles' suites (bedroom, office, dining room), most demanding post first."""
import unittest

import fortress_rooms as fr


class NobleSuites(unittest.TestCase):
    def test_suites_go_to_posts_that_ask_for_rooms(self):
        snap = {'officers': [{'id': 1, 'code': 'MAYOR', 'office': 500, 'bedroom': 500, 'dining': 500, 'boxes': 2,
                              'cabinets': 1, 'racks': 1, 'stands': 1},
                             {'id': 1, 'code': 'SHERIFF', 'office': 100, 'bedroom': 100, 'dining': 100},
                             {'id': 2, 'code': 'BOOKKEEPER', 'office': 1}, {'id': 4, 'code': 'BROKER'}]}
        memory = {}
        suites = fr.assign_suites(memory, snap)
        self.assertEqual(suites['city_rulers1:0']['unit'], 1)          # the mayor first
        self.assertEqual((suites['city_rulers1:0']['boxes'], suites['city_rulers1:0']['racks']), (2, 1))
        self.assertEqual(suites['city_rulers1:1']['unit'], 2)
        self.assertEqual(len(suites), 2)                                # the broker's post asks for no rooms
        # Kept once given; freed when the post is lost.
        snap['officers'] = [o for o in snap['officers'] if o['id'] != 1]
        suites = fr.assign_suites(memory, snap)
        self.assertEqual(list(suites), ['city_rulers1:1'])


if __name__ == '__main__':
    unittest.main()
