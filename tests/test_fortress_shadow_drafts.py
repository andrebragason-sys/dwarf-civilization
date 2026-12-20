import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import time
import types
import unittest
from pathlib import Path

import fortress_scribe as fs


class ShadowTest(unittest.TestCase):
    def test_drafts_are_checked_and_kept_not_committed(self):
        d = Path(tempfile.mkdtemp())
        record = {'id': 'dispatch-1', 'kind': 'dispatch', 'job': {}}
        scribe = types.SimpleNamespace(problems=lambda r, t: [], fact_problems=lambda r, t: ['names Urist, not in the facts'])
        calls = {}
        def write(name, work, done, fail=None):
            calls['name'] = name
            return done('A short dispatch from the hold.')
        events = []
        def event(kind, **data):  # the real GoalLoop.event signature (0.100.280: a 'kind=' keyword clashed with it)
            events.append((kind, data))
        c = types.SimpleNamespace(scribe=scribe, loop=types.SimpleNamespace(directory=d, event=event), write=write)
        orig = fs.local_work
        fs.local_work = lambda controller, rec: (lambda: 'x')
        try:
            fs.start_shadow(c, record)
        finally:
            fs.local_work = orig
        self.assertTrue((d / 'shadow' / 'dispatch-1.txt').exists())
        row = json.loads((d / 'shadow.jsonl').read_text(encoding='utf-8').splitlines()[0])
        self.assertEqual(row['problems'], ['names Urist, not in the facts'])
        stats = fs.shadow_stats(d)
        self.assertEqual((stats['drafts'], stats['passed']), (1, 0))
        self.assertIn('Shadow draft', calls['name'])
        self.assertEqual(events[-1][0], 'shadow_draft')
        self.assertEqual(events[-1][1]['story_kind'], 'dispatch')

    def test_stats_count_each_draft_once(self):
        d = Path(tempfile.mkdtemp())
        rows = [{'id': 'v1', 'kind': 'voice', 'problems': []}, {'id': 'v1', 'kind': 'voice', 'problems': ['the local model failed']}]
        (d / 'shadow.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
        stats = fs.shadow_stats(d)
        self.assertEqual((stats['drafts'], stats['passed']), (1, 1))

    def test_only_routine_kinds(self):
        self.assertEqual(fs.SHADOW_KINDS, ('entry', 'dispatch', 'epitaph', 'voice'))


if __name__ == '__main__':
    unittest.main()
