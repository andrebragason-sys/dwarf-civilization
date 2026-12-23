"""Discoveries told in the world (0.100.330; owner 2026-12-21 16:43: when the harness finds out what went wrong in the
fort, "write a note to the chronicler to write a story in-world about the dwarves figuring this out ... as if dwarves
are learning and figuring things out").

A harness note (harness-log.json) can carry a `discovery`: what the dwarves would have seen, worked out and changed,
in their own terms (stills, barrels, tallies), and whose work it was (a skill, such as BREWING). Once, for the fort
being played, the dwarf best at that work who is still alive writes a page about it in their own words (a 'voice'
story for the chronicler), so the fort's story learns what its keepers learned. Never code, versions or the harness.
"""
from fortress_ai import ROOT

HOW = ('Tell it in the world, as the dwarves found it: someone noticed something wrong, they looked into it, worked out '
       'the cause in their own terms, and set it right. Proud, rueful or angry as your own temper is; never mention code, '
       'versions, a harness, an AI or a player.')


def pending(controller, fort_name):
    """The harness notes with a discovery for this fort not yet told, oldest first."""
    import json
    try:
        log = json.loads((ROOT / 'harness-log.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    told = set((controller.a.get('skills', {}).get('discoveries') or {}).get('told') or [])
    return [e for e in log.get('entries') or [] if isinstance(e.get('discovery'), dict) and e.get('title') not in told
            and (not fort_name or fort_name in str(e.get('fort') or ''))]


def author(saga, skill):
    """The living grown dwarf best at the work: one whose trade it is first (a brewer for BREWING), then the most
    skilled (their best skills as the saga keeps them). 0.100.332: the first page went to a miner with some brewing."""
    best, key = None, None
    stem = (skill or '')[:4].lower()
    for k, person in (saga.data.get('cast') or {}).items():
        if not person.get('alive') or (person.get('age') or 0) < 12:
            continue
        rating = max([s.get('rating') or 0 for s in person.get('skills') or [] if s.get('name') == skill] or [-1])
        if rating < 0:
            continue
        score = (bool(stem) and stem in str(person.get('profession') or '').lower(), rating)
        if best is None or score > best:
            best, key = score, k
    return key


def step(controller, snapshot):
    saga = getattr(controller, 'saga', None)
    scribe = getattr(controller, 'scribe', None)
    if not saga or not scribe or not getattr(controller, 'tell_story', False):
        return None
    memory = controller.a.setdefault('skills', {}).setdefault('discoveries', {})
    fort = str(((saga.data.get('fort_name') or {}).get('english')) or snapshot.get('fortress') or '')
    # 0.100.437: the newest first, and one a fortnight: thirty-five notes had been filed under the wrong fort and waited all at once.
    now = snapshot['year'] * 403200 + snapshot['tick']
    if memory.get('at') is not None and 0 <= now - memory['at'] < 14 * 1200:
        return None
    for entry in pending(controller, fort)[-1:]:
        found = entry['discovery']
        key = author(saga, found.get('skill') or '')
        if key is None:   # Nobody does that work: the bookkeeper's kind of dwarf tells it, whoever knows numbers best.
            key = author(saga, 'APPRAISAL') or author(saga, 'ORGANIZATION')
        if key is None:
            return None
        from fortress_story import label
        from fortress_lore import game_date
        facts = {'date': game_date(snapshot['year'], snapshot['tick']), 'fortress_name': saga.data.get('fort_name'),
                 'author': saga.profile(key), 'what_the_dwarves_found_out': found.get('what'),
                 'what_it_cost_the_hold': found.get('cost'), 'what_they_changed': found.get('change'),
                 'how_to_tell_it': HOW, 'citizens': snapshot.get('citizens'),
                 'drink': (snapshot.get('supplies') or {}).get('DRINK', 0)}
        facts = {k: v for k, v in facts.items() if v not in (None, '', [])}
        job = {'kind': 'voice', 'year': snapshot['year'], 'tick': snapshot['tick'], 'author_id': int(key),
               'author': label(saga.data['cast'][key]), 'payload': facts}
        name = 'voice-discovery-%d-%d-%s' % (snapshot['year'], snapshot['tick'], key)
        if scribe.request(name, 'voice', facts, job, about=job['author']):
            memory.setdefault('told', []).append(entry['title'])
            memory['at'] = now
            memory['told'] = memory['told'][-100:]
            controller.loop.event('discovery_told', title=entry['title'], author=job['author'])
            controller.loop.save()
            return 'Story: %s writes of what the hold found out (%s).' % (job['author'], entry['title'])
    return None
