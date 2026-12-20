"""Entry point kept at the top level after the 2026-12-20 layout: runs harness/setup_wizard.py."""
import runpy, sys
from pathlib import Path
HARNESS = Path(__file__).resolve().parent / 'harness'
sys.path.insert(0, str(HARNESS))
sys.argv[0] = str(HARNESS / 'setup_wizard.py')
runpy.run_path(str(HARNESS / 'setup_wizard.py'), run_name='__main__')
