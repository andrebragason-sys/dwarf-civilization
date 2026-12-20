import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fortress_ai import Steward


class NativeCommandTransportTests(unittest.TestCase):
    def test_large_lua_uses_exact_file_and_cleans_up(self):
        source='--'+'x'*40000+'\nprint("read only")'
        seen=[]
        def execute(args,**kwargs):
            self.assertEqual(args[1:3],['lua','-f'])
            path=Path(args[3]);seen.append(path)
            self.assertEqual(path.read_text(encoding='utf-8'),source)
            self.assertFalse(kwargs['shell'])
            return SimpleNamespace(returncode=0,stdout='OK\n',stderr='')
        with tempfile.TemporaryDirectory() as root, patch('fortress_ai.ROOT',Path(root)), patch('fortress_ai.subprocess.run',side_effect=execute):
            steward=Steward({'df_directory':'.','dfhack_executable':'unused','model':'unused'})
            self.assertEqual(steward._run('lua',source),'OK')
            self.assertFalse(seen[0].exists())

    def test_timeout_is_not_retried_and_file_is_removed(self):
        seen=[]
        def timeout(args,**kwargs):
            seen.append(Path(args[3]));raise subprocess.TimeoutExpired(args,20)
        with tempfile.TemporaryDirectory() as root, patch('fortress_ai.ROOT',Path(root)), patch('fortress_ai.subprocess.run',side_effect=timeout) as run:
            steward=Steward({'df_directory':'.','dfhack_executable':'unused','model':'unused'})
            with self.assertRaises(subprocess.TimeoutExpired):steward._run('lua','--'+'x'*7000)
            self.assertEqual(run.call_count,1)
            self.assertFalse(seen[0].exists())


if __name__=='__main__':unittest.main()
