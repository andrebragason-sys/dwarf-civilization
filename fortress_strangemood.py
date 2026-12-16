"""Strange moods watched (0.100.148).

Brassvessels, year 262: Ducim Delethavuz, an armorer, was taken by a strange mood at the forge. Nobody looked at what
the mood demanded; it failed, he went stark raving mad and died of thirst. A player opens a moody dwarf's sheet, reads
the demands and makes sure the fort has them. strangemood.lua does that once every half day: each demand is counted
against the fort's items with the game's own test, forbidden items that would do are allowed again, and what the fort
lacks is told to the chronicle so the overseer (and the owner) can see it while the dwarf can still be saved.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'strangemood.lua').read_text(encoding='utf-8')
PACE = 600


def run(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MOOD_RESULT:' not in output:
        raise RuntimeError('No mood receipt')
    result = json.JSONDecoder().raw_decode(output.split('MOOD_RESULT:', 1)[1].lstrip())[0]
    if result.get('moods') == {}:
        result['moods'] = []
    return result


def short_name(name):
    return str(name).split(',')[0].split(' "')[0]


def lacking(mood):
    """The demands the fort cannot meet: fewer usable items (free, or allowed again) than still needed."""
    out = []
    for d in mood.get('demands') or []:
        still = (d.get('need') or 0) - (d.get('held') or 0)
        if still > 0 and (d.get('free') or 0) + (d.get('freed') or 0) < still:
            out.append(d.get('what'))
    return out


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('strangemood', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), PACE):
        return None
    try:
        result = run(controller.steward, snapshot, True)
    except Exception as exc:
        controller.loop.event('strangemood_failed', error=str(exc)[:300])
        return None
    seen = memory.setdefault('seen', {})
    now_ids = set()
    messages = []
    for mood in result.get('moods') or []:
        key = str(mood.get('id'))
        now_ids.add(key)
        short = lacking(mood)
        freed = sum(d.get('freed') or 0 for d in mood.get('demands') or [])
        before = seen.get(key)
        if before is None:
            controller.loop.event('strange_mood', mood=mood)
            messages.append('Mood: %s is taken by a %s mood (%s)%s.' % (
                short_name(mood.get('name')), str(mood.get('mood')).lower(), str(mood.get('skill') or '').lower().replace('_', ' '),
                ' and claims a %s' % mood['workshop'] if mood.get('workshop') else ', and has not yet claimed a workshop'))
        if short and short != (before or {}).get('short'):
            controller.loop.event('strange_mood_short', id=mood.get('id'), lacking=short)
            messages.append('Mood: the fort lacks what %s demands: %s.' % (short_name(mood.get('name')), '; '.join(short)))
        if freed:
            messages.append('Mood: %d forbidden item(s) %s demands were allowed again.' % (freed, short_name(mood.get('name'))))
        seen[key] = {'name': mood.get('name'), 'short': short, 'mood': mood.get('mood')}
    for r in result.get('reserved') or []:   # 0.100.163: a workshop kept free for a mood that claimed none.
        key = '%s:%s' % (r.get('for_unit'), r.get('id'))
        if key in memory.setdefault('told_reserved', []):
            continue
        memory['told_reserved'] = (memory['told_reserved'] + [key])[-20:]
        controller.loop.event('strange_mood_workshop', reserved=r)
        if r.get('none'):
            messages.append('Mood: the fort has no %s for the mood to claim.' % str(r.get('kind')).lower())
        else:
            messages.append('Mood: a %s is kept free for the mood (%d waiting job(s) taken off it).' % (
                str(r.get('kind')).lower(), r.get('cleared') or 0))
    if result.get('gems_marked'):
        controller.loop.event('strange_mood_gems', marked=result['gems_marked'])
        messages.append('Mood: miners are sent to %d gem cluster(s) already in sight (%s) for the rough stone the mood demands.' % (
            len(result['gems_marked']), ', '.join(sorted({g['gem'] for g in result['gems_marked']}))))
    for key in [k for k in seen if k not in now_ids]:
        controller.loop.event('strange_mood_over', id=key, who=seen[key].get('name'))
        seen.pop(key)
    controller.loop.save()
    return ' '.join(messages) or None
