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

SOURCE = (ROOT / 'lua' / 'rawparts.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'strangemood.lua').read_text(encoding='utf-8')
WOOL = (ROOT / 'lua' / 'wool.lua').read_text(encoding='utf-8')
KEEP_YARN_CLOTH = 10  # 0.100.302: yarn cloth woven while fewer than this are in store (or a mood wants it).
PACE = 600
KEEP_PLANT_CLOTH = 10  # 0.100.192: thread plants gathered while fewer plant cloths than this are in store.


def run(steward, snapshot, act, keep_plant=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'keep_plant': keep_plant}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MOOD_RESULT:' not in output:
        raise RuntimeError('No mood receipt')
    result = json.JSONDecoder().raw_decode(output.split('MOOD_RESULT:', 1)[1].lstrip())[0]
    if result.get('moods') == {}:
        result['moods'] = []
    return result


def wool(steward, snapshot, act, for_mood):
    """The wool chain (0.100.302, lua/wool.lua): shear, spin and weave yarn cloth by manager orders."""
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'for_mood': bool(for_mood),
               'keep': KEEP_YARN_CLOTH}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + WOOL)
    if 'WOOL_RESULT:' not in output:
        raise RuntimeError('No wool receipt')
    result = json.JSONDecoder().raw_decode(output.split('WOOL_RESULT:', 1)[1].lstrip())[0]
    if result.get('queued') == {}:
        result['queued'] = []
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
        stock = ((controller.a.get('skills') or {}).get('stocks') or {}).get('free') or {}
        keep = isinstance(stock, dict) and 'plant_cloth' in stock and (stock.get('plant_cloth') or 0) < KEEP_PLANT_CLOTH
        result = run(controller.steward, snapshot, True, keep)
    except Exception as exc:
        controller.loop.event('strangemood_failed', error=str(exc)[:300])
        return None
    seen = memory.setdefault('seen', {})
    memory['wants_gems'] = bool(result.get('mood_gems'))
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
            if any('bone' in str(w) for w in short):      # 0.100.485: the butcher is sent for at once (fortress_herd)
                controller.a['skills'].setdefault('herd', {})['checked_at'] = None
            messages.append('Mood: the fort lacks what %s demands: %s.' % (short_name(mood.get('name')), '; '.join(short)))
        if freed:
            messages.append('Mood: %d forbidden item(s) %s demands were allowed again.' % (freed, short_name(mood.get('name'))))
        if before is not None and not short and before.get('short'):
            controller.loop.event('strange_mood_supplied', id=mood.get('id'), was_short=before['short'])
        # What it still waited for at the last look: if it ends in madness, this says why (0.100.438).
        waits = ['%s: %s of %s%s' % (d.get('what'), d.get('held') or 0, d.get('need'), ', %d at hand' % d['free'] if d.get('free') else
                                     ', %d out of reach' % d['away'] if d.get('away') else ', none at hand')
                 for d in mood.get('demands') or [] if (d.get('held') or 0) < (d.get('need') or 0)]
        seen[key] = {'name': mood.get('name'), 'short': short, 'mood': mood.get('mood'), 'waits': waits}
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
    memory['plant'] = {'thread_plants': result.get('thread_plants') or 0, 'plant_thread': result.get('plant_thread') or 0}
    # 0.100.302: the wool chain, and yarn cloth woven at once for a mood that demands it (two moods failed for want of it).
    for_mood = any('yarn' in str(w) for m in seen.values() for w in (m.get('short') or []))
    try:
        w = wool(controller.steward, snapshot, True, for_mood)
        memory['wool'] = {k: w.get(k) for k in ('shearable', 'raw_wool', 'yarn', 'yarn_cloth', 'orders')}
        if w.get('queued'):
            controller.loop.event('wool_orders', queued=w['queued'], for_mood=for_mood, **memory['wool'])
            if for_mood:
                messages.append('Mood: yarn for the mood: %s ordered (%d shearable animals, %d yarn in store).' % (
                    ', '.join(w['queued']), w.get('shearable') or 0, w.get('yarn') or 0))
    except Exception as exc:
        controller.loop.event('wool_failed', error=str(exc)[:300])
    if result.get('thread_marked'):   # 0.100.190: thread plants gathered for a mood demanding plant cloth.
        controller.loop.event('strange_mood_thread_plants', marked=result['thread_marked'], already=result.get('thread_already'))
        messages.append('Mood: %d thread plant(s) (%s) marked for gathering, to be made into thread and woven for the mood.' % (
            sum(result['thread_marked'].values()), ', '.join(sorted(k.lower().replace('_', ' ') for k in result['thread_marked']))))
    if result.get('gems_marked'):
        controller.loop.event('strange_mood_gems', marked=result['gems_marked'])
        messages.append('Mood: miners are sent to %d gem cluster(s) already in sight (%s) for the rough stone the mood demands.' % (
            len(result['gems_marked']), ', '.join(sorted({g['gem'] for g in result['gems_marked']}))))
    for key in [k for k in seen if k not in now_ids]:
        controller.loop.event('strange_mood_over', id=key, who=seen[key].get('name'), still_waited_for=seen[key].get('waits') or [])
        seen.pop(key)
    controller.loop.save()
    return ' '.join(messages) or None


def wants(controller):
    """Jobs a waiting mood needs (0.100.190): plant thread made and woven while a mood lacks plant cloth or thread,
    silk cloth woven while one lacks silk cloth. Each step only once its ingredient is in store."""
    memory = (controller.a.get('skills') or {}).get('strangemood') or {}
    short = [str(w) for m in (memory.get('seen') or {}).values() for w in (m.get('short') or [])]
    plant = memory.get('plant') or {}
    want = {}
    if any('plant' in w and ('cloth' in w or 'thread' in w) for w in short):
        if plant.get('thread_plants'):
            want['process_thread'] = min(2, plant['thread_plants'])
        if plant.get('plant_thread'):
            want['weave_plant'] = 1
    if any('silk' in w and 'cloth' in w for w in short):
        want['weave_silk'] = 1
    return want
