import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_site as fs

PAGE = ('<html><head><style></style></head><body><nav class="topnav"><a href="#x">x</a></nav><div class="streammain">'
        '<article id="dispatch-1" class="story"><p class="meta"><span class="kind">Dispatch</span>3 Slate, year 263 · x</p>'
        '<p class="diary">Urist Lokum counted the casks.</p></article>'
        '<article id="year-262" class="story"><p class="meta"><span class="kind">Chronicle of year 262</span>Full Casks · x</p>'
        '<h4>Full Casks</h4><p>Bomrek Ezum dug.</p></article></div></body></html>')


class SiteTest(unittest.TestCase):
    def test_navigation_added_once(self):
        page = fs.navigation(PAGE)
        self.assertIn('yearjump', page)
        self.assertEqual(fs.navigation(page), page)
        self.assertIn('The year in review', fs.review_link(PAGE))

    def test_story_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / 'saga.json').write_text(json.dumps({'cast': {'1': {'id': 1, 'name': 'Urist Lokum Ezum'},
                                                              '2': {'id': 2, 'name': 'Bomrek Ezum'}}}), encoding='utf-8')
            arts = fs.story_index(PAGE, 'blog.html')
            self.assertEqual([a['year'] for a in arts], [263, 262])
            fs.write_story_links([d], arts)
            links = json.loads((d / 'story-links.json').read_text(encoding='utf-8'))
            self.assertEqual(links['1'][0]['id'], 'dispatch-1')
            self.assertEqual(links['2'][0]['id'], 'year-262')


if __name__ == '__main__':
    unittest.main()
