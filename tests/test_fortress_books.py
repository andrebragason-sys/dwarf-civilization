import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_books as fb


class Controller:
    def __init__(self, last):
        self.a = {'skills': {'books': {'last': last}}}


class BooksTests(unittest.TestCase):
    def test_paper_for_scholars(self):
        self.assertEqual(fb.paper_for({'libraries': [{'scholars': 3}, {'scholars': 1}]}), 6)
        self.assertEqual(fb.paper_for({'libraries': []}), 5)

    def test_the_paper_chain(self):
        last = {'libraries': [{'scholars': 3}, {'scholars': 3}], 'blank_quires': 2, 'sheets': 5, 'slurry': 2,
                'paper_plants': 4, 'screw_press': 1, 'quern': 1}
        self.assertEqual(fb.wants(Controller(last)), {'quire': 3, 'paper': 2, 'slurry': 3})

    def test_no_press_no_paper(self):
        last = {'libraries': [{'scholars': 1}], 'slurry': 4, 'screw_press': 0, 'quern': 1, 'paper_plants': 0}
        self.assertEqual(fb.wants(Controller(last)), {})

    def test_enough_paper(self):
        last = {'libraries': [{'scholars': 1}], 'blank_quires': 9, 'sheets': 4, 'paper_plants': 9, 'quern': 1}
        self.assertEqual(fb.wants(Controller(last)), {})


if __name__ == '__main__':
    unittest.main()
