"""What the alerts said, answered (0.100.215; owner 2026-12-17 23:35 "make those fixes", after the left-side alerts
were closed by the pause watcher in 0.100.211). The alerts were the game telling the fort what was wrong:

  "Tekkud Ekuriden, Doctor cancels Place in traction: No available traction bench."
  "èrith Febrigòth, Doctor has slipped into depression..."

Four times a game day `cancels.lua` reads every report since the last one: each "X cancels JOB: REASON." and each
breakdown (depression, a tantrum, melancholy, raving, berserk, oblivious). Each goes to the rule that can answer it:

  - no traction bench: the medical pass runs now (traction.lua plans a bench in every hospital without one and the
    mechanic is asked for them through the stock table);
  - a cancelled job that names a thing the fort can make (a splint, a bucket, rope, a table, cloth ...): that stock is
    asked for three more, for a game week (fortress_stocks.demand);
  - a breakdown: the moods are read today, not at their day's turn, and the mood council may sit at once on the
    dwarves who broke (at most once a game week), however content the rest of the fort is;
  - every other reason is counted; one seen five times or more in a day is told to the overseer and logged
    (job_cancels), so a new trouble does not hide among the reports.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'cancels.lua').read_text(encoding='utf-8')
DAY = 1200
WEEK = 7 * DAY
PACE = DAY // 4
LOUD = 5          # A reason this many times in one read is told.
MORE = 3          # Items asked for, for each reason that names a stock.

# Words in a cancel reason -> the stock that answers it (longest first, so 'traction bench' wins over 'bench').
STOCK_WORDS = (
    ('silk cloth', 'silk_cloth'), ('traction bench', 'traction_bench'), ('scroll roller', 'scroll_rollers'), ('large pot', 'large_pot'),
    ('wheelbarrow', 'wheelbarrow'), ('minecart', 'minecart'), ('bookcase', 'bookcase'), ('millstone', 'millstone'),
    ('mechanism', 'mechanism'), ('splint', 'splint'), ('crutch', 'crutch'), ('bucket', 'bucket'), ('barrel', 'barrel'),
    ('coffin', 'coffin'), ('goblet', 'goblet'), ('flask', 'flask'), ('waterskin', 'flask'), ('quern', 'quern'),
    ('table', 'table'), ('chair', 'chair'), ('throne', 'chair'), ('door', 'door'), ('cage', 'cage'), ('rope', 'rope'),
    ('chain', 'chain'), ('bag', 'bag'), ('bin', 'bin'), ('jug', 'jug'), ('thread', 'plant_thread'),
    ('cloth', 'plant_cloth'), ('bed', 'bed'),
)


def stock_for(reason):
    low = ' ' + (reason or '').lower() + ' '
    if 'need' not in low and 'no available' not in low and 'lack' not in low:
        return None
    if 'undisturbed' in low:   # Webs to collect, not thread to make.
        return None
    for word, key in STOCK_WORDS:
        if ' ' + word in low:
            return key
    return None


def read(steward, snapshot, since):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'since': since}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CANCELS_RESULT:' not in output:
        raise RuntimeError('No cancels receipt')
    result = json.JSONDecoder().raw_decode(output.split('CANCELS_RESULT:', 1)[1].lstrip())[0]
    for key in ('cancels', 'breaks'):
        if result.get(key) == {}:
            result[key] = []
    return result


def route(controller, result, now):
    """Send each finding to its rule; returns the messages for the overseer."""
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('alerts', {})
    messages, asked, loud = [], [], []
    for c in result.get('cancels') or []:
        reason, n = c.get('reason') or '', c.get('n') or 0
        if 'traction bench' in reason.lower():
            skills.setdefault('medical', {}).pop('checked_at', None)   # The medical pass runs this cycle.
            if not memory.get('traction_told'):
                memory['traction_told'] = True
                messages.append('Alerts: a doctor could not put a patient in traction for want of a bench; '
                                'the hospitals are given traction benches.')
            continue
        key = stock_for(reason)
        if key:
            from fortress_stocks import ask
            ask(controller, key, MORE, now + WEEK, now)
            asked.append(key)
        elif n >= LOUD:
            loud.append('%s: %s (%d)' % (c.get('job'), reason, n))
    if asked:
        asked = sorted(set(asked))
        controller.loop.event('cancel_stock_asked', stocks=asked)
        messages.append('Alerts: jobs were cancelled for want of %s; more are being made.' % ', '.join(k.replace('_', ' ') for k in asked))
    if loud:
        controller.loop.event('job_cancels', reasons=loud[:8])
        messages.append('Alerts: jobs often cancelled: %s.' % '; '.join(loud[:4]))
    breaks = result.get('breaks') or []
    if breaks:
        skills.setdefault('moods', {}).pop('checked_at', None)   # The moods are read this cycle.
        council = skills.setdefault('moodcouncil', {})
        names = sorted({b['name'] for b in breaks})
        if now - council.get('crisis_at', -10 ** 9) >= WEEK:
            council['crisis'] = names
            council['crisis_at'] = now
        controller.loop.event('dwarves_broke', breaks=breaks[:10])
        messages.append('Alerts: %s; the moods are read today and the mood council may sit on it.' % '; '.join(
            '%s (%s)' % (b['name'].split(',')[0], b['kind']) for b in breaks[:4]))
    return messages


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('alerts', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    try:
        result = read(controller.steward, snapshot, memory.get('since', -1))
    except Exception as exc:
        controller.loop.event('alerts_failed', error=str(exc)[:300])
        return None
    first = memory.get('since', -1) < 0
    memory['since'] = result.get('last', memory.get('since', -1))
    if first:
        return None   # The first read only finds the place: old reports are not answered again.
    messages = route(controller, result, now)
    controller.loop.save()
    return ' '.join(messages) or None
