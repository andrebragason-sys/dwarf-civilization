import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_medical as fm


class Controller:
    def __init__(self, last):
        self.a = {'skills': {'medical': {'last': last}}}


class MedicalTests(unittest.TestCase):
    def test_diagnosers(self):
        self.assertEqual(fm.diagnosers_wanted(30), 4)
        self.assertEqual(fm.diagnosers_wanted(120), 8)
        self.assertEqual(fm.diagnosers_wanted(105, 77), 17)
        self.assertEqual(fm.diagnosers_wanted(105, 200), 17)

    def test_crutches_for_the_waiting(self):
        last = {'hospitals': [{}, {}], 'needs': {'rq_crutch': 48}, 'crutches': 3, 'splints': 3}
        self.assertEqual(fm.wants(Controller(last)), {'crutch': 6, 'splint': 6})

    def test_enough(self):
        last = {'hospitals': [{}], 'needs': {}, 'crutches': 5, 'splints': 5}
        self.assertEqual(fm.wants(Controller(last)), {})

    def test_wounded_without_a_hospital_put_it_first(self):
        # 0.100.143: Brassvessels' wounded died of thirst with no hospital zone.
        from types import SimpleNamespace
        from unittest import mock
        events = []
        loop = SimpleNamespace(event=lambda name, **k: events.append(name), save=lambda: None)
        c = SimpleNamespace(a={'skills': {}}, loop=loop, steward=None)
        snap = {'citizens': 136, 'save': 'x', 'site': 1, 'year': 262, 'tick': 1000}
        result = {'needs': {}, 'hospitals': [], 'wounded': 30}
        with mock.patch.object(fm, 'idle', return_value=False), mock.patch.object(fm, 'due', return_value=True), \
                mock.patch.object(fm, 'run', return_value=result):
            message = fm.step(c, snap)
            self.assertIn('no hospital', message)
            self.assertEqual(c.a['skills']['rooms']['urgent_rooms'], ['hospital'])
            self.assertIn('no_hospital', events)
            result['hospitals'] = [{}]
            fm.step(c, snap)
            self.assertEqual(c.a['skills']['rooms']['urgent_rooms'], [])


if __name__ == '__main__':
    unittest.main()
