"""Entry point kept at the top level after the 2026-12-20 layout: runs harness/fortress_blog.py.

One build at a time (2026-12-22): the live-page syncer and the storyteller's run both build the site; two builds at
once once left the charts page half written (the second wrote the bare page and stopped before the 3D views and the
almanac were added). A build waits up to ten minutes for the one before it to finish."""
import os, runpy, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent
HARNESS = ROOT / 'harness'
sys.path.insert(0, str(HARNESS))
sys.argv[0] = str(HARNESS / 'fortress_blog.py')


def one_at_a_time(wait=600):
    """An OS lock on autonomy-runtime/blog-build.lock, released when this process ends, however it ends."""
    if os.name != 'nt':
        return None
    import msvcrt
    (ROOT / 'autonomy-runtime').mkdir(exist_ok=True)
    f = open(ROOT / 'autonomy-runtime' / 'blog-build.lock', 'a+')
    until = time.time() + wait
    while True:
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return f
        except OSError:
            if time.time() > until:
                return None  # Build anyway rather than never.
            time.sleep(2)


_LOCK = one_at_a_time()
runpy.run_path(str(HARNESS / 'fortress_blog.py'), run_name='__main__')
