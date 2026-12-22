import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.396: a game that crashed is started again; one the owner closed is left alone."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fortress_revive as fr


class Revive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.game, self.save, self.run = self.root / 'game', self.root / 'save', self.root / 'autonomy-runtime'
        (self.game / 'crashlogs').mkdir(parents=True)
        self.run.mkdir()
        self.file(self.game / 'gamelog.txt', 1000)
        self.file(self.game / 'crashlogs' / 'crash_1.txt', 1005)
        for name, t in (('current', 990), ('autosave 1', 980), ('autosave 3', 700), ('region10', 100)):
            self.file(self.save / name / 'world.sav', t)
        self.patches = [patch.object(fr, 'RUNTIME', self.run), patch.object(fr, 'STATE', self.run / 'revive.json'), patch.object(fr, 'ROOT', self.root)]
        for p in self.patches:
            p.start()
        self.started, self.clicks = [], []

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def file(self, path, t):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('x')
        os.utime(path, (t, t))

    def runner(self, loads=True):
        def run(source):
            p = json.loads(source.split("decode(", 1)[1].split(');', 1)[0].strip('"\'[]=').replace('\\"', '"'))
            self.clicks.append(p)
            answer = {'read': {'ok': True, 'focus': 'title/Default'}, 'title': {'ok': True}, 'world': {'ok': True}, 'pick': {'ok': True},
                      'status': {'map': loads, 'site': 7, 'save': p.get('save')}}[p['phase']]
            return 'REFRESH_RESULT:' + json.dumps(answer)
        return run

    def go(self, loads=True, running=False):
        t = [0]
        def clock():
            t[0] += 60
            return t[0]
        with patch('fortress_autonomy.lua_string', side_effect=lambda s: "'" + s + "'"):
            return fr.maybe(self.game, self.runner(loads), self.save, 7, start=lambda: self.started.append(1),
                            is_running=lambda: running, sleep=lambda s: None, clock=clock, now=lambda: 5000)

    def test_a_crash_is_answered_with_the_newest_save(self):
        got = self.go()
        self.assertTrue(got['ok'])
        self.assertEqual((got['save'], len(self.started)), ('autosave 1', 1))
        self.assertTrue([c for c in self.clicks if c['phase'] == 'pick' and c['folder'] and c['save'] == 'autosave 1'])

    def test_a_game_the_owner_closed_stays_closed(self):
        self.file(self.game / 'gamelog.txt', 9000)          # it went on long after that crash, then was closed
        self.assertIsNone(self.go())
        self.assertEqual(self.started, [])

    def test_nothing_while_it_runs_or_is_stopped(self):
        self.assertIsNone(self.go(running=True))
        (self.run / 'stop').write_text('')
        self.assertIsNone(self.go())
        self.assertEqual(self.started, [])

    def test_a_save_that_will_not_load_is_passed_over_and_it_gives_up_in_the_end(self):
        got = [self.go(loads=False) for _ in range(4)]
        self.assertEqual([g and g['save'] for g in got], ['autosave 1', 'autosave 3', 'region10', None])


if __name__ == '__main__':
    unittest.main()
