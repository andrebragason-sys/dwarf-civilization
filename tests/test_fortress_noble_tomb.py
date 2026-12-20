import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.244: a noble whose post asks for a tomb gets one of the rulers' rooms as her tomb."""
import unittest

import fortress_rooms as fr


def officer(uid, code, **req):
    return dict({'id': uid, 'code': code, 'office': 0, 'bedroom': 0, 'dining': 0, 'tomb': 0}, **req)


class NobleTombTests(unittest.TestCase):
    def test_a_baroness_gets_a_suite_and_a_tomb(self):
        mem = {}
        snap = {'officers': [officer(1, 'BARON', office=500, bedroom=500, dining=500, tomb=500),
                             officer(2, 'MAYOR', office=500, bedroom=500, dining=500)]}
        suites = fr.assign_suites(mem, snap)
        self.assertEqual(mem['noble_tombs'], {'city_rulers4:1': {'unit': 1, 'code': 'BARON', 'tomb': 500}})
        self.assertNotIn('city_rulers4:1', suites)            # The tomb room is nobody's bedroom.
        self.assertEqual({v['unit'] for v in suites.values()}, {1, 2})

    def test_the_tomb_is_freed_with_the_post(self):
        mem = {'noble_tombs': {'city_rulers4:1': {'unit': 1, 'code': 'BARON', 'tomb': 500}}}
        fr.assign_suites(mem, {'officers': []})
        self.assertEqual(mem['noble_tombs'], {})


if __name__ == '__main__':
    unittest.main()
