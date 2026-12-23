"""Save the fort, return to the title and load it again when the game's dead clouds pile up (0.100.361).

Owner 2026-12-22 00:27, asked whether the harness may save and reload by itself when the dead clouds pile up:
"I say yes, if it is possible". On 2026-12-21 51,854 of Brassvessels' 51,876 flows were dead and still in the list the
game walks; the game sat silent for half an hour at a time and only a reload empties that list. The first reload, by
hand, took the flows from 52,637 to 0 (save 26 minutes while the game crawled; load 40 seconds).

The cleanup says `reload_wanted` above DEAD_FLOWS_RELOAD dead flows. At the next quiet moment (no alert, no invader
loose, no strange mood, no autosave) this service drives the game's own screens through lua/refresh.lua, one phase a
call: save over the save in use, wait for the title, Continue, the save's world, the save, and wait for the map. Lessons
of the first run are kept here: the title screen's fields are never set by hand (that crashed the game at 01:28 on
2026-12-22); only what the screen shows is clicked.
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import idle

SOURCE = (ROOT / 'lua' / 'refresh.lua').read_text(encoding='utf-8')
REAL_GAP = 6 * 3600          # never more than one reload in six hours of real time
SAVE_WAIT = 75 * 60          # the first save took 26 minutes on a crawling game
TITLE_WAIT = 5 * 60
LOAD_WAIT = 20 * 60
POLL = 15
BACK_LOOKS = 4               # looks at the fort's own screen before the save menu is asked for again
TRY_AGAIN = 3600             # after a save that never began
WORLD_TRIES = 6
LOST = 1200                  # a fort that comes back more than a day younger was loaded from the wrong save


def newest_written(since, folder=None):
    """0.100.431: the save folder the game has just written, by its file's date, or None."""
    import os
    from pathlib import Path
    from fortress_revive import saves
    folder = Path(folder or Path(os.environ.get('APPDATA', '')) / 'Bay 12 Games' / 'Dwarf Fortress' / 'save')
    try:
        first = saves(folder)[0]
        return first.name if max(f.stat().st_mtime for f in first.glob('world.*')) >= since else None
    except (OSError, IndexError):
        return None


def call(runner, phase, **extra):
    from fortress_autonomy import lua_string
    payload = dict(extra, phase=phase)
    output = runner('local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REFRESH_RESULT:' not in output:
        raise RuntimeError('No refresh receipt')
    return json.JSONDecoder().raw_decode(output.split('REFRESH_RESULT:', 1)[1].lstrip())[0]


def poll(runner, phase, test, wait, sleep=time.sleep, clock=time.monotonic, **extra):
    """Call a phase every POLL seconds until `test` holds; a game busy saving or loading does not answer, so failed
    calls are waited through. Returns the answer that passed, or None when `wait` seconds ran out."""
    end = clock() + wait
    while True:
        try:
            answer = call(runner, phase, **extra)
            if test(answer):
                return answer
        except Exception:
            answer = None
        if clock() >= end:
            return None
        sleep(POLL)


def at_title(answer):
    return str(answer.get('focus') or '').startswith('title')


def reload(runner, save, site, fort, sleep=time.sleep, clock=time.monotonic, written=newest_written):
    """Save, quit to the title and load `save` again. Returns a receipt {ok, stage, why, ...}."""
    started, wall = clock(), time.time()
    receipt = {'ok': False, 'save': save}
    check = call(runner, 'check')
    receipt['flows_before'] = check.get('flows')
    if not check.get('ok'):
        receipt.update(stage='check', why=check.get('why') or 'not quiet')
        return receipt
    quit_ = call(runner, 'quit')
    if not quit_.get('ok'):
        receipt.update(stage='quit', why=quit_.get('why'))
        return receipt
    # The second click of the save menu has missed once (the sub-menu was not drawn yet): click it again if it shows.
    nudged = []

    def saved(answer):
        if at_title(answer):
            return True
        if not nudged and any('Save to this timeline' in row or 'Save to timeline folder: region' in row for row in answer.get('rows') or []):
            nudged.append(call(runner, 'where'))
            return False
        # 0.100.453: a game that is saving does not answer. One that answers from the fort's own screen has not begun: the menu is
        # asked for again, twice at most, and then it is given up instead of waiting for the title for an hour.
        if str(answer.get('focus') or '').startswith('dwarfmode/Default'):
            back.append(answer)
            if len(back) % BACK_LOOKS == 0:
                if len(back) >= 3 * BACK_LOOKS:
                    return True
                call(runner, 'quit')
        return False
    back = []
    answer = poll(runner, 'read', saved, SAVE_WAIT, sleep, clock)
    if not answer or not at_title(answer):
        receipt.update(stage='save', why='the title did not come back' if not answer else 'the save menu did not take the choice')
        return receipt
    receipt['saved_after'] = int(clock() - started)
    # 0.100.431: what was just written is what is loaded. Hallcages was saved to its timeline's folder (region10) and loaded from
    # the autosave it had been playing in: seventy-five days, a well and ten storerooms were gone.
    fresh = written(wall - 5)
    receipt['written'] = fresh
    if fresh:
        receipt['save'] = fresh
    load(runner, fresh or save, site, fort, receipt, sleep, clock, folder=bool(fresh))
    lost = (check.get('at') or 0) - (receipt.get('at') or check.get('at') or 0)
    if receipt.get('ok') and lost > LOST:
        receipt['lost'] = lost
        if fresh and poll(runner, 'leave', lambda a: a.get('ok'), 120, sleep, clock) and poll(runner, 'read', at_title, TITLE_WAIT, sleep, clock):
            receipt['ok'] = False
            load(runner, fresh, site, fort, receipt, sleep, clock, folder=True)
            receipt['lost'] = (check.get('at') or 0) - (receipt.get('at') or 0)
    receipt['seconds'] = int(clock() - started)
    return receipt


def load(runner, save, site, fort, receipt, sleep=time.sleep, clock=time.monotonic, folder=False):
    """From the title screen into the fort: Continue, the save's world, the save, and wait for the map. `folder`: the save in
    that very folder (after a crash the newest autosave, fortress_revive), not the timeline's active save."""
    if not poll(runner, 'title', lambda a: a.get('ok'), TITLE_WAIT, sleep, clock):
        receipt.update(stage='title', why='no Continue choice')
        return receipt
    sleep(5)
    picked = pick(runner, save, fort, receipt, sleep, clock, folder)
    if not picked:
        receipt.update(stage='pick', why=receipt.get('why') or 'the save was not under any world of its name')
        return receipt
    status = poll(runner, 'status', lambda a: a.get('map') and a.get('site') == site, LOAD_WAIT, sleep, clock)
    if not status:
        receipt.update(stage='load', why='the fort did not come back')
        return receipt
    receipt.update(ok=True, stage='done', flows_after=status.get('flows'), loaded_save=status.get('save'), at=status.get('at'))
    return receipt


def pick(runner, save, fort, receipt, sleep, clock, folder):
    """The save clicked under the world that holds it: worlds may share a name, so they are tried in turn."""
    for n in range(1, WORLD_TRIES + 1):
        world = poll(runner, 'world', lambda a: a.get('ok') or a.get('why') in ('no more worlds', 'the save is not in the list'),
                     60, sleep, clock, save=save, n=n)
        if not world or not world.get('ok'):
            receipt['why'] = world and world.get('why')
            return None
        sleep(5)
        found = poll(runner, 'pick', lambda a: a.get('ok'), 20, sleep, clock, save=save, fort=fort, folder=folder)
        if found:
            return found
        call(runner, 'back')
        sleep(5)
    return None


def wanted(controller):
    cleanup = controller.a.get('skills', {}).get('cleanup', {})
    return bool(cleanup.get('reload_told'))


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('refresh', {})
    if idle(controller) or not wanted(controller):
        return None
    if time.time() - memory.get('at', 0) < REAL_GAP:
        return None
    memory['at'] = time.time()
    controller.loop.save()
    try:
        receipt = reload(lambda source: controller.steward._run('lua', source), snapshot['save'], snapshot['site'], None)
    except Exception as exc:
        receipt = {'ok': False, 'stage': 'error', 'why': str(exc)[:300]}
    memory['last'] = receipt
    if receipt.get('ok'):
        controller.a['skills'].get('cleanup', {}).pop('reload_told', None)
    controller.loop.save()
    controller.loop.event('reloaded' if receipt.get('ok') else 'reload_failed', **receipt)
    if receipt.get('ok'):
        return 'Refresh: the fort was saved and loaded again; %s lingering clouds gone.' % receipt.get('flows_before')
    if receipt.get('stage') == 'check':
        memory['at'] = 0   # not quiet yet: try again next cycle
        controller.loop.save()
    elif receipt.get('stage') == 'save':
        memory['at'] = time.time() - REAL_GAP + TRY_AGAIN
        controller.loop.save()
    return None


if __name__ == '__main__':
    # By hand: python harness/fortress_refresh.py <save> <site>
    import subprocess
    import sys
    import tempfile
    from pathlib import Path
    exe = Path(r'C:\Program Files (x86)\Steam\steamapps\common\Dwarf Fortress\hack\dfhack-run.exe')

    def run(source):
        with tempfile.TemporaryDirectory(prefix='refresh-', dir=ROOT / 'autonomy-runtime') as directory:
            script = Path(directory) / 'command.lua'
            script.write_text(source, encoding='utf-8')
            result = subprocess.run([str(exe), 'lua', '-f', str(script)], cwd=exe.parent.parent, capture_output=True,
                                    text=True, encoding='utf-8', errors='replace', timeout=30)
        return result.stdout
    print(json.dumps(reload(run, sys.argv[1], int(sys.argv[2]), None)))
