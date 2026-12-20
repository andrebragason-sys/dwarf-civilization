"""Everything that could make a story, handed to the chronicler (0.97.0; the owner,
2026-12-08: "Make sure all things that could make for interesting parts of
stories are logged and made available to the chronicler").

The chronicle is told from the saga's beats. Until now those were deaths,
births, moods, arrivals and the game's popup announcements; the rest went past
unseen: the game's own reports (ore and gems struck, masterpieces, visitors,
petitions ignored, a dwarf attached to an axe, a ghost risen, a soldier made),
and the fort's own works (halls finished, volunteers drilling, memorials, the
charter, the councils, temples, sieges answered, pictures taken).

Every two minutes of real time this turns both into beats:
  - `story_reports.lua` reads the game's reports since the last one read, leaves
    out the fight-by-fight spam and the bookkeeping, and the rest become beats,
    gathered where they come in heaps (the miners struck six kinds of stone, the
    masterpieces of a week, a crowd of visitors);
  - `fortress_works` reads the overseer's own events since the last reading and
    turns those worth telling into plain sentences.
A beat already told (the same words) is not told twice. The beats carry into
every page the chronicler writes: the diary and dispatches, the season's
chapter and the year's chronicle.
"""
import json
import re
import time

from fortress_ai import ROOT, clean
from fortress_rules import idle

SOURCE = (ROOT / 'lua' / 'story_reports.lua').read_text(encoding='utf-8')
EVERY = 120        # Seconds of real time between readings.
MOST = 40          # Beats from the game's reports in one reading, at most.
GATHER = {         # Report types told together, as one beat a reading.
    'STRUCK_MINERAL': 'The miners struck %s.',
    'STRUCK_ECONOMIC_MINERAL': 'The miners struck %s.',
    'STRUCK_DEEP_METAL': 'The miners struck %s.',
    'STRUCK_OUTDOOR_MINERAL': 'The miners struck %s.',
    'GUEST_ARRIVAL': 'Visitors came: %s.',
    'MASTERPIECE_CRAFTED': None, 'MASTERPIECE_ENGRAVING': None, 'MASTERPIECE_CONSTRUCTION': None,
    'MASTERPIECE_FOOD': None, 'MASTERPIECE_ARCHITECTURE': None,
}
QUIET = {'SEASON_SPRING', 'SEASON_SUMMER', 'SEASON_AUTUMN', 'SEASON_WINTER', 'MERCHANTS_LEAVING_SOON',
         'PROFESSION_CHANGES'}  # Told only now and then: a season's turn is in every page's date anyway.


def read(steward, snapshot, after):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'after': after, 'first': 200}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REPORTS_RESULT:' not in output:
        raise RuntimeError('No reports receipt')
    result = json.JSONDecoder().raw_decode(output.split('REPORTS_RESULT:', 1)[1].lstrip())[0]
    if not isinstance(result.get('reports'), list):
        result['reports'] = []
    return result


def struck(text):
    m = re.search(r'struck (.+?)!', text)
    return m.group(1) if m else None


def visitor(text):
    m = re.match(r'(.+?) is visiting', text)
    return m.group(1).rstrip(' ,') if m else None


def listing(items, most=6):
    items = list(dict.fromkeys(i for i in items if i))
    if len(items) > most:
        return ', '.join(items[:most]) + ' and %d more' % (len(items) - most)
    return ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else (items[0] if items else '')


FIGHT = re.compile(r'fight|attack|wound|injur|tide|death|stand by|part in this|fear|gruesome|blood|broken|struck',
                   re.I)
CRY_GAP = 1200     # Cries of alarm each within a day of the last are one alarm.


def names(rows):
    rows = [str(n).split(',')[0].split(' "')[0] for n in rows or [] if n]
    return ', '.join(rows[:-1]) + ' and ' + rows[-1] if len(rows) > 1 else (rows[0] if rows else '')


def where(skills, r):
    try:
        from fortress_sightings import place
        return place(skills or {}, int(r['pos']['z']), r['pos'].get('x'), r['pos'].get('y'))
    except Exception:
        return None


def alarm(skills, rows):
    """One beat for a run of cries of alarm (0.99.4): where it went up, who raised it, who was seen."""
    first = rows[0]
    text = ' '.join(dict.fromkeys(' '.join(clean(str(r.get('text', ''))).split()) for r in rows))
    if len(rows) > 1:
        text += ' (the cry went up %d times)' % len(rows)
    spot = where(skills, first)
    raised = names(next((r.get('near') for r in rows if r.get('near')), []))
    seen = next((r.get('culprit') for r in rows if isinstance(r.get('culprit'), dict)), None)
    bits = []
    if spot:
        bits.append('It was raised ' + spot)
    if raised:
        bits.append(('by ' if bits else 'It was raised by ') + raised)
    line = text + (' ' + ', '.join(bits) + '.' if bits else '')
    if seen:
        line += ' They saw %s, a %s %s.' % (seen.get('name') or 'it', (seen.get('race') or '').lower(),
                                           (seen.get('profession') or '').lower())
        line = line.replace('  ', ' ').replace(' .', '.')
    elif raised:
        line += ' The foe had slipped back into hiding before anyone could make out more than a shape.'
    return line


def found(skills, r, text):
    """A body found (0.99.4): where it lay and who was nearest."""
    spot, nearest = where(skills, r), names(r.get('near'))
    if not spot and not nearest:
        return text
    tail = ' The body lay %s' % spot if spot else ' The body was found'
    return text + tail + ('; nearest were %s.' % nearest if nearest else '.')


def brawl(rows):
    """A fight among the dwarves, told once (0.99.11): in 263 a brawl drew in 195 and gave the
    chronicle fifty lines of single cries ("This is my fight too.")."""
    speakers, cries = [], {}
    for r in rows:
        text = ' '.join(clean(str(r.get('text', ''))).split())
        who, _, said = text.partition(': ')
        if not said or not FIGHT.search(said):
            continue  # Everyday talk ("I talked to an acquaintance.") is no fight.
        speakers.append(who.split(',')[0].split(' "')[0])
        first = said.split('  ')[0].split('. ')[0].rstrip('.!') + ('!' if '!' in said.split('. ')[0] else '.')
        cries[first] = cries.get(first, 0) + 1
    speakers = list(dict.fromkeys(speakers))
    if not speakers:
        return None
    common = sorted(cries, key=lambda c: -cries[c])[:2]
    line = 'A fight broke out and spread: %s %s drawn in.' % (listing(speakers, 6), 'was' if len(speakers) == 1 else 'were')
    if common:
        line += ' "%s"' % common[0]
    if len(common) > 1:
        line += ' Others cried, "%s"' % common[1]
    return line


def beats_from(reports, skills=None):
    """(year, tick, text) beats from the game's reports, heaps gathered."""
    out, heaps, cries, fight = [], {}, [], []
    for r in reports:
        kind, text = r.get('type'), ' '.join(clean(str(r.get('text', ''))).split())
        if not text or kind in QUIET:
            continue
        if kind == 'CONFLICT_CONVERSATION':
            fight.append(r)
            continue
        if 'GRIP' in str(kind) or kind in ('LOSE_HOLD_OF_ITEM', 'FALL_OVER', 'STAND_UP', 'PAIN_KO', 'REGAIN_CONSCIOUSNESS'):
            continue  # The blow-by-blow of a fight (0.99.11).
        if str(kind).startswith('AMBUSH') or 'NIGHT_ATTACK' in str(kind):
            if cries and cries[-1][-1].get('year') == r.get('year') and \
                    (r.get('tick') or 0) - (cries[-1][-1].get('tick') or 0) <= CRY_GAP:
                cries[-1].append(r)
            else:
                cries.append([r])
            continue
        if kind == 'CITIZEN_DEATH' and 'found dead' in text:
            out.append((r.get('year'), r.get('tick'), found(skills, r, text)))
            continue
        if kind in GATHER:
            heaps.setdefault('struck' if kind.startswith('STRUCK') else 'masterpiece' if kind.startswith('MASTERPIECE')
                             else kind, []).append(r)
            continue
        out.append((r.get('year'), r.get('tick'), text))
    for heap, rows in heaps.items():
        last = rows[-1]
        if heap == 'struck':
            text = 'The miners struck %s.' % listing([struck(r['text']) for r in rows])
        elif heap == 'GUEST_ARRIVAL':
            text = 'Visitors came: %s.' % listing([visitor(r['text']) for r in rows])
        else:  # Masterpieces: each told, the rest counted.
            for r in rows[:4]:
                out.append((r.get('year'), r.get('tick'), ' '.join(clean(str(r['text'])).split())))
            if len(rows) > 4:
                out.append((last.get('year'), last.get('tick'), '%d more masterpieces were made.' % (len(rows) - 4)))
            continue
        out.append((last.get('year'), last.get('tick'), text))
    if fight:
        line = brawl(fight)
        if line:
            out.append((fight[0].get('year'), fight[0].get('tick'), line))
    for rows in cries:
        out.append((rows[0].get('year'), rows[0].get('tick'), alarm(skills, rows)))
    out.sort(key=lambda b: ((b[0] or 0), (b[1] or 0)))
    return out[-MOST:]


def step(controller, snapshot):
    """Turn new game reports and the overseer's works into beats for the chronicle."""
    if not getattr(controller, 'saga', None) or not controller.saga.data.get('cast'):
        return None
    memory = controller.a.setdefault('skills', {}).setdefault('chronicle_feed', {})
    if idle(controller):
        return None
    now = time.time()
    if now - memory.get('checked_at', 0) < EVERY:
        return None
    memory['checked_at'] = now
    saga = controller.saga
    if not memory.get('pruned_at'):
        # Once: the lines of fights kept as threats (a sparring siege operator's every
        # blow) go, and a siege operator's news is no threat; so the saga has room.
        from fortress_story import blow, threat
        before = len(saga.data['beats'])
        saga.data['beats'] = [b for b in saga.data['beats'] if not (b['kind'] == 'threat' and blow(b.get('text') or ''))]
        for b in saga.data['beats']:
            if b['kind'] == 'threat' and not threat(b.get('text') or ''):
                b['kind'] = 'announcement'
        memory.update(pruned_at=now, pruned=before - len(saga.data['beats']))
        saga.save()
        controller.loop.event('saga_fights_pruned', count=memory['pruned'])
    if not memory.get('refed_at'):
        # Once (0.97.1): what was read while the full saga dropped every new beat is read again.
        memory.update(refed_at=now, after=-1, works_since=now - 6 * 3600)
    if not memory.get('mended_at'):
        # Once (0.97.1): lines told with names garbled by the old encoding are told again without them.
        saga.data['beats'] = [b for b in saga.data['beats'] if not (b['kind'] == 'work' and '\ufffd' in (b.get('text') or ''))]
        memory.update(mended_at=now, works_since=now - 6 * 3600)
    told = {b['text'] for b in saga.data['beats'][-400:]}
    added = 0
    # The game's reports.
    after = memory.get('after', -1)
    state = read(controller.steward, snapshot, after)
    if (state.get('last') or -1) < after:  # Another fort, or the reports were cleared: start again.
        after = -1
    memory['after'] = state.get('last', after)
    for year, tick, text in beats_from(state['reports'], controller.a.get('skills', {})):
        if text[:300] not in told:
            saga.beat('report', year or snapshot['year'], tick or snapshot['tick'], text)
            told.add(text[:300])
            added += 1
    # The overseer's own works.
    from fortress_works import works
    since = memory.get('works_since') or now - 3600
    for text in works(controller.loop.directory, since=since, keep=60):
        if text[:300] not in told:
            saga.beat('work', snapshot['year'], snapshot['tick'], text)
            told.add(text[:300])
            added += 1
    memory['works_since'] = now
    # Who saw what (0.99.3): the hostile creatures in sight, where, the dwarves nearest them, and their end.
    try:
        from fortress_sightings import read as sighted, sentences, known_ids
        watch = memory.setdefault('sightings', {})
        for text in sentences(controller.a.get('skills', {}), watch, sighted(controller.steward, snapshot, known_ids(watch))):
            if text[:300] not in told:
                saga.beat('threat' if 'was seen' in text or 'were seen' in text else 'report',
                          snapshot['year'], snapshot['tick'], text)
                told.add(text[:300])
                added += 1
    except Exception as exc:
        controller.loop.event('sighting_failed', error=str(exc)[:200])
    memory['added'] = memory.get('added', 0) + added
    if added:
        saga.save()
        controller.loop.event('chronicle_fed', beats=added)
    controller.loop.save()
    return None
