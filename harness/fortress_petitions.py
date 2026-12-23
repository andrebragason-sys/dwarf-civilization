"""Petitions, decided by the overseer's council (0.100.204; owner 2026-12-17 22:39: "make it so that ollama can handle
the petitions, our goal is that it can run the civilization independently"; the logic approved at 22:43).

Once a game day `petitions.lua` reads every petition waiting, with what a council needs to judge it. Each is decided:

  1. The owner's standing rules first (no question asked):
     - dwarves asking to live here are welcome while the fort is under the population cap (300);
     - performers, mercenaries and monster slayers count against the visitor share; with the share full, denied;
     - a known agent or criminal (found out by the fort's justice) is denied;
     - no newcomer is let in while a threat is in sight.
  2. Everything else goes to the local model as the hold's officers: the petition (who, why; for a guildhall how many
     of our dwarves work that trade, for a temple how many worship that god, whether such a hall stands), the fort's
     needs (visitor share left, food and drink, citizens, unhappy dwarves, threats) and its character. The answer is
     accept or deny, with a short reason in the voice of the officer who argued for it.
  3. No answer, or one that does not parse: a fallback rule decides (guildhalls and temples with followers accepted,
     visitors accepted while the share has room, otherwise denied). No petition is left to expire.

The answers are carried out through the game's own Petitions screen (petitions_answer.lua, as a player clicks Accept
or Deny), checked afterwards (the petition gone, the agreement recorded), and retried a day later if not. Until that
screen work is verified in play (ANSWER_UI), the decisions are recorded and reported only.

Every decision and how it ended is kept, and a tally by year goes to `<fort>/petitions.json` for the chronicler (the
council's yearly minutes) and for reviewing the model's choices.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'petitions.lua').read_text(encoding='utf-8')
ANSWER_SOURCE = (ROOT / 'lua' / 'petitions_answer.lua').read_text(encoding='utf-8')
HALLS_SOURCE = (ROOT / 'lua' / 'guildhalls.lua').read_text(encoding='utf-8')
DAY = 1200
POP_CAP = 300  # 0.100.261: the owner, 2026-12-19 (was 200).
ANSWER_UI = True    # 0.100.217: answered on the game's Petitions screen (verified on a live petition 2026-12-18 00:45).
UI_TRIES = 3        # Tries a day apart before a petition is left to the owner (or to expire).
ASK_MOST = 6        # Petitions put to the council in one question.
VISITOR_REASONS = ('entertain_people', 'make_a_living_as_a_warrior', 'eradicate_beasts')

PROMPT = """You are the officers of a dwarven hold in Dwarf Fortress, meeting to answer petitions. For each petition
decide "accept" or "deny" and give one short reason in the voice of the officer who argued for it (the mayor, the
broker, the priest, the militia commander, the bookkeeper...). Weigh: guildhalls and temples are worth granting when
enough of our dwarves work that trade or worship that god and the hold can give them a hall (refusing leaves many
dwarves unhappy); scholars and performers are worth admitting when the hold has a library or tavern for them and the
visitor share has room; monster slayers are worth admitting when beasts trouble the hold; deny when beds, food or
drink are short, or when a wary hold is already crowded with strangers. Let the hold's character sway you. Answer
only with JSON."""


def run(steward, snapshot, watch=()):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'watch': list(watch)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'PETITIONS_RESULT:' not in output:
        raise RuntimeError('No petitions receipt')
    result = json.JSONDecoder().raw_decode(output.split('PETITIONS_RESULT:', 1)[1].lstrip())[0]
    if result.get('petitions') == {}:
        result['petitions'] = []
    if result.get('gone') == []:
        result['gone'] = {}
    return result


def answer(steward, snapshot, answers):
    """Hand the decided answers to the game's Petitions screen; the clicks happen over the next frames."""
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'],
               'answers': [{'id': int(i), 'answer': a} for i, a in answers]}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + ANSWER_SOURCE)
    if 'PETITIONS_ANSWER:' not in output:
        raise RuntimeError('No answer receipt')
    return json.JSONDecoder().raw_decode(output.split('PETITIONS_ANSWER:', 1)[1].lstrip())[0]


def quarter_halls(skills):
    """The promised halls of the main fortress that are done (0.100.412): {name: (x, y, z, w, h)}."""
    rooms = skills.get('rooms') or {}
    from fortress_quarter import GRANTED, quarter_of
    ready = [n for n in GRANTED if ((rooms.get('rooms') or {}).get(n) or {}).get('status') == 'done']
    plan = (skills.get('quarry') or {}).get('plan') or {}
    if not (ready and plan.get('start') and rooms.get('quarter_top')):
        return {}
    from fortress_rooms import quarter_stair_top
    import fortress_rules
    top = rooms['quarter_top']
    recs = quarter_of(rooms, 0, plan['start'], fortress_rules.MAP_W).records(plan['start'], top, quarter_stair_top(plan, top))
    return {n: tuple(recs[n]['zones'][0][k] for k in ('x', 'y', 'z', 'w', 'h')) for n in ready if n in recs}


def hall_candidates(skills):
    """The finished halls a guild may be given, in order: the civic centre's two guildhalls, then the guild district's
    halls. {name: (x, y, z, w, h)} of each room's inside."""
    try:
        from fortress_districts import placed
        recs = placed(skills)
    except Exception:
        recs = {}
    status = ((skills.get('rooms') or {}).get('rooms') or {})
    out = quarter_halls(skills)
    names = [n for n in recs if n.startswith('dcivic_guild')] + \
            [n for n in recs if n.startswith('dguilds_') and n.endswith('_hall')]
    for n in names:
        if (status.get(n) or {}).get('status') != 'done':
            continue
        zones = recs[n].get('zones') or []
        if zones:
            z = zones[0]
            out[n] = (z['x'], z['y'], z['z'], z['w'], z['h'])
        else:
            inside = recs[n]['tiles'][:-1]   # the last tile is the door
            xs, ys = [t['x'] for t in inside], [t['y'] for t in inside]
            out[n] = (min(xs), min(ys), inside[0]['z'], max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
    return out


def cityless(skills):
    """No grand city, and a cavern or the map's floor under the mine that leaves none a place: its civic floor will not come."""
    rooms = skills.get('rooms') or {}
    if not rooms.get('quarter_mode') or (skills.get('city') or {}).get('site'):
        return False
    from fortress_rooms import breached_level
    return bool(breached_level(rooms.get('rooms') or {}))


def promise(controller, memory, key):
    promised = memory.setdefault('promised', [])
    if key not in promised:
        promised.append(key)
        controller.loop.event('guildhall_waits', guild=key, where='main fortress')


def keep_guildhalls(controller, snapshot, memory, owed, located=(), open_temples=()):
    """0.100.219: every guild granted a hall is given one of the finished halls (kept once given), zoned as its
    guildhall. Returns what was newly given, for the messages."""
    skills = controller.a.setdefault('skills', {})
    given = memory.setdefault('hall_rooms', {})          # room name -> profession
    rooms = hall_candidates(skills)
    new = []
    for prof in owed or []:
        if prof in given.values():
            continue
        taken = set(located or ())   # 0.100.220: halls that already carry a location (another guild's, a temple...)
        free = [n for n in rooms if n not in given and '%d,%d,%d' % rooms[n][:3] not in taken]
        if not free:
            # 0.100.224: no finished hall free: a guild waits for one of the civic floor's guild wings.
            civic = memory.setdefault('civic_guilds', [])
            homeless = cityless(skills)
            if prof.startswith('TEMPLE:'):
                # 0.100.226: a temple to no god is dedicated to it instead (kept once chosen)
                chosen = memory.setdefault('temples_dedicated', {})
                used = set(chosen.values())
                # 0.100.417: never the last temple open to all: given to one faith, it is closed to the rest. At Hallcages those
                # who longed to pray went from five to thirty-seven in two seasons after the only temple was given away.
                spare = [t for t in open_temples or () if t not in used][:-1]
                if prof not in chosen and spare:
                    chosen[prof] = spare[0]
                    new.append((prof, 'temple location %d' % spare[0]))
                elif prof not in chosen and homeless:
                    promise(controller, memory, prof)
                continue
            if homeless:
                promise(controller, memory, prof)
                continue
            if prof not in civic:
                civic.append(prof)
                controller.loop.event('guildhall_waits', guild=prof, where='civic floor')
            continue
        given[free[0]] = prof
        new.append((prof, free[0]))
    halls = [dict(profession=prof, x=rooms[n][0], y=rooms[n][1], z=rooms[n][2], w=rooms[n][3], h=rooms[n][4])
             for n, prof in given.items() if n in rooms]
    dedicate = []
    for key, loc in (memory.get('temples_dedicated') or {}).items():
        _, dt, did = key.split(':')
        dedicate.append({'key': key, 'loc': int(loc), 'dt': int(dt), 'id': int(did)})
    if halls or dedicate:
        from fortress_autonomy import lua_string
        payload = {'save': snapshot['save'], 'site': snapshot['site'], 'halls': halls, 'dedicate': dedicate}
        try:
            output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + HALLS_SOURCE)
            result = json.JSONDecoder().raw_decode(output.split('GUILDHALLS_RESULT:', 1)[1].lstrip())[0]
            memory['halls_last'] = result.get('halls')
            memory['dedicated_last'] = result.get('dedicated')
        except Exception as exc:
            controller.loop.event('guildhalls_failed', error=str(exc)[:200])
    for prof, room in new:
        controller.loop.event('guildhall_given', guild=prof, room=room)
    return new


def context(skills, snapshot):
    from fortress_institutions import visitor_room
    citizens = snapshot.get('citizens') or (skills.get('justice') or {}).get('citizens') or 0
    inst = skills.get('institutions') or {}
    room = inst.get('visitor_room')
    if room is None:
        room = 0
    from fortress_seasoncouncil import choice
    room = int(room * {'full': 1.0, 'half': 0.5, 'none': 0.0}.get(choice(skills, 'visitors', 'full'), 1.0))
    food = (skills.get('food') or {}).get('food')
    supply = (skills.get('supply') or {}).get('last') or {}
    moods = ((skills.get('moods') or {}).get('last') or {})
    ignored = sum(n for k, n in (moods.get('bad_thoughts') or []) if 'Petition' in str(k)) if isinstance(moods.get('bad_thoughts'), list) else 0
    return {
        'citizens': citizens,
        'visitor_room': room,
        'threat': (skills.get('defence') or {}).get('status') == 'under_threat',
        'known_agents': list((skills.get('justice') or {}).get('agents') or []),
        'food_per_dwarf': round(food / citizens, 1) if food and citizens else None,
        'drink_per_dwarf': round(supply.get('drink', 0) / citizens, 1) if supply.get('drink') and citizens else None,
        'dwarves_upset_by_ignored_petitions': ignored,
        'beasts_about': bool(((skills.get('defence') or {}).get('last') or {}).get('beast_about')),
        'character': ((skills.get('character') or {}).get('profile') or {}).get('leanings'),
    }


def hard_rule(p, ctx, room_left):
    """(answer, reason) when the owner's rules settle it, else None."""
    if p.get('kind') == 'Residency':
        name = p.get('name') or ''
        if name and any(name.split(' ')[0] in a for a in ctx['known_agents']):
            return 'deny', 'a known agent of an enemy'
        if ctx['threat']:
            return 'deny', 'no newcomers while enemies are in sight'
        if ctx['citizens'] >= POP_CAP:
            return 'deny', 'the hold is at its population cap'
        if p.get('reason') in VISITOR_REASONS and room_left <= 0:
            return 'deny', 'the share of performers and fighters is full'
        if p.get('race') == 'dwarf' and p.get('reason') not in VISITOR_REASONS:
            return 'accept', 'dwarves are always welcome'
    if p.get('kind') == 'Location' and p.get('hall_stands'):     # 0.100.469: asked again and again, a hundred times at Hallcages
        return 'accept', 'their hall stands already'
    return None


def fallback(p, room_left):
    if p.get('kind') == 'Location':
        followers = p.get('our_dwarves_in_trade') if p.get('location') == 'GUILDHALL' else p.get('our_worshippers')
        if (followers or 0) >= 3:
            return 'accept', 'enough of our own share that trade or faith'
        return 'deny', 'too few of our dwarves share that trade or faith'
    if p.get('reason') in VISITOR_REASONS:
        return ('accept', 'there is room in the visitor share') if room_left > 0 else ('deny', 'the visitor share is full')
    return 'accept', 'welcome, like any immigrant'


def ask(controller, pending, ctx):
    """The council's answers: {id: (answer, reason, officer)}; {} if there is no usable answer."""
    if not pending:
        return {}
    schema = {'type': 'object', 'properties': {'answers': {'type': 'array', 'items': {
        'type': 'object', 'properties': {'id': {'type': 'integer'}, 'answer': {'type': 'string', 'enum': ['accept', 'deny']},
                                         'officer': {'type': 'string'}, 'reason': {'type': 'string'}},
        'required': ['id', 'answer', 'reason']}}}, 'required': ['answers']}
    payload = {'the_hold': ctx, 'petitions': pending}
    try:
        response = controller.steward.client().chat(
            model=controller.steward.model, think=False, format=schema, options={'temperature': 0.3, 'num_predict': 600},
            messages=[{'role': 'system', 'content': PROMPT}, {'role': 'user', 'content': json.dumps(payload)}])
        answer = json.loads(response.message.content)
    except Exception as exc:
        controller.loop.event('petitions_council_failed', error=str(exc)[:200])
        return {}
    ids = {p['id'] for p in pending}
    out = {}
    for a in answer.get('answers') or []:
        if a.get('id') in ids and a.get('answer') in ('accept', 'deny'):
            officer = str(a.get('officer') or '')[:40]
            if not officer:  # The model often names the speaker in the reason ("The mayor argues ...").
                import re
                text = str(a.get('reason') or '')
                m = re.match(r'\s*the (\w+(?: \w+)?) (?:argues|says|notes|insists|points|warns|holds|feels|thinks)', text, re.I) or \
                    re.match(r'\s*(?:the )?([A-Za-z][A-Za-z ]{2,28}):', text)  # 0.100.217: "Mayor: We have ..."
                officer = m.group(1).lower() if m else ''
            out[a['id']] = (a['answer'], str(a.get('reason') or '')[:200], officer)
    return out


def label(p):
    if p.get('kind') == 'Location':
        what = (p.get('location') or 'hall').lower()
        if p.get('guild'):
            return 'guildhall for the %ss' % p['guild'].lower().replace('_', ' ')
        if p.get('god'):
            return 'temple to %s' % p['god'].split(',')[0]
        return what
    asked = p.get('asked', p.get('reason'))  # 0.100.217: the petition's own reason; 'reason' becomes the council's
    return '%s (%s)' % ((p.get('name') or 'a visitor').split(',')[0], (asked or 'to live here').replace('_', ' '))


def tally(memory, year, record, outcome):
    years = memory.setdefault('years', {})
    y = years.setdefault(str(year), {'asked': 0, 'by_kind': {}, 'notable': []})
    kind = record.get('what_kind') or 'other'
    k = y['by_kind'].setdefault(kind, {'accepted': 0, 'denied': 0, 'expired': 0, 'owner': 0})
    k[outcome] = k.get(outcome, 0) + 1
    if len(y['notable']) < 12:
        y['notable'].append({'what': record.get('label'), 'answer': record.get('answer'), 'outcome': outcome,
                             'reason': record.get('reason'), 'by': record.get('by'), 'officer': record.get('officer')})


def kind_of(p):
    if p.get('kind') == 'Location':
        return (p.get('location') or 'hall').lower()
    return 'residency:' + (p.get('asked', p.get('reason')) or 'other')


def write_file(controller, memory):
    try:
        path = controller.loop.directory / 'petitions.json'
        path.write_text(json.dumps({'about': 'Petitions to the hold and how they were answered, by year (fortress_petitions).',
                                    'years': memory.get('years') or {}}, indent=1, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('petitions', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    decided = memory.setdefault('decided', {})
    watch = [int(k) for k, v in decided.items() if not v.get('ended')]
    try:
        result = run(controller.steward, snapshot, watch)
    except Exception as exc:
        controller.loop.event('petitions_failed', error=str(exc)[:300])
        return None
    year = snapshot.get('year')
    messages = []
    # How earlier petitions ended.
    for sid, state in (result.get('gone') or {}).items():
        rec = decided.get(sid)
        if not rec or rec.get('ended'):
            continue
        if rec.get('answered_by_ui'):
            outcome = 'accepted' if state == 'accepted' else 'denied'
        elif state == 'accepted':
            outcome = 'owner'      # Granted in the game without our clicks: the owner answered it.
        else:
            outcome = 'expired'    # Refused or left to lapse without our clicks.
        rec['ended'] = outcome
        tally(memory, rec.get('year', year), rec, outcome)
        controller.loop.event('petition_ended', id=int(sid), what=rec.get('label'), answer=rec.get('answer'), outcome=outcome)
    # New petitions: the owner's rules, then the council, then the fallback.
    ctx = context(skills, snapshot)
    room_left = ctx['visitor_room']
    new, pending = [], []
    for p in result.get('petitions') or []:
        sid = str(p['id'])
        old = decided.get(sid)
        if old and not old.get('ended') and old.get('members') is None and p.get('members') is not None:
            decided.pop(sid)   # 0.100.221: judged on job titles (0 members); judged again on the guild's or faith's own count
        if sid in decided:
            continue
        rule = hard_rule(p, ctx, room_left)
        if rule:
            decided[sid] = dict(p, asked=p.get('reason'), answer=rule[0], reason=rule[1], by='rule')
            if rule[0] == 'accept' and p.get('reason') in VISITOR_REASONS:
                room_left -= 1
            new.append(sid)
        else:
            pending.append(p)
    answers = ask(controller, pending[:ASK_MOST], ctx)
    for p in pending:
        sid = str(p['id'])
        if p['id'] in answers:
            ans, reason, officer = answers[p['id']]
            if ans == 'accept' and p.get('reason') in VISITOR_REASONS and room_left <= 0:
                ans, reason, officer, by = 'deny', 'the visitor share is full', '', 'rule'  # The share is the owner's limit.
            else:
                by = 'council'
        else:
            ans, reason = fallback(p, room_left)
            officer, by = '', 'fallback'
        if ans == 'accept' and p.get('reason') in VISITOR_REASONS:
            room_left -= 1
        decided[sid] = dict(p, asked=p.get('reason'), answer=ans, reason=reason, officer=officer, by=by)
        new.append(sid)
    guilds = memory.setdefault('guilds', [])
    for sid in new:
        rec = decided[sid]
        rec.update(year=year, tick=snapshot.get('tick'), label=label(rec), what_kind=kind_of(rec))
        y = memory.setdefault('years', {}).setdefault(str(year), {'asked': 0, 'by_kind': {}, 'notable': []})
        y['asked'] = y.get('asked', 0) + 1
        if rec['answer'] == 'accept' and rec.get('guild') and rec['guild'] not in guilds:
            guilds.append(rec['guild'])   # A guildhall is built for every guild granted one (fortress_civic).
            controller.loop.event('guildhall_planned', guilds=[rec['guild']])
        controller.loop.event('petition_decided', id=int(sid), what=rec['label'], answer=rec['answer'], reason=rec['reason'],
                              by=rec['by'], officer=rec.get('officer'))
        messages.append('%s: %s (%s%s)' % (rec['label'], 'granted' if rec['answer'] == 'accept' else 'refused', rec['reason'],
                                           ', said the %s' % rec['officer'] if rec.get('officer') else ''))
    # 0.100.217: carry the answers out on the game's Petitions screen, for every decided petition still waiting.
    if ANSWER_UI:
        waiting = {str(p['id']) for p in result.get('petitions') or []}
        todo = [(sid, rec['answer']) for sid, rec in decided.items()
                if sid in waiting and not rec.get('ended') and (rec.get('ui_tries', 0) < UI_TRIES
                                                               or (snapshot.get('tick') or 0) // 12000 != rec.get('ui_spell'))]   # 0.100.412: then every ten days
        if todo:
            try:
                receipt = answer(controller.steward, snapshot, todo)
            except Exception as exc:
                receipt = {'error': str(exc)[:200]}
            if receipt.get('started'):
                for sid, _ in todo:
                    decided[sid]['ui_tries'] = decided[sid].get('ui_tries', 0) + 1
                    decided[sid]['ui_spell'] = (snapshot.get('tick') or 0) // 12000
                    decided[sid]['answered_by_ui'] = True
            controller.loop.event('petitions_answering', count=len(todo), receipt=receipt)
    # 0.100.219: the guildhalls the fort granted are kept: each owed guild is given a finished hall.
    memory['owed'] = result.get('owed') or []
    given_away = {v for v in (memory.get('temples_dedicated') or {}).values()}
    memory['open_temples'] = len([t for t in result.get('open_temples') or [] if t not in given_away])
    memory.setdefault('civic_guilds', [])   # 0.100.224: from now on the civic floor builds halls only for these
    try:
        for prof, room in keep_guildhalls(controller, snapshot, memory, memory['owed'], result.get('located') or [],
                                          result.get('open_temples') or []):
            where = room.split('_', 1)[1].replace('_', ' ') if '_' in room else room
            if room.startswith('temple location'):
                messages.append('a temple to no god is dedicated, as was granted')
            elif prof.startswith('TEMPLE:'):
                messages.append('%s is made a temple, as was granted' % where)
            else:
                messages.append('the %s guild is given %s as its guildhall' % (prof.lower().replace('_', ' '), where))
    except Exception as exc:
        controller.loop.event('guildhalls_failed', error=str(exc)[:200])
    # Keep the record small: ended petitions older than two years go.
    for sid in [k for k, v in decided.items() if v.get('ended') and (year or 0) - (v.get('year') or 0) > 2]:
        decided.pop(sid)
    memory['last'] = {'waiting': len(result.get('petitions') or []), 'ui_open': result.get('ui_open'), 'new': len(new)}
    write_file(controller, memory)
    controller.loop.save()
    if messages:
        return 'Petitions: ' + '; '.join(messages[:5]) + ('; and %d more' % (len(messages) - 5) if len(messages) > 5 else '') + '.'
    return None
