"""Entry point kept at the top level after the 2026-12-20 layout: runs harness/story_queue.py."""
import runpy, sys
from pathlib import Path
HARNESS = Path(__file__).resolve().parent / 'harness'
sys.path.insert(0, str(HARNESS))
sys.argv[0] = str(HARNESS / 'story_queue.py')
runpy.run_path(str(HARNESS / 'story_queue.py'), run_name='__main__')
