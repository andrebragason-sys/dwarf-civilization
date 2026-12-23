"""The stall detector (0.100.370; owner 2026-12-22 10:09: "implement the stall detector, give ollama the tools it needs to
deal with issues or how to work around them").

The watchdog looks at the harness's own services and at digging, and the playbook (fortress_workaround) knows eight kinds
of trouble with fixed ways round. Neither saw what stood still at Brassvessels: 51 work orders that never ran for a day,
a quarry marked and cleared 22 times on ground nobody could reach, clay collecting called off 54 times for want of a
proper zone, twenty suspended walls.

Four times a game day this looks at everything that could stand still and remembers how long each has not changed:
  order     an active work order whose count has not gone down for ORDER_DAYS
  job       a workshop or building job nobody has taken, or one suspended, for JOB_DAYS
  building  something planned and not begun for BUILD_DAYS
  loop      a rule that has done the same thing over and over (LOOP_TIMES in LOOP_DAYS) and so gets nowhere
The worst one is then diagnosed (what it needs, how much a worker can reach, which workshops, what the game said when it
was called off) and given to the local model with TOOLS: three to look closer and nine to act, each a thing a player could
do on the screen. It may look up to three times and then acts once. The rules check every call: only the ids of the trouble in hand,
bounded amounts, a short list of rules that may be rested. After its patience the trouble is looked at again: gone, the
way is credited in workarounds-learned.json; still there, the model is told what failed and may not do it again. After
MAX_TRIES it is written up for the owner. With no answer from the model the rules' own first choice is taken.
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'stalls.lua').read_text(encoding='utf-8')
DAY = 1200
EVERY = DAY // 4
ORDER_DAYS, JOB_DAYS, SUSPENDED_DAYS, BUILD_DAYS = 5, 4, 2, 10
LOOP_TIMES, LOOP_DAYS = 4, 28
PATIENCE = 3 * DAY
MAX_TRIES = 4
MAX_LOOKS = 3
ASK_SECONDS = 60         # qwen3:8b answered in 17 to 40 seconds; 25 lost most of its answers
TALK_SECONDS = 150       # the whole talk about one trouble
CALLED_OFF_OFTEN = 10    # by themselves the rules take an order off the list only when it has failed this often
GOODS = ('WOOD', 'BOULDER', 'BAR', 'BLOCKS', 'THREAD', 'CLOTH', 'SKIN_TANNED', 'SMALLGEM', 'POWDER_MISC', 'SEEDS', 'PLANT', 'DRINK',
         'FOOD', 'BARREL', 'BIN', 'BUCKET', 'BOX', 'BED', 'TABLE', 'CHAIR', 'DOOR', 'COFFIN', 'SLAB', 'TOOL', 'TRAPPARTS', 'GLOB')
ASKS_PER_HOUR = 40
QUIET = 28 * DAY         # a trouble given up is left alone this long
TAIL = 1_500_000
# Rules that may be rested when they go round in circles; nothing that keeps the fort alive is here.
MAY_REST = ('stonestore', 'chains', 'cloth_orders', 'enclose', 'storage', 'masonry', 'greatworks', 'polish', 'springclean',
            'pictures', 'books', 'quarry', 'faith')
LOOPS = {  # event -> (the rule behind it, what makes two of them the same)
    'stone_quarry_dug': ('stonestore', lambda e: json.dumps([(e.get('quarry') or {}).get(k) for k in ('x', 'y', 'z')])),
    'stocks_stalled': (None, lambda e: ','.join(e.get('stocks') or [])),
    'workaround_exhausted': (None, lambda e: '%s %s' % (e.get('trouble'), e.get('subject'))),
    'furniture_replanned': ('enclose', lambda e: str(e.get('room')))}
MAKE = ('table', 'bed', 'chair', 'door', 'bucket', 'barrel', 'bin', 'stone_block', 'wood_block', 'mechanism', 'bag', 'rope',
        'plant_thread', 'charcoal', 'cage', 'stone_door', 'stone_hatch', 'hive')
# What of that answers a lack of each kind of goods. Without this the model ordered stone blocks for want of cut gems, twice.
MAKES_UP = {'TABLE': ('table',), 'BED': ('bed',), 'CHAIR': ('chair',), 'DOOR': ('door', 'stone_door'), 'HATCH_COVER': ('stone_hatch',),
            'BUCKET': ('bucket',), 'BARREL': ('barrel',), 'BIN': ('bin',), 'BLOCKS': ('stone_block', 'wood_block'),
            'TRAPPARTS': ('mechanism',), 'BOX': ('bag',), 'BAG': ('bag',), 'CHAIN': ('rope',), 'THREAD': ('plant_thread',),
            'BAR': ('charcoal',), 'CAGE': ('cage',), 'TOOL': ('hive',)}
TOOLS = {
    'look_stock': 'look: how many of a kind of goods the fort has and can reach. args: kind (WOOD BOULDER BAR THREAD CLOTH '
                  'SKIN_TANNED BOX POWDER_MISC SEEDS PLANT BARREL BIN TOOL TRAPPARTS), word (part of its name, or "")',
    'look_cancels': 'look: what the game said when jobs were called off. args: word',
    'look_shops': 'look: workshops of a kind, their queues and who may work there. args: word',
    'unsuspend': 'let the suspended job go on',
    'cancel_job': 'cancel the job; the rule that wanted it asks again when it can be done',
    'cancel_order': 'take the work order off the list, when the fort cannot do it',
    'open_shop': 'let every dwarf work in the workshop again, when only a few may',
    'remove_plan': 'take away the planned building',
    'make': 'make the goods that are missing. args: item (%s), count (1-10)' % ' '.join(MAKE),
    'rest_rule': 'rest the rule that goes round in circles. args: days (2-28)',
    'wait': 'leave it a few days, when it will come right by itself',
    'tell_owner': 'write it up for the owner, when no tool can help. args: note'}
FITS = {'order': ('cancel_order', 'open_shop', 'make', 'wait', 'tell_owner'),
        'job': ('unsuspend', 'cancel_job', 'open_shop', 'make', 'wait', 'tell_owner'),
        'building': ('unsuspend', 'cancel_job', 'remove_plan', 'make', 'wait', 'tell_owner'),
        'loop': ('rest_rule', 'make', 'wait', 'tell_owner')}
PROMPT = ('You keep a Dwarf Fortress fortress going. Something has stood still. Find out why and put it right, or find a way '
          'round it, as an experienced player would. Read "trouble" and "facts" first: "called_off" is the game\'s own reason. '
          'You may look closer first (tools beginning with look_), then you must act once. Do not repeat what already failed. '
          'If something needed is missing and can be made, make it; if the fort cannot do it at all, take it off the list.')


def call(steward, snapshot, mode, **extra):
    from fortress_autonomy import lua_string
    payload = dict(extra, save=snapshot['save'], site=snapshot['site'], mode=mode)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'STALLS_RESULT:' not in output:
        raise RuntimeError('No stall receipt: %s' % output.strip()[:120])
    return json.JSONDecoder().raw_decode(output.split('STALLS_RESULT:', 1)[1].lstrip())[0]


# --- what stands still ------------------------------------------------------------------------------------------------
def listed(value):
    return value if isinstance(value, list) else []


GROWS = ('ShearCreature', 'MilkCreature')


def marks(scan):
    """{key: (kind, id, name, days it may stand, a mark that changes when it moves)}"""
    out = {}
    for o in listed(scan.get('orders')):
        if o.get('name') in GROWS:
            continue   # 0.100.451: it waits for the wool to grow, not for a remedy (asked about six times in an hour, and told the owner)
        if o.get('active') and (o.get('left') or 0) > 0:
            out['order:%d' % o['id']] = ('order', o['id'], o['name'], ORDER_DAYS, o['left'])
    for j in listed(scan.get('jobs')):
        if j.get('order') is not None and 'order:%d' % j['order'] in out:
            continue   # the order speaks for its jobs
        if j['name'] == 'Construct building':
            continue   # the building speaks for its job
        out['job:%d' % j['id']] = ('job', j['id'], j['name'], SUSPENDED_DAYS if j.get('suspended') else JOB_DAYS,
                                   bool(j.get('suspended')))
    for b in listed(scan.get('buildings')):
        out['building:%d' % b['id']] = ('building', b['id'], '%s on Elevation %d' % (b['type'], shown(b['z'])),
                                        BUILD_DAYS if not b.get('suspended') else SUSPENDED_DAYS * 2, [b.get('stage'), bool(b.get('suspended'))])
    return out


def loops(lines, now, since=None):
    """Rules that did the same thing LOOP_TIMES within LOOP_DAYS. `lines`: history lines; game time is taken from the
    order events come in, so real time stands for it (a game day is a minute or more). `since`: {key: when it was last dealt
    with}; what happened before that is not counted again."""
    counts = {}
    for line in lines:
        if not any('"%s"' % k in line for k in LOOPS):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        rule = LOOPS.get(e.get('event'))
        if rule and time.time() - (e.get('time') or 0) < 4 * 3600:
            key = '%s:%s' % (e['event'], rule[1](e))
            if (e.get('time') or 0) <= (since or {}).get('loop:' + key, 0):
                continue
            counts[key] = counts.get(key, 0) + 1
    return {'loop:' + k: ('loop', k, k.replace('_', ' '), 0, n) for k, n in counts.items() if n >= LOOP_TIMES}


def standing(memory, found, now):
    """Update what was seen when, and return the troubles that have stood past their days, longest first."""
    seen = memory.setdefault('seen', {})
    for key in [k for k in seen if k not in found]:
        seen.pop(key)
    stuck = []
    for key, (kind, ident, name, days, mark) in found.items():
        rec = seen.get(key)
        if kind == 'loop':
            seen[key] = {'mark': mark, 'since': (rec or {}).get('since', now)}
            if not rec or mark > rec.get('mark', 0):
                stuck.append((10 ** 9 + mark, key))      # a rule going round in circles spoils more than one job
            continue
        if not rec or rec['mark'] != mark or now < rec['since']:
            seen[key] = {'mark': mark, 'since': now}
        elif now - rec['since'] >= days * DAY:
            stuck.append((now - rec['since'], key))
    return [k for _, k in sorted(stuck, reverse=True)]


# --- the model's tools --------------------------------------------------------------------------------------------------
def makeable(kind, facts):
    """The goods worth making for this trouble: only what a job needs and no worker can reach (0.100.375)."""
    if kind == 'loop':
        return list(MAKE)
    out = []
    for job in [facts] if kind == 'job' else listed(facts.get('jobs')):
        for need in listed(job.get('needs')):
            have, want = need.get('fitting_and_reachable'), need.get('quantity') or 1
            if have is None or have >= (want if want <= 10 else 1):      # cloth and bars count in other measures
                continue
            if need.get('kind') == 'BAR' and not any(w in (need.get('material') or '').lower() for w in ('coal', 'coke')):
                continue
            out += [i for i in MAKES_UP.get(need.get('kind'), ()) if i not in out]
    return out


def allowed(kind, ident, facts, tried):
    """Which acts make sense for this trouble, each at most once."""
    acts = [a for a in FITS[kind] if a not in tried or a == 'make']
    jobs = [facts] if kind == 'job' else listed(facts.get('jobs'))
    if not any(j.get('suspended') for j in jobs):
        acts = [a for a in acts if a != 'unsuspend']
    if not jobs:
        acts = [a for a in acts if a != 'cancel_job']
    if not makeable(kind, facts):
        acts = [a for a in acts if a != 'make']
    if not any(((s or {}).get('only_these_workers') or 0) > 0 for s in [facts.get('shop')] + [j.get('shop') for j in jobs]):
        acts = [a for a in acts if a != 'open_shop']
    if kind == 'loop' and (LOOPS.get(ident.split(':')[0]) or (None,))[0] not in MAY_REST:
        acts = [a for a in acts if a != 'rest_rule']
    return acts or ['tell_owner']


def rule_choice(kind, facts, acts):
    """What the rules would do by themselves, when the model gives no answer."""
    for a in ('unsuspend', 'open_shop', 'rest_rule'):
        if a in acts:
            return a
    if facts.get('place_reachable') is False and 'remove_plan' in acts:
        return 'remove_plan'
    if sum(r.get('times') or 0 for r in listed(facts.get('called_off'))) >= CALLED_OFF_OFTEN and 'cancel_order' in acts:
        return 'cancel_order'
    for a in ('wait', 'cancel_job', 'tell_owner'):
        if a in acts:
            return a
    return acts[0]


def ask(c, talk, acts, looks_left, goods=MAKE):
    names = acts + ([t for t in TOOLS if t.startswith('look_')] if looks_left else [])
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['tool', 'kind', 'word', 'item', 'count', 'days', 'reason'],   # all: what was left out was asked for blank
              'properties': {'tool': {'type': 'string', 'enum': names}, 'reason': {'type': 'string', 'maxLength': 160},
                             'kind': {'type': 'string', 'enum': list(GOODS)}, 'word': {'type': 'string', 'maxLength': 40}, 'item': {'type': 'string', 'enum': list(goods) or list(MAKE)},
                             'count': {'type': 'integer'}, 'days': {'type': 'integer'}, 'note': {'type': 'string', 'maxLength': 160}}}
    response = c.steward.client(timeout=ASK_SECONDS).chat(
        model=c.steward.model, think=False, format=schema, options={'temperature': 0, 'num_predict': 160, 'num_ctx': 4096},
        messages=talk + [{'role': 'user', 'content': 'Tools now: ' + json.dumps({n: TOOLS[n] if n != 'make' else TOOLS[n].replace(' '.join(MAKE), ' '.join(goods)) for n in names})}])
    got = json.loads(response.message.content)
    if got.get('tool') not in names:
        raise ValueError('no such tool: %s' % got.get('tool'))
    return got


def bounded(value, low, high, default):
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def act(c, snapshot, kind, ident, name, facts, got):
    """Do the one thing chosen. Returns what was done, in words."""
    tool = got['tool']
    jobs = [dict(facts, id=ident)] if kind == 'job' else listed(facts.get('jobs'))
    def lua(what, target):
        res = call(c.steward, snapshot, 'act', act=what, id=target)
        if not res.get('ok'):
            raise RuntimeError(res.get('why') or 'the game refused')
    if tool == 'unsuspend':
        for j in [j for j in jobs if j.get('suspended')][:4]:
            lua('unsuspend', j['id'])
        return 'the suspended job goes on'
    if tool == 'cancel_job':
        for j in jobs[:4]:
            lua('cancel_job', j['id'])
        return 'the job is cancelled, to be asked for again when it can be done'
    if tool == 'cancel_order':
        lua('cancel_order', ident)
        return 'the work order is taken off the list'
    if tool == 'remove_plan':
        lua('remove_plan', ident)
        return 'the plan is taken away'
    if tool == 'open_shop':
        shop = next(s for s in [facts.get('shop')] + [j.get('shop') for j in jobs] if (s or {}).get('only_these_workers'))
        lua('open_shop', shop['id'])
        return 'the workshop is open to everybody again'
    if tool == 'make':
        from fortress_skills import direct_jobs
        item = got.get('item') if got.get('item') in makeable(kind, facts) else None
        if not item:
            raise ValueError('nothing named to make')
        count = bounded(got.get('count'), 1, 10, 2)
        receipt = direct_jobs(c.steward, snapshot, {item: count})
        if not (receipt.get('added') or {}):
            raise RuntimeError('%s cannot be made now: %s' % (item, json.dumps(receipt.get('missing'))[:120]))
        return '%d %s ordered' % (count, item.replace('_', ' '))
    if tool == 'rest_rule':
        rule = LOOPS[ident.split(':')[0]][0]
        days = bounded(got.get('days'), 2, 28, 7)
        c.a.setdefault('rested', {})[rule] = game_now(snapshot) + days * DAY
        return 'the %s rule rests for %d days' % (rule, days)
    if tool == 'wait':
        return 'left a few days'
    c.loop.event('stall_for_owner', trouble=name, facts=facts, note=str(got.get('note') or got.get('reason') or '')[:400])
    return 'written up for the owner'


def rested(state, name, now):
    """Whether a rule is resting (asked by the overseer before each service)."""
    until = (state.get('rested') or {}).get(name)
    return bool(name in MAY_REST and until is not None and until - 28 * DAY <= now < until)


def handle(c, snapshot, memory, key, found):
    kind, ident, name, _, mark = found[key]
    now = game_now(snapshot)
    cases = memory.setdefault('cases', {})
    case = cases.setdefault(key, {'since': now, 'tried': [], 'name': name, 'kind': kind})
    if kind == 'loop':
        facts = {'done_again_and_again': mark, 'rule': LOOPS[ident.split(':')[0]][0], 'what': name}
    else:
        facts = call(c.steward, snapshot, 'why', kind=kind, id=ident)
        if facts.get('gone'):
            cases.pop(key, None)
            return None
    working = [j for j in ([facts] if kind == 'job' else listed(facts.get('jobs'))) if j.get('has_worker')]
    if working:                          # a dwarf is at it this moment: it moves, however slowly (0.100.384)
        memory['seen'][key]['since'] = now
        cases.pop(key, None)
        return None
    acts = allowed(kind, ident, facts, [t['tool'] for t in case['tried']])
    days = (now - (memory['seen'].get(key) or {}).get('since', now)) // DAY
    talk = [{'role': 'system', 'content': PROMPT},
            {'role': 'user', 'content': json.dumps({'trouble': '%s: %s' % (kind, name), 'days_standing': days, 'facts': facts,
                                                    'already_tried_and_failed': case['tried']})[:6000]}]
    asks = memory['asks'] = [t for t in memory.get('asks') or [] if time.time() - t < 3600]
    looked, got, who = [], None, 'ollama'
    # 0.100.384: a suspended job is simply let go on; the model chose that every time, after 15 to 60 seconds of the game's own
    # processor (101 questions in three hours, a sixth of the time).
    plain = 'unsuspend' in acts
    if not plain and len(asks) < ASKS_PER_HOUR and not getattr(c, 'dry_run', False):
        try:
            began = time.time()
            for turn in range(MAX_LOOKS + 1):
                asks.append(time.time())
                got = ask(c, talk, acts, turn < MAX_LOOKS and time.time() - began < TALK_SECONDS - 2 * ASK_SECONDS,
                          makeable(kind, facts))
                if not got['tool'].startswith('look_'):
                    break
                what = got['tool'][5:]
                try:
                    answer = call(c.steward, snapshot, 'look', what=what, also=(got.get('word') or '') if what == 'stock' else '',
                                  word=(got.get('kind') if what == 'stock' else got.get('word')) or '').get('answer')
                except Exception as exc:      # a look that fails is told to the model, not the end of the talk
                    answer = {'error': str(exc)[:120]}
                looked.append({'tool': got['tool'], 'word': got.get('word'), 'kind': got.get('kind')})
                talk += [{'role': 'assistant', 'content': json.dumps(got)}, {'role': 'user', 'content': json.dumps({'answer': answer})[:1800]}]
                got = None
        except Exception as exc:
            c.loop.event('stall_model_slow', trouble=name, error=str(exc)[:160])
            got = None
    if got is None:
        got, who = {'tool': rule_choice(kind, facts, acts), 'reason': 'the rules\' own choice'}, 'rules'
    try:
        did = act(c, snapshot, kind, ident, name, facts, got)
    except Exception as exc:
        case['tried'].append({'tool': got['tool'], 'why_failed': str(exc)[:160]})
        case['at'] = now - PATIENCE      # tried again at the next look, another way
        c.loop.event('stall_tool_failed', trouble=name, tool=got['tool'], by=who, error=str(exc)[:200])
        return None
    case.update(at=now, tool=got['tool'], did=did)
    if kind == 'loop':
        memory.setdefault('loops_dealt', {})[key] = time.time()
    c.loop.event('stall_handled', trouble=name, sort=kind, days=days, by=who, looked=looked, tool=got['tool'], did=did,
                 why=str(got.get('reason') or '')[:240], called_off=listed(facts.get('called_off'))[:2])
    return 'Stall: %s had not moved for %d days; %s.' % (name, days, did)


def judge(c, memory, found, now):
    """Look back at what was tried: gone is a win; still there after its patience is a failure."""
    from fortress_workaround import note
    cases = memory.setdefault('cases', {})
    for key, case in list(cases.items()):
        if case.get('given_up') is not None:
            if now - case['given_up'] >= QUIET or key not in found:
                cases.pop(key)
            continue
        if not case.get('tool'):
            if key not in found:
                cases.pop(key)
            continue
        moved = key not in found or (case['kind'] != 'loop' and (memory['seen'].get(key) or {}).get('since', 0) > case['at'])
        if case['kind'] == 'loop':
            moved = key not in found or found[key][4] <= (case.get('count') or found[key][4]) and now - case['at'] >= PATIENCE
            case.setdefault('count', found[key][4] if key in found else 0)
        if moved:
            if case['tool'] not in ('tell_owner', 'cancel_order', 'cancel_job', 'remove_plan'):
                note('stall_' + case['kind'], case['tool'], True)
            c.loop.event('stall_solved', trouble=case['name'], tool=case['tool'], did=case.get('did'))
            cases.pop(key)
        elif now - case['at'] >= PATIENCE:
            note('stall_' + case['kind'], case['tool'], False)
            case['tried'].append({'tool': case.pop('tool'), 'why_failed': 'it still stood there %d days later' % (PATIENCE // DAY)})


def step(controller, snapshot):
    if idle(controller):
        return None
    memory = controller.a.setdefault('skills', {}).setdefault('stalls', {})
    now = game_now(snapshot)
    if not due(memory, now, EVERY):
        return None
    try:
        found = marks(call(controller.steward, snapshot, 'scan'))
    except Exception as exc:
        controller.loop.event('stall_scan_failed', error=str(exc)[:200])
        return None
    try:
        from fortress_decision_health import read_tail
        found.update(loops(read_tail(controller.loop.directory / 'history.jsonl'), now, memory.get('loops_dealt')))
    except Exception:
        pass
    stuck = standing(memory, found, now)
    judge(controller, memory, found, now)
    cases = memory['cases']
    pick = None
    for key in stuck:
        case = cases.get(key) or {}
        if case.get('given_up') is not None or (case.get('tool') and now - case.get('at', 0) < PATIENCE):
            continue
        if len(case.get('tried') or []) >= MAX_TRIES:
            case['given_up'] = now
            controller.loop.event('stall_for_owner', trouble=case['name'], tried=case['tried'], note='every tool tried has failed')
            continue
        pick = key
        break    # one trouble a look: the model is asked, and the fort moves on
    said = handle(controller, snapshot, memory, pick, found) if pick else None
    memory['last'] = {'watching': len(found), 'standing': len(stuck), 'cases': len(cases)}
    controller.loop.save()
    return said
