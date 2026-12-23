"""World missions carried out on the world screen (0.100.292).

The world council (fortress_world, 0.100.255) leaves orders {'kind': 'mission', 'mission', 'site', 'squads', 'status':
'awaiting_ui'}. This service carries one out the way a player does (DF wiki, "Raid": world screen, the site, Attack, the
mission's kind, the squads; the mission sets out when the game runs), through world_ui.lua: the site is focused as a
click would focus it, every other step is a click on the game's own buttons, found by their words on the screen.
Each step is checked on the screen; if any check fails, the draft is removed and the squads' orders taken off, and the
order is marked failed with the reason (two tries at most). Exploring unoccupied sites is not done yet (its panel was
never seen).
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import game_now, idle
from fortress_world import SEASON

SOURCE = (ROOT / 'lua' / 'world_ui.lua').read_text(encoding='utf-8')
KINDS = {'raid': 'Raid (squads', 'pillage': 'Pillage (openly', 'raze': 'Raze (openly',
         'tribute_once': 'Demand one-time tribute', 'tribute_ongoing': 'Demand ongoing tribute',
         'conquer': 'Conquer and occupy', 'demand_surrender': 'Demand surrender and occupy'}
TRIES = 2
PAUSE = 0.4   # seconds between steps, for the game to draw the screen the next step reads


def call(steward, snapshot, mode, **extra):
    from fortress_autonomy import lua_string
    payload = dict(extra, save=snapshot['save'], site=snapshot['site'], mode=mode)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'WORLD_UI_RESULT:' not in output:
        raise RuntimeError('No world_ui receipt: ' + output[:300])
    return json.JSONDecoder().raw_decode(output.split('WORLD_UI_RESULT:', 1)[1].lstrip())[0]


def find(lines, words, min_x=0, max_x=10 ** 6):
    """(x, y) of the first place the words are written, between min_x and max_x."""
    for line in lines or []:
        text = line.get('text') or ''
        at = text.find(words)
        while at >= 0:
            if min_x <= at <= max_x:
                return at, line['y']
            at = text.find(words, at + 1)
    return None


def text_at(lines, y):
    for line in lines or []:
        if line.get('y') == y:
            return line.get('text') or ''
    return ''


def carry_out(steward, snapshot, order, sleep=time.sleep, dry=False):
    """One order through the screens. Returns ('sent', note) or ('failed', why); with dry, every step is checked and
    then undone ('tested')."""
    if order.get('mission') not in KINDS:
        return 'failed', 'mission kind %s is not done through the screen yet' % order.get('mission')
    squads = [int(s) for s in order.get('squads') or []]
    if not squads:
        return 'failed', 'no squads'

    def undo(why):
        try:
            seen = call(steward, snapshot, 'read', squads=squads)
            at = find(seen.get('lines'), 'Remove', min_x=150)
            if at and seen.get('focus', '').startswith('world/MISSION_DETAILS'):
                call(steward, snapshot, 'click', x=at[0] + 2, y=at[1])
                sleep(PAUSE)
            call(steward, snapshot, 'clear', squads=squads)
            seen = call(steward, snapshot, 'read')
            done = find(seen.get('lines'), 'Done', min_x=150)
            if done and seen.get('focus', '').startswith('world'):
                call(steward, snapshot, 'click', x=done[0] + 1, y=done[1])
        except Exception:
            pass
        return 'failed', why

    first = call(steward, snapshot, 'read', squads=squads)
    if not first.get('focus', '').startswith('dwarfmode/Default'):
        return 'waiting', 'the screen is busy (%s)' % first.get('focus')
    # 0.100.294: a squad that already has orders (out on a mission, or sent) is not taken; nothing is undone for it.
    busy = [s for s in squads if (first.get('busy') or {}).get(str(s))]
    if busy:
        return 'failed', 'squad%s %s already under orders' % ('s' if len(busy) > 1 else '', ', '.join(map(str, busy)))
    opened = call(steward, snapshot, 'open', target=order['site'])
    if opened.get('error'):
        return undo(opened['error'])
    sleep(PAUSE)
    seen = call(steward, snapshot, 'read')
    attack = find(seen.get('lines'), 'Attack', min_x=120)
    if not attack:
        return undo('no Attack on the site panel')
    call(steward, snapshot, 'click', x=attack[0] + 2, y=attack[1])
    sleep(PAUSE)
    seen = call(steward, snapshot, 'read', squads=squads)
    if not seen.get('focus', '').startswith('world/MISSION_DETAILS'):
        # 0.100.470: what the screen showed instead is kept, to learn from.
        order['screen'] = [seen.get('focus')] + [(line.get('text') or '').strip() for line in seen.get('lines') or [] if (line.get('text') or '').strip()][:60]
        return undo('the mission screen did not open (%s)' % seen.get('focus'))
    kind = find(seen.get('lines'), KINDS[order['mission']], min_x=120)
    if not kind:
        return undo('no %s on the mission screen' % order['mission'])
    call(steward, snapshot, 'click', x=kind[0] + 2, y=kind[1])
    sleep(PAUSE)
    names = seen.get('squads') or {}
    for sid in squads:
        seen = call(steward, snapshot, 'read', squads=squads)
        name = names.get(str(sid)) or ''
        at = find(seen.get('lines'), name[:14], max_x=120) if name else None
        if not at:
            return undo('squad %s (%s) is not in the list' % (sid, name))
        call(steward, snapshot, 'click', x=at[0] + 2, y=at[1])
        sleep(PAUSE)
        seen = call(steward, snapshot, 'read', squads=squads)
        if 'On this mission' not in text_at(seen.get('lines'), at[1] + 1):
            return undo('squad %s did not join the mission' % sid)
    title = ' '.join(text_at(seen.get('lines'), y)[120:] for y in (0, 1, 2))
    if not any(w in title for w in ('Raid', 'Pillage', 'Raze', 'Destroy', 'Demand', 'Conquer', 'Occupy', 'Seize', 'tribute')):
        return undo('the mission title reads %r' % title.strip()[:80])
    if dry:
        undo('dry run')
        return 'tested', title.strip()[:80]
    done_assigning = find(seen.get('lines'), 'Done assigning', max_x=150)
    if done_assigning:
        call(steward, snapshot, 'click', x=done_assigning[0] + 2, y=done_assigning[1])
        sleep(PAUSE)
        seen = call(steward, snapshot, 'read')
    done = find(seen.get('lines'), 'Done', min_x=150)
    if done:
        call(steward, snapshot, 'click', x=done[0] + 1, y=done[1])
    return 'sent', title.strip()[:80]


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('world', {})
    if idle(controller) or not getattr(controller, 'steward', None):
        return None
    # 0.100.294: an order is carried out in the season it was given, or it lapses (an order two seasons old sent the
    # archers on a raze when the world screen first worked).
    season = game_now(snapshot) // SEASON
    for o in memory.get('orders') or []:
        if o.get('kind') == 'mission' and o.get('status') == 'awaiting_ui' and o.get('season') is not None \
                and o['season'] != season:
            o['status'] = 'lapsed'
    order = next((o for o in memory.get('orders') or [] if o.get('kind') == 'mission' and o.get('status') == 'awaiting_ui'),
                 None)
    if not order:
        return None
    order['tries'] = order.get('tries', 0) + 1
    try:
        status, note = carry_out(controller.steward, snapshot, order)
    except Exception as exc:
        status, note = 'failed', str(exc)[:200]
    if status == 'waiting':
        order['tries'] -= 1
        return None
    if status == 'failed' and order['tries'] < TRIES and 'not done through the screen' not in note:
        order['last_error'] = note
        if order.get('screen'):
            memory['strange_screen'] = order.pop('screen')
        controller.loop.event('world_mission_retry', order=order, why=note)
        controller.loop.save()
        return None
    if order.get('screen'):
        memory['strange_screen'] = order.pop('screen')
    order['status'] = status
    order['note'] = note
    order['at'] = game_now(snapshot)
    controller.loop.event('world_mission_' + status, order=order, note=note)
    controller.loop.save()
    if status == 'sent':
        return 'World: %d squad%s sent to %s %s (%s).' % (len(order['squads']), '' if len(order['squads']) == 1 else 's',
                                                         order['mission'].replace('_', ' '), order.get('site_name'), note)
    return 'World: the mission to %s %s could not be sent (%s).' % (order['mission'].replace('_', ' '),
                                                                   order.get('site_name'), note)
