"""The Moot's register: who was judged, what they were sentenced to, and if and when it was done
(owner, 2026-12-11: "the vampire mayor was banished, make sure notes are kept of who gets banished or
sentenced and if and when the sentence gets carried out").

Built from the harness's own events in <fort>/history.jsonl (fortress_tribunal):
  moot_judgement          a hearing: severity, sentence, reason, what was done at once ('carried')
  moot_sentence_done      the sentence is done (execute: the condemned is gone; exile: left the hold)
  moot_sentence_commuted  a death sentence set aside, the accused watched instead
  moot_sentence_banished  a death sentence that could not be done turned to banishment
placed in game time by series.jsonl, with saga.json for a death the fort saw. Kept in
<fort>/sentences.json (a case once written stays, even if older history is trimmed) and shown on
Dwarf Civilization Justice.html, on the dwarves' pages, and to the writers (fortress_desk).

Fair play: only those the hold found out are ever judged; a reason that names someone as the drinker
of blood (which no dwarf saw) is cut to its other sentences, and every page goes through
fortress_grave.public().
"""
import json
import re
import time
from pathlib import Path

from fortress_site import esc, read_json, read_jsonl

JUSTICE_PAGE = 'Dwarf Civilization Justice.html'
WORDS = {'execute': 'death', 'exile': 'banishment', 'watch': 'to be watched'}


def game_clock(directory):
    """Real time -> (year, tick), by the nearest series row."""
    rows = sorted((r['time'], r['year'], r.get('tick')) for r in read_jsonl(Path(directory) / 'series.jsonl')
                  if r.get('time') and r.get('year') is not None)
    import bisect
    times = [r[0] for r in rows]

    def at(t):
        """Between the two nearest rows, game time is taken to run evenly with the clock."""
        if not rows or t is None:
            return None, None
        i = bisect.bisect_left(times, t)
        if 0 < i < len(rows):
            (r0, y0, k0), (r1, y1, k1) = rows[i - 1], rows[i]
            g0, g1 = int(y0) * 403200 + int(k0 or 0), int(y1) * 403200 + int(k1 or 0)
            if r1 > r0 and g1 >= g0 and g1 - g0 < 403200:
                g = int(g0 + (g1 - g0) * (t - r0) / (r1 - r0))
                return g // 403200, g % 403200
        best = min((rows[j] for j in (i - 1, i) if 0 <= j < len(rows)), key=lambda r: abs(r[0] - t))
        return int(best[1]), int(best[2] or 0)
    return at


def when(year, tick):
    from fortress_legends import when as w
    return w(year, tick)


def fair_reason(text):
    """A hearing's reason without any sentence that says who drank the blood (nobody saw it)."""
    keep = []
    for sentence in re.split(r'(?<=[.!?])\s+', text or ''):
        if re.search(r'drain|blood', sentence, re.I) and not re.search(r"\bno\b|\bnot\b|n't|\bnone\b|never", sentence, re.I):
            continue
        keep.append(sentence)
    return ' '.join(keep).strip()


def build(directory):
    """{unit id: case}, oldest first; also written to <fort>/sentences.json."""
    directory = Path(directory)
    clock = game_clock(directory)
    revealed = (read_json(directory / 'revelations.json', {}) or {}).get('revealed') or {}
    cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
    old = (read_json(directory / 'sentences.json', {}) or {}).get('cases') or {}
    cases = {}
    for e in read_jsonl(directory / 'history.jsonl'):
        kind = e.get('event') or ''
        if not kind.startswith('moot_') or e.get('unit') is None:
            continue
        key = str(e['unit'])
        year, tick = clock(e.get('time'))
        case = cases.setdefault(key, {'unit': e['unit'], 'hearings': [], 'events': []})
        if e.get('name'):
            case['name'] = e['name']
        if kind == 'moot_judgement':
            case['shown'] = e.get('shown') or case.get('shown')
            case['hearings'].append({'year': year, 'tick': tick, 'date': when(year, tick), 'severity': e.get('severity'),
                                     'sentence': e.get('sentence'), 'reason': fair_reason(e.get('reason')),
                                     'carried': e.get('carried')})
        elif kind in ('moot_sentence_done', 'moot_sentence_commuted', 'moot_sentence_banished'):
            case['events'].append({'kind': kind[len('moot_sentence_'):], 'sentence': e.get('sentence'), 'carried': e.get('carried'),
                                   'year': year, 'tick': tick, 'date': when(year, tick)})
    for key, case in cases.items():
        rev = revealed.get(key) or {}
        case['found_out_as'] = rev.get('role_words')
        case['found_out'] = rev.get('date')
        case['citizen'] = rev.get('citizen')
        person = cast.get(key) or {}
        case['outcome'] = outcome(case, person)
    for key, case in old.items():  # What was once written stays written.
        cases.setdefault(key, case)
    out = {'taken': time.time(), 'cases': dict(sorted(cases.items(), key=lambda kv: (kv[1]['hearings'] or [{}])[0].get('year') or 0))}
    temp = directory / 'sentences.json.tmp'
    temp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    temp.replace(directory / 'sentences.json')
    return out['cases']


def outcome(case, person):
    """Where the case stands, in words: {'state', 'words', 'date'}."""
    hearings, events = case['hearings'], case['events']
    last = hearings[-1] if hearings else {}
    done = [e for e in events if e['kind'] == 'done']
    banished = [e for e in events if e['kind'] == 'banished']
    commuted = [e for e in events if e['kind'] == 'commuted']
    death = person.get('death') or {}
    if done:
        d = done[-1]
        if d.get('sentence') == 'exile':
            how = 'Banished: left the hold for ever'
            if banished:
                how = ('Sentenced to death on %s; the squads could not kill %s, so the sentence was turned to banishment '
                       'on %s. Left the hold for ever' % (first_of(hearings, 'execute'), 'her' if person.get('sex') == 'female' else 'him',
                                                          banished[-1]['date']))
            return {'state': 'banished', 'words': how, 'date': d['date'], 'year': d['year'], 'tick': d['tick']}
        if death:
            return {'state': 'executed', 'words': 'Put to death', 'date': when(death.get('year'), death.get('tick')),
                    'year': death.get('year'), 'tick': death.get('tick')}
        return {'state': 'gone', 'words': 'Sentenced to death; gone from the hold (no death was seen)', 'date': d['date'],
                'year': d['year'], 'tick': d['tick']}
    if death:
        return {'state': 'dead', 'words': 'Died before the sentence was done', 'date': when(death.get('year'), death.get('tick')),
                'year': death.get('year'), 'tick': death.get('tick')}
    if banished:
        b = banished[-1]
        return {'state': 'banishing', 'words': 'Death turned to banishment; not yet gone from the hold', 'date': b['date'],
                'year': b['year'], 'tick': b['tick']}
    if last.get('sentence') == 'watch':
        words = 'Watched, and judged again each season (%d hearing%s)' % (len(hearings), '' if len(hearings) == 1 else 's')
        if commuted:
            words = 'Death set aside on %s; watched since (%d hearings)' % (commuted[-1]['date'], len(hearings))
        return {'state': 'watched', 'words': words, 'date': last.get('date'), 'year': last.get('year'), 'tick': last.get('tick')}
    if last.get('sentence') in ('execute', 'exile'):
        return {'state': 'pending', 'words': 'Sentenced to %s; not yet carried out' % WORDS[last['sentence']],
                'date': last.get('date'), 'year': last.get('year'), 'tick': last.get('tick')}
    return {'state': 'unknown', 'words': 'Unknown', 'date': last.get('date')}


def first_of(hearings, sentence):
    return next((h['date'] for h in hearings if h.get('sentence') == sentence), '?')


def page(directory, style):
    """Dwarf Civilization Justice.html: the Moot's register."""
    from fortress_legends import STYLE, nav, public
    directory = Path(directory)
    cases = build(directory)
    fort = directory.name
    cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
    order = {'pending': 0, 'banishing': 1, 'watched': 2, 'banished': 3, 'executed': 4, 'gone': 5, 'dead': 6, 'unknown': 7}
    rows, cards = [], []
    for key, c in sorted(cases.items(), key=lambda kv: (order.get(kv[1]['outcome']['state'], 9), kv[1].get('name') or '')):
        name = c.get('name') or '?'
        who = ('<a href="%s/live-history.html#cast-%s">%s</a>' % (esc(fort), esc(key), esc(name)) if key in cast else esc(name))
        known = ('known to us as %s' % esc(c['shown'])) if c.get('shown') and c.get('shown') != name else ''
        sentences = []
        for h in c['hearings']:
            if not sentences or sentences[-1] != h['sentence']:
                sentences.append(h['sentence'])
        o = c['outcome']
        rows.append('<tr><td><a href="#case-%s">%s</a><br><span class="sub">%s</span></td><td>%s</td><td>%s</td><td>%s</td>'
                    '<td><b>%s</b><br><span class="sub">%s</span></td></tr>' % (
                        esc(key), esc(name), known, esc(c.get('found_out_as') or ''), esc((c['hearings'] or [{}])[0].get('date') or ''),
                        esc(' → '.join(WORDS.get(s, s) for s in sentences)), esc(o['words']), esc(o.get('date') or '')))
        hearings = ''.join('<li><span class="sub">%s</span> %s, %s. %s</li>' % (
            esc(h['date']), esc(h.get('severity') or ''), esc(WORDS.get(h.get('sentence'), h.get('sentence'))), esc(h.get('reason') or ''))
            for h in c['hearings'])
        cards.append('<section class="war case" id="case-%s"><h3>%s</h3><p class="sub">%s%s%s</p><p><b>%s</b>%s</p>'
                     '<details><summary>The hearings (%d)</summary><ul>%s</ul></details></section>' % (
                         esc(key), who, esc(c.get('found_out_as') or ''), (', ' + known) if known else '',
                         (', found out on %s' % esc(c['found_out'])) if c.get('found_out') else '',
                         esc(o['words']), (', %s.' % esc(o['date'])) if o.get('date') else '.', len(c['hearings']), hearings))
    body = ('<section id="register"><h2>The register (%d)</h2><p>Everyone the Moot has judged: who they were, what they were '
            'found out to be, their sentences in turn, and whether and when the sentence was carried out. Open cases first.</p>'
            '<div style="overflow-x:auto"><table class="register"><tr><th>Judged</th><th>Found out as</th><th>First judged</th>'
            '<th>Sentences</th><th>What was done</th></tr>%s</table></div></section><section id="cases"><h2>The cases</h2>%s</section>') % (
        len(cases), ''.join(rows), ''.join(cards))
    extra = ('.register{border-collapse:collapse;width:100%;font-size:.9rem}.register th,.register td{border-bottom:1px solid var(--line);'
             'padding:.35rem .5rem;text-align:left;vertical-align:top}.case h3{margin:.2rem 0}')
    text = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DF Chronicles: justice</title><style>%s</style></head><body><main class="lore"><header><h1>DF Chronicles: justice</h1>'
            '<p>The Moot\'s register: who was sentenced, to what, and if and when it was done.</p>%s</header>%s'
            '<footer><p class="sub">Written by fortress_register.py from the Moot\'s own records.</p></footer></main></body></html>') % (
        style + STYLE + extra, nav(JUSTICE_PAGE), body)
    return public(text)


def facts(directory, limit=8):
    """For the writers: open sentences, and sentences done lately (the newest first)."""
    data = (read_json(Path(directory) / 'sentences.json', {}) or {}).get('cases') or {}
    open_, done = [], []
    for c in data.values():
        o = c.get('outcome') or {}
        row = {'who': c.get('name'), 'known_to_us_as': c.get('shown'), 'found_out_as': c.get('found_out_as'),
               'sentence_now': WORDS.get((c.get('hearings') or [{}])[-1].get('sentence')), 'what_was_done': o.get('words'),
               'when': o.get('date')}
        (open_ if o.get('state') in ('pending', 'banishing', 'watched') else done).append((o.get('year') or 0, o.get('tick') or 0, row))
    return {'open_cases': [r for *_, r in sorted(open_, key=lambda r: r[:2], reverse=True)[:limit]],
            'sentences_carried_out': [r for *_, r in sorted(done, key=lambda r: r[:2], reverse=True)[:limit]]}
