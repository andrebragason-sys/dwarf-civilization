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
        self.assertEqual(set(DATA['types']) - set(js_list('TYPES')) - {'works3d'}, set())   # the 3D tab has its own list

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

    def test_one_tile_standard(self):
        # 0.100.366 (owner 2026-12-22 09:32: "make sure we use only one standard, and have it be the newer one"): the
        # district layouts, great works and burial halls use the grid plans' colours, in light and dark mode alike.
        self.assertEqual(EDITOR.count('--R:'), 1)
        self.assertIn('--R:#5f574f;--S:#d8c9a3;--F:#e9dfc8;--D:#8a5a2b;--C:#2f7fb8', EDITOR)
        self.assertIn("['#','Rock','#5f574f']", EDITOR)
        self.assertIn("['S','Corridor','Paint corridor or plaza (drag).']", EDITOR)
        self.assertNotIn("'Street'", EDITOR)
        self.assertIn('function roomKind(r)', EDITOR)

    def test_districts_paint_with_the_same_brushes(self):
        # 0.100.367 (owner 2026-12-22 09:47: "the whole list of tools doesnt seem to be available when editing barracks"):
        # the districts open as grid plans with every brush, and are saved back as rooms (no grid in the file).
        self.assertIn("const DISTRICTS=['civic','barracks','guilds','temple'];", EDITOR)
        self.assertIn('function toView(e)', EDITOR)
        self.assertIn('function fromView(e)', EDITOR)
        self.assertIn("if(Array.isArray(e.tiles))delete e.grid;", EDITOR)
        for k in ('civic', 'barracks', 'guilds', 'temple'):
            for e in DATA['types'][k]:
                self.assertNotIn('grid', e)
                self.assertIn('tiles', e)

    def test_tools_stay_in_view(self):
        # 0.100.366 (owner 09:33): the toolbar stays at the top while the layouts scroll.
        self.assertIn('position:sticky;top:0;z-index:10', EDITOR)
        self.assertIn('#toolCard{position:sticky;top:0', EDITOR)
        self.assertLess(EDITOR.index('id="toolCard"'), EDITOR.index('<h2>Layouts by type</h2>'))

    def test_cores_have_their_own_checks(self):
        self.assertIn("if(kind==='cores'){", EDITOR)
        self.assertIn('The great stair must be one 2x2 block of X', EDITOR)


if __name__ == '__main__':
    unittest.main()
