"""The game went down: start it again and go on from its newest save (0.100.396).

On 2026-12-22 at 17:17 Dwarf Fortress crashed inside DFHack, and the harness called into nothing until somebody looked. A
player starts the game again and loads the last autosave; so does the keeper ("Keep Dwarf Civilization Running"), which asks
every half minute which fort is loaded (fortress_whichfort):

  * only after a crash: the game is not running, and it left a crash log as the last thing it did. A game the owner closed
    leaves none, and stays closed;
  * the game is started, its title screen waited for, and the newest save written is loaded through the title screen's own
    choices (fortress_refresh.load: only what the screen shows is clicked);
  * the fort that comes back must be the same site. A save that will not load is passed over for the one before it;
  * three starts for one crash and six in a day at the most; what happened is written to the fort's history.
"""
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / 'autonomy-runtime'
STATE = RUNTIME / 'revive.json'
TRIES = 3
A_DAY = 6
START_WAIT = 6 * 60
NOT_SAVES = ('current',)


def running(run=subprocess.run):
    out = run(['tasklist', '/FI', 'IMAGENAME eq Dwarf Fortress.exe', '/NH'], capture_output=True, text=True, errors='replace').stdout
    return 'dwarf fortress' in out.lower()


def last_crash(game):
    """The newest crash log, when crashing was the last thing the game did; else None."""
    logs = sorted((Path(game) / 'crashlogs').glob('crash_*.txt'), key=lambda p: p.stat().st_mtime)
    gamelog = Path(game) / 'gamelog.txt'
    if not logs or (gamelog.exists() and logs[-1].stat().st_mtime < gamelog.stat().st_mtime - 60):
        return None
    return logs[-1]


def saves(folder):
    """The game's saves, the newest first."""
    found = [p for p in Path(folder).iterdir() if p.is_dir() and p.name.lower() not in NOT_SAVES and any(p.glob('world.*'))]
    return sorted(found, key=lambda p: -max(f.stat().st_mtime for f in p.glob('world.*')))


def read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return default


def tell(kind, **data):
    """A line in the fort's own history."""
    fort = (RUNTIME / 'current-fort.txt')
    try:
        with (ROOT / 'forts' / fort.read_text(encoding='utf-8').strip() / 'history.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time': time.time(), 'event': kind, **data}) + '\n')
    except OSError:
        pass


def maybe(game, runner, save_folder=None, site=None, start=None, is_running=running, sleep=time.sleep, clock=time.monotonic, now=time.time):
    """Start the game again when it crashed. Returns a receipt, or None when there is nothing to do."""
    if (RUNTIME / 'stop').exists() or (RUNTIME / 'no-revive').exists():
        return None
    crash = last_crash(game)
    if crash is None or is_running():
        return None
    state = read(STATE, {})
    recent = [t for t in state.get('starts') or [] if now() - t < 86400]
    tries = state.get('tries', 0) if state.get('crash') == crash.name else 0
    if tries >= TRIES or len(recent) >= A_DAY:
        return None
    site = site if site is not None else read(RUNTIME / 'current-fort.json', {}).get('site')
    save_folder = save_folder or Path(os.environ.get('APPDATA', '')) / 'Bay 12 Games' / 'Dwarf Fortress' / 'save'
    choices = saves(save_folder)
    if site is None or not choices:
        return None
    # The first try takes the newest save, the next the one before it. A crash while reviving belongs to the same trouble.
    save = choices[min(tries, len(choices) - 1)].name
    state = {'crash': crash.name, 'tries': tries + 1, 'starts': recent + [now()], 'save': save}
    STATE.write_text(json.dumps(state), encoding='utf-8')
    tell('game_revive_begun', crash=crash.name, save=save, attempt=tries + 1)
    (start or (lambda: subprocess.Popen([str(Path(game) / 'Dwarf Fortress.exe')], cwd=str(game))))()
    from fortress_refresh import at_title, load, poll
    receipt = {'ok': False, 'save': save}
    if not poll(runner, 'read', at_title, START_WAIT, sleep, clock):
        receipt.update(stage='start', why='the title screen did not come')
    else:
        sleep(10)
        load(runner, save, site, None, receipt, sleep, clock, folder=True)
    newest = last_crash(game)
    if not receipt['ok'] and newest is not None and newest.name != crash.name:   # It went down again on the way.
        state['crash'] = newest.name
        STATE.write_text(json.dumps(state), encoding='utf-8')
    tell('game_revived' if receipt['ok'] else 'game_revive_failed', **receipt)
    return receipt
