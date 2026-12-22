"""The layout editor knows every layout type and every tile in layouts.js (0.100.364; owner 2026-12-22 09:18: "are all
of these layouts loadable in the layout editor?" - the centre cores were checked against the one-stair rule and the
grand tavern's well room had no tile)."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITOR = (ROOT / 'layouts' / 'editor.html').read_text(encoding='utf-8')
TEXT = (ROOT / 'layouts' / 'layouts.js').read_text(encoding='utf-8')
DATA = json.loads(TEXT[TEXT.index('{'):TEXT.rindex('}') + 1])


def js_list(name):
    m = re.search(name + r"=\[([^\]]*)\]", EDITOR)
    return re.findall(r"'([^']+)'", m.group(1))


class EditorTest(unittest.TestCase):
    def test_every_type_is_listed(self):
        self.assertEqual(set(DATA['types']) - set(js_list('TYPES')), set())

    def test_grid_types(self):
        grids = {k for k, v in DATA['types'].items() if any(isinstance(e, dict) and 'grid' in e for e in v)}
        self.assertEqual(grids - set(js_list('GRID_TYPES')), set())

    def test_every_tile_has_a_brush(self):
        tiles = set(re.findall(r"\['(.)','(?:[^'\\]|\\.)+','#[0-9a-f]{6}'\]", EDITOR))
        used = set()
        for k, v in DATA['types'].items():
            for e in v:
                for row in (e.get('grid') or []) if isinstance(e, dict) else []:
                    used |= set(row)
        self.assertEqual(used - tiles, set())

    def test_cores_have_their_own_checks(self):
        self.assertIn("if(kind==='cores'){", EDITOR)
        self.assertIn('The great stair must be one 2x2 block of X', EDITOR)


if __name__ == '__main__':
    unittest.main()
