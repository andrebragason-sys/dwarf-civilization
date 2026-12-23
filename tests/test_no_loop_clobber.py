"""0.100.322: no rule function may overwrite one of its own earlier numbers inside a loop and read it afterwards.

fortress_skills.brew_step's clothes loop reused `target`, the drink target, from 0.100.43 to 0.100.320: the stills
stood idle with 19 drinks for 133 dwarves. This scans the harness's own files (the storyteller's are its own) for
the same shape: a name set at the top of a function, set again inside a loop without reading it, and read after the
loop. The cases below were each read and are meant (a search keeping its best, a running position, a reused list)."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = ('fortress_blog', 'fortress_live', 'fortress_lore', 'fortress_story', 'fortress_storyteller', 'fortress_almanac',
        'fortress_site', 'fortress_freshness')
MEANT = {
    ('fortress_beastlook', 'look', 'm'), ('fortress_beastlook', 'colour_word', 'base'),
    ('fortress_deep', 'deepest_point', 'best'), ('fortress_depths', 'bands', 'z'),
    ('fortress_floorplans', 'city_v2', 'got'), ('fortress_levelplan', 'exit_band', 'cur'),
    ('fortress_overseer', 'writer_at', 'found'), ('fortress_quarter', 'add_wing', 'best'),
    ('fortress_rooms', 'wanted', 'before'), ('fortress_scene', 'draw_portrait', 'ground'),
    ('fortress_trade', 'liaison_step', 'met'),
    ('fortress_trade', 'liaison_step', 'baron'),
    ('fortress_tribunal', 'confessions', 'found'), ('fortress_world_ui', 'carry_out', 'seen'),
    ('fortress_floor_grid', 'fit', 'best'),   # 0.100.357: the best arrangement so far, kept over the tries
    ('fortress_stalls', 'handle', 'got'), ('fortress_stalls', 'step', 'pick'),   # 0.100.370: the act the talk ended in; the trouble taken up
    ('fortress_refresh', 'reload', 'picked'),   # 0.100.361: the save row found, the world rows tried until it shows
}


def names(node):
    return {m.id for m in ast.walk(node) if isinstance(m, ast.Name)}


def clobbers(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        top = {}
        for i, st in enumerate(fn.body):
            if isinstance(st, ast.Assign):
                for t in st.targets:
                    for n in names(t):
                        top.setdefault(n, i)
            if i == 0:
                continue
            for loop in (n for n in ast.walk(st) if isinstance(n, ast.For)):
                for a in ast.walk(loop):
                    if not isinstance(a, ast.Assign):
                        continue
                    for t in a.targets:
                        if (isinstance(t, ast.Name) and t.id in top and top[t.id] < i and t.id not in names(a.value)
                                and t.id != 'self' and any(isinstance(m, ast.Name) and m.id == t.id and isinstance(m.ctx, ast.Load)
                                                           for later in fn.body[i + 1:] for m in ast.walk(later))):
                            yield (path.stem, fn.name, t.id, a.lineno)


class NoLoopClobberTest(unittest.TestCase):
    def test_no_new_clobbers(self):
        found = [c for p in sorted((ROOT / 'harness').glob('*.py')) if not p.stem.startswith(SKIP)
                 for c in clobbers(p) if c[:3] not in MEANT]
        self.assertEqual(found, [], 'a name overwritten in a loop and read after it: give the loop its own name')

    def test_it_would_have_caught_the_drink_target(self):
        import tempfile
        src = ("def brew(state):\n    target = state['citizens'] * 10\n    for kind in ('shirt', 'socks'):\n"
               "        target = 4\n    return state['drink'] < target\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'fortress_x.py'
            p.write_text(src, encoding='utf-8')
            self.assertEqual([c[:3] for c in clobbers(p)], [('fortress_x', 'brew', 'target')])


if __name__ == '__main__':
    unittest.main()
