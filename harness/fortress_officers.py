"""The hold's officers at their posts (0.100.336; owner 2026-12-21 18:48: "make sure that whoever is set to be manager and
bookkeeper and doctor aren't assigned any other work specially after the fort grows larger than the initial year/more
than 25 citizens").

Once the fort has more than 25 citizens, lua/officers.lua sets the manager, the bookkeeper and the chief medical dwarf to
do only the work they are given (the labour screen's 'only do assigned work'), takes them out of every work detail and
turns their labours off, but the healing ones for the chief medical dwarf. A dwarf who leaves such a post goes back to
ordinary work. Once a game day, so a new officer is set free within a day of taking the post.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'officers.lua').read_text(encoding='utf-8')
EVERY = 1200
MIN_CITIZENS = 25


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('officers', {})
    if idle(controller) or not due(memory, game_now(snapshot), EVERY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False),
               'min': MIN_CITIZENS, 'freed': memory.get('freed') or []}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n'
                                         + SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('OFFICERS_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('officers_failed', error=str(exc)[:300])
        return None
    officers = result.get('officers') if isinstance(result.get('officers'), list) else []
    if result.get('big'):
        memory['freed'] = sorted({o['id'] for o in officers})
    changed = [o for o in officers if o.get('changed')]
    memory['last'] = {'citizens': result.get('citizens'), 'officers': [(o.get('post'), o.get('name')) for o in officers]}
    controller.loop.save()
    if not changed and not result.get('let_go'):
        return None
    controller.loop.event('officers_set_free', changed=[(o['post'], o['name']) for o in changed], let_go=result.get('let_go'))
    return 'Officers: %s now keep to their posts and do no other work.' % ', '.join(
        '%s the %s' % (o['name'].split(',')[0], o['post']) for o in changed) if changed else None
