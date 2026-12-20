"""Entry point kept at the top level after the 2026-12-20 layout: runs harness/fortress_whichfort.py."""
import runpy, sys
from pathlib import Path
HARNESS = Path(__file__).resolve().parent / 'harness'
sys.path.insert(0, str(HARNESS))
sys.argv[0] = str(HARNESS / 'fortress_whichfort.py')
runpy.run_path(str(HARNESS / 'fortress_whichfort.py'), run_name='__main__')
