"""Claude's job runner, kept running (0.78.0; owner, 2026-12-07 22:27: "make it so
that you can stop and start the job runner").

`!Claude Job.cmd` runs the jobs Claude writes (tests, restarts, pushes) on this
computer. It writes a heartbeat (`_claude/runner.alive`) every two seconds and
stops when `_claude/runner-control` says "stop". Once a minute the overseer looks:
when the control file says "run" (or is missing) and the heartbeat is older than
five minutes (no job takes that long), it starts the runner again, minimised.
So Claude can stop the runner (write "stop") and start it (write "run") without
anyone at the computer.
"""
import os
import subprocess
import time

from fortress_ai import ROOT

FOLDER = ROOT / '_claude'
CONTROL = FOLDER / 'runner-control'
ALIVE = FOLDER / 'runner.alive'
SCRIPT = ROOT / '!Claude Job.cmd'
STALE = 300   # Seconds without a heartbeat before the runner counts as stopped.
EVERY = 60    # Seconds between looks; and between two launches.


def wanted():
    try:
        return CONTROL.read_text(encoding='utf-8', errors='replace').strip().lower() != 'stop'
    except OSError:
        return True


def age(now=None):
    try:
        return (now or time.time()) - ALIVE.stat().st_mtime
    except OSError:
        return float('inf')


def launch():
    subprocess.Popen('start "Claude job runner" /min "%s"' % SCRIPT, shell=True, cwd=str(ROOT),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def step(controller, now=None, system=os.name):
    memory = controller.a.setdefault('runner', {})
    now = now or time.time()
    if system != 'nt' or not SCRIPT.exists() or now - memory.get('looked', 0) < EVERY:
        return None
    memory['looked'] = now
    if not wanted() or age(now) < STALE or now - memory.get('launched', 0) < STALE:
        return None
    try:
        launch()
    except OSError as exc:
        controller.loop.event('runner_start_failed', error=str(exc))
        return None
    memory['launched'] = now
    controller.loop.event('runner_started', heartbeat_age=None if age(now) == float('inf') else round(age(now)))
    return None
