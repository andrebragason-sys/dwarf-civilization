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
LISTS = {'recover_artifact': ('Artifacts', 'Recover'), 'rescue': ('Missing citizens', 'Rescue')}     # 0.100.472: made from a list, not a site
TITLES = ('Raid', 'Pillage', 'Raze', 'Destroy', 'Demand', 'Conquer', 'Occupy', 'Seize', 'tribute', 'Explore', 'Recover', 'Rescue')
TRIES = 2
DAY = 1200
YEAR = 403200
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


def past_help(steward, snapshot, sleep=time.sleep):
    """0.100.472: a fort's first look at the world opens the game's help box over the panel, and it swallows every click: at Hallcages no
    mission ever got past it. It is put away for good, as a player does. Returns the screen as it then reads."""
    seen = call(steward, snapshot, 'read')
    okay = find(seen.get('lines'), 'Okay', max_x=170)
    if not okay:
        return seen
    again = find(seen.get('lines'), "Don't show again", max_x=170)
    for x, y in [p for p in (again, okay) if p]:
        call(steward, snapshot, 'click', x=x + 1, y=y)
        sleep(PAUSE)
    return call(steward, snapshot, 'read')


def rows(lines):
    """The names on a list of the world screen, each with the line under it: [(name, note)]."""
    out, text = [], {line['y']: (line.get('text') or '')[130:].strip().split('   ')[0] for line in lines or []}
    for y in range(2, 42, 3):
        if text.get(y):
            out.append((text[y].rstrip('.').strip() if text[y].endswith('...') else text[y], text.get(y + 1) or ''))
    return out


def read_lists(steward, snapshot, world, sleep=time.sleep):
    """The treasures whose place is known and the citizens carried off, as the world screen lists them (0.100.472):
    {'artifacts': [site-like records], 'missing': [...]}. The screen is closed again; {} when it is busy."""
    via = next((s['id'] for s in world.get('sites') or []), None)
    first = call(steward, snapshot, 'read')
    if via is None or not first.get('focus', '').startswith('dwarfmode/Default'):
        return {}
    call(steward, snapshot, 'open', target=via)
    sleep(PAUSE)
    past_help(steward, snapshot, sleep)
    here, out = (world.get('here') or {}).get('name') or '?', {}
    for key, word, focus in (('artifacts', 'Artifacts', 'world/ARTIFACTS'), ('missing', 'Missing citizens', 'world/CITIZENS')):
        seen = call(steward, snapshot, 'read')
        button = find(seen.get('lines'), word, min_x=150)
        if not button:
            continue
        call(steward, snapshot, 'click', x=button[0] + 2, y=button[1])
        sleep(PAUSE)
        seen = call(steward, snapshot, 'read')
        if not seen.get('focus', '').startswith(focus):        # the button is dead while the list is empty
            continue
        found = [(n, note) for n, note in rows(seen.get('lines')) if key == 'missing' or (note.startswith('Last in') and here not in note)]
        out[key] = [{'id': '%s:%d' % (key, i), 'name': n, 'type': 'artifact' if key == 'artifacts' else 'citizen', 'kind': note or 'missing',
                     'civ': None, 'race': None, 'distance': 0, 'via': via} for i, (n, note) in enumerate(found[:8])]
    for _ in range(3):
        seen = call(steward, snapshot, 'read')
        if not seen.get('focus', '').startswith('world'):
            break
        done = find(seen.get('lines'), 'Done', min_x=150)
        if not done:
            break
        call(steward, snapshot, 'click', x=done[0] + 1, y=done[1])
        sleep(PAUSE)
    return out


def carry_out(steward, snapshot, order, sleep=time.sleep, dry=False):
    """One order through the screens. Returns ('sent', note) or ('failed', why); with dry, every step is checked and
    then undone ('tested')."""
    mission = order.get('mission')
    if mission not in KINDS and mission not in LISTS and mission != 'explore':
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
            if mission in LISTS:
                call(steward, snapshot, 'leave', squads=squads)
            call(steward, snapshot, 'clear', squads=squads)
            seen = call(steward, snapshot, 'read')
            back = find(seen.get('lines'), 'Missions', min_x=150)
            if back and seen.get('focus', '').startswith('world/MISSION_DETAILS'):     # a recovery's draft does not heed Remove
                call(steward, snapshot, 'click', x=back[0] + 2, y=back[1])
                sleep(PAUSE)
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
    seen = past_help(steward, snapshot, sleep)
    if mission in LISTS:
        button = find(seen.get('lines'), LISTS[mission][0], min_x=150)
        if not button:
            return undo('no %s button' % LISTS[mission][0])
        call(steward, snapshot, 'click', x=button[0] + 2, y=button[1])
        sleep(PAUSE)
        seen = call(steward, snapshot, 'read')
        row = find(seen.get('lines'), order.get('row') or '?', min_x=120, max_x=170)
        if not row:
            return undo('%s is not on the list' % order.get('row'))
        call(steward, snapshot, 'click', x=row[0] + 2, y=row[1])
    else:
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
    head = text_at(seen.get('lines'), 1)[120:]
    if mission in KINDS:
        kind = find(seen.get('lines'), KINDS[mission], min_x=120)
        if not kind:
            return undo('nobody lives there' if 'Explore' in head else 'no %s on the mission screen' % mission)
        call(steward, snapshot, 'click', x=kind[0] + 2, y=kind[1])
        sleep(PAUSE)
    elif ('Explore' if mission == 'explore' else LISTS[mission][1]) not in head:
        return undo('the mission title reads %r' % head.strip()[:80])
    if mission in LISTS:
        got = call(steward, snapshot, 'join', squads=squads)
        if got.get('error') or len(got.get('joined') or []) < len(squads):
            return undo(got.get('error') or 'not every squad could join')
        sleep(PAUSE)
    names = seen.get('squads') or {}
    for sid in squads:
        seen = call(steward, snapshot, 'read', squads=squads)
        name = names.get(str(sid)) or ''
        at = find(seen.get('lines'), name[:14], max_x=120) if name else None
        if not at:
            return undo('squad %s (%s) is not in the list' % (sid, name))
        if mission not in LISTS:
            call(steward, snapshot, 'click', x=at[0] + 2, y=at[1])
            sleep(PAUSE)
        seen = call(steward, snapshot, 'read', squads=squads)
        if mission in LISTS:      # this list is drawn once, when the draft opens: the squad's own orders tell
            if (seen.get('busy') or {}).get(str(sid)) != 1:
                return undo('squad %s has no order for the mission' % sid)
            continue
        if 'On this mission' not in text_at(seen.get('lines'), at[1] + 1):
            return undo('squad %s did not join the mission' % sid)
    title = ' '.join(text_at(seen.get('lines'), y)[120:] for y in (0, 1, 2))
    if not any(w in title for w in TITLES):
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


def set_right(memory, reports):
    """0.100.482: a goal struck off though the game's report says the squad was there is put back."""
    for o in memory.get('orders') or []:
        if o.get('status') == 'stayed' and any(str(o.get('site_name')) in str(r.get('title')) for r in reports):
            o['status'] = 'home'
            memory['refused'] = [n for n in memory.get('refused') or [] if n != o.get('site_name')]
            if o.get('mission') == 'explore' and o.get('site_name') not in memory.setdefault('visited', []):
                memory['visited'].append(o.get('site_name'))


def follow(controller, snapshot, memory):
    """0.100.478: a mission sent is watched, a look a day. On 2026-12-23 the game took the first order for a treasure, chose the squad's way
    off the map, and dropped the order within a second; the notes said "sent" and the squad never left. A squad that is all at home a
    day later with no order did not go: the goal is struck off and the council may choose another. One that went is told of when it
    comes home, and with how many."""
    order = next((o for o in reversed(memory.get('orders') or []) if o.get('kind') == 'mission' and o.get('status') in ('sent', 'away')), None)
    now = game_now(snapshot)
    if not order and not memory.get('reports_read') and any(o.get('status') == 'stayed' for o in memory.get('orders') or []):
        memory['reports_read'] = True                     # once: what was written before the reports were read
        reports = call(controller.steward, snapshot, 'look', squads=[]).get('reports')
        set_right(memory, reports if isinstance(reports, list) else [])
        controller.loop.save()
    if not order or not 0 <= now - max(order.get('at') or 0, order.get('looked') or 0) >= DAY:
        return None
    order['looked'] = now
    seen = call(controller.steward, snapshot, 'look', squads=order['squads'])
    got = seen.get('at')
    if not isinstance(got, dict) or not got:
        return None
    alive, home, orders = (sum(v.get(k) or 0 for v in got.values()) for k in ('alive', 'home', 'orders'))
    what = '%s %s' % (order['mission'].replace('_', ' '), order.get('site_name'))
    # 0.100.482: a near place is reached and left again between two looks (Workbraid, three days there and back): the game's report tells.
    told = [r for r in (seen.get('reports') if isinstance(seen.get('reports'), list) else [])
            if str(order.get('site_name')) in str(r.get('title')) and (r.get('year') or 0) * YEAR + (r.get('tick') or 0) >= (order.get('at') or 0)]
    if order['status'] == 'sent' and told and home >= alive and not orders:
        order.update(status='away', left=order.get('at'), went=alive)
    if order['status'] == 'away' and order.get('mission') == 'explore' and order.get('site_name') not in memory.setdefault('visited', []):
        memory['visited'].append(order.get('site_name'))
    if order['status'] == 'sent' and (home < alive or not alive):
        order.update(status='away', left=now, went=alive)
        controller.loop.event('world_mission_left', order=order, soldiers=alive)
    elif order['status'] == 'sent' and not orders:
        order['status'] = 'stayed'
        memory['refused'] = ((memory.get('refused') or []) + [order.get('site_name')])[-60:]
        again = memory.setdefault('again', {})
        if again.get('season') != memory.get('season'):
            again.update(season=memory.get('season'), n=0)
        if again['n'] < 3:                              # the council meets again this season, for another goal
            again['n'] += 1
            memory['season'] = None
        controller.loop.event('world_mission_stayed', order=order)
        controller.loop.save()
        return 'World: the squad sent to %s never left; that goal is struck off.' % what
    elif order['status'] == 'away' and home >= alive:
        order.update(status='home', back=now, came=home)
        controller.loop.event('world_mission_home', order=order, went=order.get('went'), came=home)
        controller.loop.save()
        return 'World: the squad sent to %s is home, %d of %s.' % (what, home, order.get('went'))
    controller.loop.save()
    return None


def close(steward, snapshot, sleep=time.sleep):
    """Off the world screen with its own buttons, a draft that is open taken back first. True once the fort is seen again."""
    for _ in range(6):
        seen = call(steward, snapshot, 'read')
        focus, lines = seen.get('focus') or '', seen.get('lines')
        if not focus.startswith('world'):
            return True
        at = (find(lines, 'Remove', min_x=150) if focus.startswith('world/MISSION_DETAILS') else None) or \
            find(lines, 'Cancel', min_x=150) or find(lines, 'Done', min_x=150)
        if not at:
            return False
        call(steward, snapshot, 'click', x=at[0] + 1, y=at[1])
        sleep(PAUSE)
    return False


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('world', {})
    if idle(controller) or not getattr(controller, 'steward', None):
        return None
    if memory.get('on_screen'):          # 0.100.483: the harness was stopped with the world screen open (never the owner's own look at it)
        try:
            shut = close(controller.steward, snapshot)
        except Exception as exc:
            shut = False
            controller.loop.event('world_screen_failed', error=str(exc)[:200])
        if not shut:
            return None
        memory['on_screen'] = False
        controller.loop.event('world_screen_closed')
        controller.loop.save()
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
        try:
            return follow(controller, snapshot, memory)
        except Exception as exc:
            controller.loop.event('world_follow_failed', error=str(exc)[:200])
            return None
    order['tries'] = order.get('tries', 0) + 1
    memory['on_screen'] = True
    controller.loop.save()
    try:
        status, note = carry_out(controller.steward, snapshot, order)
    except Exception as exc:
        status, note = 'failed', str(exc)[:200]
    else:
        memory['on_screen'] = False
    if status == 'waiting':
        order['tries'] -= 1
        return None
    if status == 'failed' and order['tries'] < TRIES and note != 'nobody lives there':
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
    if status == 'failed' and note == 'nobody lives there' and len(memory.setdefault('empty', [])) < 200:
        if order.get('site') not in memory['empty']:     # noted, and the council meets again this season
            memory['empty'].append(order['site'])
            memory['season'] = None
    order['at'] = game_now(snapshot)
    controller.loop.event('world_mission_' + status, order=order, note=note)
    controller.loop.save()
    if status == 'sent':
        return 'World: %d squad%s sent to %s %s (%s).' % (len(order['squads']), '' if len(order['squads']) == 1 else 's',
                                                         order['mission'].replace('_', ' '), order.get('site_name'), note)
    return 'World: the mission to %s %s could not be sent (%s).' % (order['mission'].replace('_', ' '),
                                                                   order.get('site_name'), note)
