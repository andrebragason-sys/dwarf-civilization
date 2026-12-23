import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fortress_ai import Steward


class BridgeTests(unittest.TestCase):
    def steward(self, game):
        return Steward({'dfhack_executable': 'dfhack-run', 'df_directory': str(game), 'model': 'm', 'bridge': True})

    def answerer(self, folder, stop, reply='pong'):
        """Plays the game's side: takes each request and writes its answer."""
        def loop():
            while not stop.is_set():
                request = folder / 'request.txt'
                if request.exists():
                    ident, script = request.read_text(encoding='utf-8').split('\n')[:2]
                    request.unlink()
                    source = Path(script).read_text(encoding='utf-8')
                    (folder / ('response-%s.tmp' % ident)).write_text(reply + ':' + source, encoding='utf-8')
                    (folder / ('response-%s.tmp' % ident)).replace(folder / ('response-%s.txt' % ident))
                time.sleep(0.01)
        thread = threading.Thread(target=loop, daemon=True)
        thread.start()
        return thread

    def test_lua_goes_through_the_bridge_once_installed(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as game, \
                patch('fortress_ai.ROOT', Path(root)):
            ((Path(root) / 'lua').mkdir(exist_ok=True) or Path(root) / 'lua' / 'bridge.lua').write_text('-- bridge', encoding='utf-8')
            folder = Path(game) / 'dfhack-config' / 'claude-bridge'
            folder.mkdir(parents=True)
            stop = threading.Event()
            self.answerer(folder, stop)
            installed = subprocess.CompletedProcess([], 0, 'BRIDGE_INSTALLED', '')
            with patch('fortress_ai.subprocess.run', return_value=installed) as run:
                steward = self.steward(game)
                self.assertEqual(steward._run('lua', 'print(1)'), 'pong:print(1)')
                self.assertEqual(steward._run('lua', 'print(2)'), 'pong:print(2)')
                self.assertEqual(run.call_count, 1)  # Only the installation used the helper program.
            stop.set()
            self.assertEqual(steward._bridge, 'ok')

    def test_anothers_message_is_let_through_first(self):
        """0.100.484: two spoke at once, and one message was laid over the other."""
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as game, patch('fortress_ai.ROOT', Path(root)):
            folder = Path(game) / 'dfhack-config' / 'claude-bridge'
            folder.mkdir(parents=True)
            other = Path(root) / 'other.lua'
            other.write_text('print(0)', encoding='utf-8')
            (folder / 'request.txt').write_text('9-9\n%s\n' % other, encoding='utf-8')
            steward, stop = self.steward(game), threading.Event()
            steward._bridge = 'ok'
            threading.Timer(0.3, lambda: self.answerer(folder, stop)).start()
            self.assertEqual(steward._bridge_run('print(1)'), 'pong:print(1)')
            self.assertEqual((folder / 'response-9-9.txt').read_text(encoding='utf-8'), 'pong:print(0)')
            stop.set()

    def test_an_unanswered_new_bridge_falls_back_and_nothing_runs_twice(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as game, \
                patch('fortress_ai.ROOT', Path(root)):
            ((Path(root) / 'lua').mkdir(exist_ok=True) or Path(root) / 'lua' / 'bridge.lua').write_text('-- bridge', encoding='utf-8')
            (Path(game) / 'dfhack-config' / 'claude-bridge').mkdir(parents=True)
            answers = iter([subprocess.CompletedProcess([], 0, 'BRIDGE_INSTALLED', ''),
                            subprocess.CompletedProcess([], 0, 'old way', '')])
            with patch('fortress_ai.subprocess.run', side_effect=lambda *a, **k: next(answers)):
                steward = self.steward(game)
                steward.BRIDGE_PROVE = 0.2
                self.assertEqual(steward._run('lua', 'print(1)'), 'old way')
            self.assertFalse((Path(game) / 'dfhack-config' / 'claude-bridge' / 'request.txt').exists())  # Withdrawn.

    def test_a_proven_bridge_waits_through_a_freeze_then_times_out_without_running(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as game, \
                patch('fortress_ai.ROOT', Path(root)):
            (Path(game) / 'dfhack-config' / 'claude-bridge').mkdir(parents=True)
            steward = self.steward(game)
            steward._bridge, steward.BRIDGE_WAIT = 'ok', 0.2
            with self.assertRaises(subprocess.TimeoutExpired):
                steward._run('lua', 'print(1)')
            self.assertIsNone(steward._bridge)


if __name__ == '__main__':
    unittest.main()
