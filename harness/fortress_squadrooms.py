"""Rooms for every squad (0.100.331; owner 2026-12-21 16:38: "Why are you holding back rooms for squads, the harness
should be building and setting these things up automatically by now.").

lua/squadrooms.lua gives every squad with soldiers a barracks to train in (the one with fewest squads) and every squad of
marksdwarves the archery ranges, as the squad screen does. DFHack's room call was followed twice by a crash at the next
save (0.100.201, 0.100.237); both times the squad or the zone was minutes old and had never been saved, while rooms given
to a squad and zones that had been saved saved cleanly on 2026-12-21. So a room is given only when the squad and the zone
were both there at the last save the overseer saw (the autosave rollover, fortress_autonomy). Once a game day.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'squadrooms.lua').read_text(encoding='utf-8')
EVERY = 1200


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('squadrooms', {})
    if idle(controller) or not due(memory, game_now(snapshot), EVERY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False)}
    if controller.a.get('last_save_tick') is not None:
        payload['last_save'] = controller.a['last_save_tick']
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n'
                                         + SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('SQUADROOMS_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('squad_rooms_failed', error=str(exc)[:300])
        return None
    for key in ('assigned', 'waiting'):
        if result.get(key) == {}:
            result[key] = []
    memory['last'] = {'squads': result.get('squads'), 'waiting': len(result.get('waiting') or [])}
    given = [a for a in result.get('assigned') or [] if not a.get('look')]
    if not given:
        return None
    controller.loop.event('squad_rooms', assigned=given)
    controller.loop.save()
    return 'Squads: %s.' % '; '.join('squad %s trains at the %s' % (a['squad'], a['what']) for a in given)
