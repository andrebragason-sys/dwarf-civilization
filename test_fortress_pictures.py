import pathlib
import tempfile
import unittest

import fortress_pictures as fp


class PictureTests(unittest.TestCase):
    def test_tone_takes_saturation_down_except_special(self):
        red = (220, 30, 30)
        toned = fp.tone(red)
        self.assertLess(max(toned) - min(toned), max(red) - min(red))
        self.assertEqual(fp.tone(red, special=True), red)

    def test_every_scene_draws_a_png(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            for kind in fp.SCENES:
                line = fp.make(d, kind, {'beast': 'Ovus, Forgotten Beast', 'soldiers': 9, 'where': 'cavern', 'child': True,
                                         'blood': True}, 'caption', year=260, tick=5)
                data = (d / line['file']).read_bytes()
                self.assertTrue(data.startswith(b'\x89PNG'))
            self.assertEqual(len((d / 'pictures.jsonl').read_text(encoding='utf-8').splitlines()), len(fp.SCENES))

    def test_moments(self):
        skills = {'defence': {'squad': {'members': 40}, 'last': {'threats': [], 'shut_out': [{'name': 'Ovus, Forgotten Beast', 'kind': 'great beast'}]}},
                  'follow': {'people': {'7': {'name': 'Alath, Dwarven Child', 'child': True, 'reasons': ['a child who has killed (Zefon)']}}}}
        found = fp.moments(skills, {'year': 260, 'tick': 200000}, {})
        kinds = {k for _, k, _, _, _ in found}
        self.assertEqual(kinds, {'beast', 'followed'})
        self.assertEqual(fp.moments(skills, {'year': 260, 'tick': 200000}, {'done': [k for k, *_ in found]}), [])


if __name__ == '__main__':
    unittest.main()
