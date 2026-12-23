"""A save once a month (0.100.473).

The game saves by itself once a season, an hour of play or more. On 2026-12-23 it crashed fifty-six minutes after its last save, and
two months of the fort's life went with it. DFHack's quicksave asks the game for the same save it makes by itself, into the same three
autosave folders in turn; the harness knows the new folder for its own fort (verified_autosave_rollover). Asked for when a month has
gone by since the last save, and never while a siege or a beast is about.
"""
from fortress_rules import due, game_now, idle

MONTH = 33600


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('safesave', {})
    now = game_now(snapshot)
    if idle(controller) or not due(memory, now, 1200):
        return None
    if memory.get('save') != snapshot.get('save') or 'at' not in memory or now < memory['at']:     # a new save has been written, or loaded
        memory.update(save=snapshot.get('save'), at=now)
        return None
    if now - memory['at'] < MONTH or (skills.get('defence') or {}).get('status') == 'under_threat':
        return None
    memory['at'] = now
    try:
        controller.steward._run('lua', "if dfhack.gui.getCurFocus(true)[1]:find('^dwarfmode/Default') and not df.global.plotinfo.main.autosave_request then "
                                       "dfhack.run_command('quicksave') print('asked') end")
    except Exception as exc:
        controller.loop.event('safesave_failed', error=str(exc)[:200])
        return None
    controller.loop.event('save_asked', last=snapshot.get('save'))
    return None
