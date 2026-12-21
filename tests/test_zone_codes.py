"""0.100.324: every zone the harness draws names the quickfort code of its own kind.

A noble's tomb was drawn with 't', which quickfort reads as animal training ('T' is the tomb): rooms.lua found no tomb,
drew again every pass, and 80 training zones stood stacked in one tomb by year 282. The codes below are DFHack's
(hack/scripts/internal/quickfort/zone.lua, DF 53)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUICKFORT = {'m': 'MeetingHall', 'b': 'Bedroom', 'h': 'DiningHall', 'n': 'Pen', 'p': 'Pond', 'w': 'WaterSource',
             'j': 'Dungeon', 'f': 'FishingArea', 's': 'SandCollection', 'o': 'Office', 'D': 'Dormitory', 'B': 'Barracks',
             'a': 'ArcheryRange', 'd': 'Dump', 't': 'AnimalTraining', 'T': 'Tomb', 'g': 'PlantGathering', 'c': 'ClayCollection'}
PAIR = re.compile(r"""code=['"]([A-Za-z])['"],\s*type=['"](\w+)['"]|['"]code['"]:\s*['"]([A-Za-z])['"],\s*['"]type['"]:\s*['"](\w+)['"]""")


class ZoneCodeTest(unittest.TestCase):
    def test_every_zone_code_matches_its_kind(self):
        wrong = []
        for path in sorted((ROOT / 'harness').glob('*.py')):
            for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                for m in PAIR.finditer(line):
                    code, kind = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                    if QUICKFORT.get(code) != kind:
                        wrong.append('%s:%d code %r makes %s, not %s' % (path.name, n, code, QUICKFORT.get(code), kind))
        self.assertEqual(wrong, [])

    def test_the_scan_sees_the_pairs(self):
        self.assertTrue(PAIR.search("dict(area, code='T', type='Tomb', owner=1)"))
        self.assertTrue(PAIR.search("{'code': 'b', 'type': 'Bedroom'}"))


if __name__ == '__main__':
    unittest.main()
