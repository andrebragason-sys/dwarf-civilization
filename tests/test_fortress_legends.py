import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""fortress_legends: the world, the artifacts, the wars, fuller dwarf pages and links (owner, 2026-12-11)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fortress_legends as L


class Legends(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / 'fort-progress'
        self.dir.mkdir()

    def write(self, name, data):
        (self.dir / name).write_text(json.dumps(data), encoding='utf-8')

    def test_store_keeps_artifacts_once_seen(self):
        L.store(self.dir, {'status': 'observed', 'artifacts': [{'id': 1, 'here': True}, {'id': 2, 'here': True}], 'people': []})
        L.store(self.dir, {'status': 'observed', 'artifacts': [{'id': 2, 'here': True}], 'people': []})
        arts = {a['id']: a for a in json.loads((self.dir / 'world.json').read_text())['artifacts']}
        self.assertFalse(arts[1]['here'])
        self.assertTrue(arts[2]['here'])

    def test_masked_dwarf_shows_only_posts_and_squads(self):
        world = {'people': {'7': {'born': 100, 'kills': 3, 'gods': [{'name': 'X', 'strength': 99}],
                                  'posts': [{'post': 'mayor', 'from': 260, 'ours': True}], 'squads': []}}}
        with mock.patch.object(L, 'shown', lambda n: 'Shown Name' if n == 'Own Name' else n):
            masked = L.person_lore(world, 7, 'Own Name', {'7'})
            plain = L.person_lore(world, 7, 'Plain Name', {'7'})
        self.assertEqual(set(masked), {'posts', 'squads'})
        self.assertEqual(plain['kills'], 3)
        self.assertEqual(plain['gods'][0]['name'], 'X')

    def test_wars_leave_out_threats_the_dwarves_have_not_found_out(self):
        rows = [{'time': 10, 'event': 'threat_seen', 'threats': [{'kind': 'killed one of ours', 'name': 'Ab Cd, representative'}]},
                {'time': 11, 'event': 'threat_over'},
                {'time': 20, 'event': 'threat_seen', 'threats': [{'kind': 'night creature', 'name': 'Ef, champion'}]},
                {'time': 21, 'event': 'threat_over'},
                {'time': 30, 'event': 'threat_seen', 'threats': [{'kind': 'great beast', 'name': 'Gh, Forgotten Beast'}]},
                {'time': 31, 'event': 'threat_over'}]
        (self.dir / 'history.jsonl').write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')
        (self.dir / 'series.jsonl').write_text('\n'.join(json.dumps({'time': t, 'year': 260, 'tick': t * 5000}) for t in (10, 20, 30)),
                                               encoding='utf-8')
        eps = L.wars(self.dir)
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0]['beasts'], ['Gh, Forgotten Beast'])
        self.assertIn('Gh', eps[0]['title'])

    def test_plural(self):
        self.assertEqual(L.plural('Goblin Hammerman'), 'goblin hammermen')
        self.assertEqual(L.plural('Goblin Thief'), 'goblin thieves')
        self.assertEqual(L.plural('Elf Bowman'), 'elf bowmen')
        self.assertEqual(L.plural('Horse'), 'horses')

    def test_linkify_only_in_story_text_and_once(self):
        page = ('<style>a{}</style><article id="s1"><h4>Urist Mod</h4><p>Urist Mod dug. Urist Mod slept.</p>'
                '<p><a href="x">Urist Mod</a> <img alt="Urist Mod"></p></article><p>Urist Mod outside</p>')
        with mock.patch.object(L, 'link_targets', return_value={'Urist Mod': 'f/live-history.html#cast-1'}):
            out = L.linkify(page, [self.dir])
        self.assertEqual(out.count('class="lorelink"'), 1)
        self.assertIn('<h4>Urist Mod</h4>', out)
        self.assertIn('<p>Urist Mod outside</p>', out)
        self.assertIn('alt="Urist Mod"', out)

    def test_add_nav_once(self):
        page = '<nav class="topnav"><a href="a">A</a></nav>'
        once = L.add_nav(page)
        self.assertIn(L.WORLD_PAGE, once)
        self.assertEqual(L.add_nav(once), once)

    def test_peoples_only_those_we_have_dealings_with(self):
        world = {'civs': [{'id': 1, 'name': 'Ours', 'race': 'dwarves', 'ours': True},
                          {'id': 2, 'name': 'Foes', 'race': 'goblins', 'stance': 'war'},
                          {'id': 3, 'name': 'Strangers', 'race': 'humans'}]}
        (self.dir / 'history.jsonl').write_text(json.dumps({'event': 'caravan_arrived', 'caravans': [{'race': 'DWARF'}]}),
                                                encoding='utf-8')
        civs = L.peoples(world, self.dir)
        self.assertEqual([c['id'] for c in civs], [1, 2])
        self.assertEqual(civs[0]['caravans'], 1)


if __name__ == '__main__':
    unittest.main()
