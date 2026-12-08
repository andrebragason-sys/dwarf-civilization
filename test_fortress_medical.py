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


if __name__ == '__main__':
    unittest.main()
