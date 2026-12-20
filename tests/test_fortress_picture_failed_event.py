import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PictureFailedEventTest(unittest.TestCase):
    """0.100.287: no loop.event(...) call passes kind= (GoalLoop.event's own first argument is `kind`)."""

    def test_no_kind_keyword_to_event(self):
        bad = []
        for path in ROOT.glob('fortress_*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'event':
                    if any(k.arg == 'kind' for k in node.keywords):
                        bad.append('%s:%d' % (path.name, node.lineno))
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
