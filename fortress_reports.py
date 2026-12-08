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

SOURCE = (ROOT / 'story_reports.lua').read_text(encoding='utf-8')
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
    return m.group(1) if m else None


def listing(items, most=6):
    items = list(dict.fromkeys(i for i in items if i))
    if len(items) > most:
        return ', '.join(items[:most]) + ' and %d more' % (len(items) - most)
    return ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else (items[0] if items else '')


def beats_from(reports):
    """(year, tick, text) beats from the game's reports, heaps gathered."""
    out, heaps = [], {}
    for r in reports:
        kind, text = r.get('type'), ' '.join(clean(str(r.get('text', ''))).split())
        if not text or kind in QUIET:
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
    for year, tick, text in beats_from(state['reports']):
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
    memory['added'] = memory.get('added', 0) + added
    if added:
        saga.save()
        controller.loop.event('chronicle_fed', beats=added)
    controller.loop.save()
    return None
