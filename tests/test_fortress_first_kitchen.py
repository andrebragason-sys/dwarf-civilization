import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.85: the first kitchen on the main level; its workshops retired once the deep levels match them."""
import re
import unittest
from pathlib import Path

import fortress_skills as fs

LUA = (Path(__file__).resolve().parent.parent / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')


class FirstKitchen(unittest.TestCase):
    def test_first_kitchen_beside_a_main_level_workshop(self):
        self.assertIn('out.kitchens==0 and p.home_z', LUA)
        self.assertIn('w.z==p.home_z', LUA)
        self.assertIn('if kitchens_wanted and out.kitchens<kitchens_wanted then', LUA)

    def test_retiring_needs_as_many_finished_deep(self):
        self.assertIn('(deep[k] or 0)>=#list', LUA)
        self.assertIn('dfhack.buildings.deconstruct(b)', LUA)
        self.assertIn('df.job_type.DestroyBuilding', LUA)

    def test_nothing_is_retired_before_deep_workshop_rooms_are_begun(self):
        skills = {'quarry': {'plan': {'quarry_z': 123}}, 'rooms': {'rooms': {'deep_hall': {'status': 'done'}}}}
        self.assertIsNone(fs.deep_workshops_level(skills))
        skills['rooms']['rooms']['works'] = {'status': 'furnishing'}
        self.assertEqual(fs.deep_workshops_level(skills), 123)

    def test_payload_carries_the_levels(self):
        seen = {}

        class Steward:
            def _run(self, kind, code):
                seen['code'] = re.sub(r'\\(\d{3})', lambda m: chr(int(m.group(1))), code.split('\n')[0])
                return 'DIRECT_RESULT:{"jobs":{},"added":{}}'

        fs.direct_jobs(Steward(), {'save': 's', 'site': 1}, {'meal': 10}, home_z=128, deep_z=123)
        self.assertIn('"home_z": 128', seen['code'])
        self.assertIn('"deep_z": 123', seen['code'])
        fs.direct_jobs(Steward(), {'save': 's', 'site': 1}, {'meal': 10}, home_z=128)
        self.assertNotIn('deep_z', seen['code'])


if __name__ == '__main__':
    unittest.main()
