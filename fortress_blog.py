"""Write the Dwarf Civilization blog: one local HTML page about every fortress.

The page gathers what the harness already records: fortresses watched
(world-history.json), lessons (lessons.json), post-mortems, the overseer's
diary, the ladder, and the changes made to the harness (harness-log.json).
It is regenerated while the overseer runs and by Open Blog.cmd.
"""
import html
import json
from pathlib import Path
import time

from fortress_ai import ROOT

PAGE = ROOT / 'Dwarf Civilization Blog.html'
STATE_DIRS = ('play-progress', 'season-test-progress', 'season-test-automation-progress', 'city-autonomy-progress')

STYLE = '''
:root{--bg:#f6f1e7;--card:#fffdf8;--ink:#2b2622;--muted:#6f655c;--line:#e4dccd;--accent:#8a4b1f;--good:#2f6b3a;--bad:#9b2d20;
--story:#fff6e6;--story-edge:#c9873e;--diag:#edf2f7;--diag-edge:#4f7396;--diag-ink:#2b3a48}
@media (prefers-color-scheme:dark){:root{--bg:#1b1916;--card:#24211d;--ink:#ece6dc;--muted:#a79d90;--line:#3a352f;--accent:#e09a5b;--good:#7fbf8a;--bad:#e5806f;
--story:#2b241b;--story-edge:#d39a55;--diag:#1e2630;--diag-edge:#7fa6cc;--diag-ink:#d6e2ee}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Georgia,"Iowan Old Style",serif}
main{max-width:780px;margin:0 auto;padding:32px 16px 64px}
header h1{font-size:34px;margin:0 0 4px}header p{color:var(--muted);margin:0 0 20px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font:13px system-ui,sans-serif;color:var(--muted);margin:0 0 8px}
.legend span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.legend .s::before{background:var(--story-edge)}.legend .d::before{background:var(--diag-edge)}
h2{font-size:22px;margin:40px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin:0 0 14px}
article h3{margin:0 0 4px;font-size:19px}.meta{color:var(--muted);font-size:14px;margin:0 0 8px;font-family:system-ui,sans-serif}
.story,.diag{width:88%}
.story{margin-right:auto;background:var(--story);border-left:4px solid var(--story-edge)}
.diag{margin-left:auto;background:var(--diag);border-right:4px solid var(--diag-edge);color:var(--diag-ink);font-family:system-ui,sans-serif;font-size:15px}
.diag h3{font-family:system-ui,sans-serif;font-size:16px}
.kind{font:600 11px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.06em;margin-right:6px}
.story .kind{color:var(--story-edge)}.diag .kind{color:var(--diag-edge)}
.fort{border-top:3px solid var(--accent);background:var(--card)}
details.changes{width:88%;margin:0 0 14px auto;background:var(--diag);border:1px solid var(--line);border-right:4px solid var(--diag-edge);border-radius:10px;padding:10px 16px;font:15px system-ui,sans-serif;color:var(--diag-ink)}
details.changes summary{cursor:pointer;font-weight:600}
.story details summary{cursor:pointer;font-weight:600}
details.changes li{margin:6px 0}
dl{margin:0}dt{font:600 12px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.04em;color:var(--accent);margin-top:10px}dd{margin:2px 0 0}
.diag dt{color:var(--diag-edge)}
ul{margin:6px 0 0;padding-left:20px}.tag{display:inline-block;font:600 12px system-ui,sans-serif;padding:2px 8px;border-radius:99px;border:1px solid var(--line);margin:0 6px 4px 0}
.fallen{color:var(--bad)}.alive{color:var(--good)}.diary{white-space:pre-wrap}
footer{color:var(--muted);font:13px system-ui,sans-serif;margin-top:40px}
@media (max-width:520px){.story,.diag,details.changes{width:94%}}
'''


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def stamp(when):
    """Real-world time of a post, e.g. 'Sun 6 Dec 2026, 16:45'; '' when unknown."""
    if not when:
        return ''
    t = time.localtime(when)
    return '%s %d %s, %02d:%02d' % (time.strftime('%a', t), t.tm_mday, time.strftime('%b %Y', t), t.tm_hour, t.tm_min)


def written(when):
    return ' · <span title="written">%s</span>' % esc(stamp(when)) if when else ''


def history_times(directories):
    """When each diary entry was written, for entries from before they carried a timestamp."""
    found = {}
    for directory in directories:
        path = directory / 'history.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            if '"diary_entry"' not in line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            found.setdefault((directory.name, event.get('date')), event.get('time'))
    return found


def esc(value):
    return html.escape(str(value if value is not None else ''))


def status_card(directory):
    progress = read_json(directory / 'progress.json', {})
    autonomy = progress.get('autonomy', {})
    observation = autonomy.get('observation') or {}
    if not observation:
        return ''
    ladder = autonomy.get('ladder', {})
    from fortress_ladder import RUNGS
    rungs = ''.join('<span class="tag">%s %s</span>' % ('&#10003;' if name in ladder.get('passed', {}) else '&#9675;', esc(text))
                    for name, text in RUNGS)
    supplies = observation.get('supplies') or {}
    strategy = (autonomy.get('planner') or {}).get('strategy') or {}
    name = (read_json(directory / 'saga.json', {}).get('fort_name') or {})
    title = name.get('english') or name.get('native') or observation.get('save')
    return ('<article><h3>Now: %s</h3><p class="meta">Year %s · tick %s · state folder %s · updated ' + esc(stamp((directory / 'progress.json').stat().st_mtime)) + '</p>'
            '<p>%s citizens · %s drinks · strategist focus: <b>%s</b>%s</p><p>%s</p></article>') % (
        esc(title), esc(observation.get('year')), esc(observation.get('tick')), esc(directory.name),
        esc(observation.get('citizens')), esc(supplies.get('DRINK', 0)), esc(strategy.get('focus', 'not chosen yet')),
        ' (' + esc(strategy.get('reason')) + ')' if strategy.get('reason') else '', rungs)


def fort_title(fort):
    name = fort.get('name') or {}
    return name.get('english') or name.get('native') or fort.get('save') or 'Unnamed fortress'


def saga_title(directory):
    name = read_json(directory / 'saga.json', {}).get('fort_name') or {}
    return name.get('english') or name.get('native')


def matches(label, title):
    """A harness-log entry belongs to a fort when its label starts with the fort's first word."""
    words = [w for w in (title or '').lower().split() if len(w) > 3 and w not in ('the', 'of', 'and')]
    return bool(words) and str(label or '').lower().startswith(words[0])


def diary_entries(directories, title):
    seen, entries = set(), []
    for directory in directories:
        if saga_title(directory) != title:
            continue
        path = directory / 'diary.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            key = (entry.get('year'), entry.get('tick'), entry.get('text'))
            if key not in seen:
                seen.add(key)
                entry.setdefault('written_at', TIMES.get((directory.name, entry.get('date'))))
                entries.append(entry)
    entries.sort(key=lambda e: (e.get('year', 0), e.get('tick', 0)))
    return entries


def postmortem_cards(directories, title):
    cards = []
    for directory in directories:
        if saga_title(directory) != title:
            continue
        for path in sorted((directory / 'post-mortems').glob('*.md')):
            lines = path.read_text(encoding='utf-8').splitlines()
            heading = lines[0].lstrip('# ') if lines else path.stem
            body = []
            for line in lines[1:]:
                if line.startswith('## '):
                    body.append('<dt>%s</dt>' % esc(line[3:]))
                elif line.startswith('- '):
                    body.append('<dd>&bull; %s</dd>' % esc(line[2:]))
                elif line.strip():
                    body.append('<dd>%s</dd>' % esc(line))
            cards.append('<article class="diag"><h3><span class="kind">Post-mortem</span>%s</h3><p class="meta">%s</p><dl>%s</dl></article>' % (
                esc(heading), esc(stamp(path.stat().st_mtime)), ''.join(body)))
    return cards


def fort_directories(directories, title):
    return [d for d in directories if saga_title(d) == title]


def chronicle_cards(directories, title):
    """Annual chronicles: long stories, folded so the timeline stays readable."""
    seen, cards = set(), []
    for directory in fort_directories(directories, title):
        for path in sorted((directory / 'chronicles').glob('year-*.txt')):
            if path.name in seen:
                continue
            seen.add(path.name)
            text = path.read_text(encoding='utf-8').strip()
            heading = text.splitlines()[0].strip('#* ') if text else path.stem
            cards.append('<article class="story"><details><summary><span class="kind">Chronicle</span>%s '
                         '<span class="meta">(%s · %s)</span></summary><p class="diary">%s</p></details></article>' % (
                             esc(heading), esc(path.stem.replace('-', ' ')), esc(stamp(path.stat().st_mtime)), esc(text)))
    return cards


def checkup_cards(directories, title):
    cards = []
    for directory in fort_directories(directories, title):
        path = directory / 'checks.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                check = json.loads(line)
            except ValueError:
                continue
            facts = ''.join('<li>%s: %s</li>' % (esc(k.replace('_', ' ')), esc(v)) for k, v in check.get('findings', {}).items())
            worry = '; '.join(check.get('worries') or []) or 'core, well and orders are moving'
            cards.append(((check.get('year', 0), check.get('tick', 0)),
                          '<article class="diag"><h3><span class="kind">Day %s check</span>%s</h3><p class="meta">%s</p><ul>%s</ul></article>' % (
                              esc(check.get('day')), esc(worry), esc(stamp(check.get('written_at'))), facts)))
    return cards


def diagnosis_card(entry):
    fields = ''.join('<dt>%s</dt><dd>%s</dd>' % (label, esc(entry[key]))
                     for key, label in (('went_wrong', 'What went wrong'), ('learned', 'What we learned'))
                     if entry.get(key))
    return '<article class="diag"><h3><span class="kind">Diagnosis</span>%s</h3><p class="meta">%s</p><dl>%s</dl></article>' % (
        esc(entry.get('title')), esc(when_logged(entry)), fields)


def when_logged(entry):
    return '%s, %s' % (entry.get('date'), entry['time']) if entry.get('time') else str(entry.get('date') or '')


def changes_list(entries, heading):
    if not entries:
        return ''
    items = ''.join('<li><b>%s</b> <span class="meta">(%s)</span><br>%s</li>' % (
        esc(e.get('title')), esc(when_logged(e)), esc(e.get('tweak') or e.get('learned') or '')) for e in entries)
    return '<details class="changes"><summary>%s (%d)</summary><ul>%s</ul></details>' % (esc(heading), len(entries), items)


def timeline(history, log, directories):
    """Every fortress, newest first: the changes made before it, then its story
    (left, warm) interleaved with diagnostics (right, cool)."""
    forts = list(history.get('fortresses', {}).values())
    known = {fort_title(f) for f in forts}
    for directory in directories:  # A fort with a diary but no history record yet.
        name = read_json(directory / 'saga.json', {}).get('fort_name') or {}
        title = saga_title(directory)
        if title and title not in known:
            known.add(title)
            forts.append({'name': name, 'first_year': None})
    forts.sort(key=lambda f: (f.get('first_year') or 0, f.get('site') or 0))
    titles = [fort_title(f) for f in forts]
    # Walk the log in order: an entry made during fort i is diagnosed there, and
    # its change ships with fort i+1. Entries for no fort ship with the next one.
    during = {i: [] for i in range(len(forts))}
    before = {i: [] for i in range(len(forts) + 1)}
    current = -1
    for entry in log.get('entries', []):
        index = next((i for i, t in enumerate(titles) if matches(entry.get('fort'), t)), None)
        if index is None:
            before[current + 1].append(entry)
            continue
        current = max(current, index)
        during[index].append(entry)
        before[index + 1].append(entry)
    sections = []
    if (not forts or forts[-1].get('fallen')) and before[len(forts)]:
        sections.append('<article class="fort"><h3>The next fortress</h3><p class="meta">Not founded yet</p>'
                        '<p>These changes will be in place when it starts.</p></article>' +
                        changes_list(before[len(forts)], 'Changes waiting for the next fortress'))
    for i in reversed(range(len(forts))):
        fort, title = forts[i], titles[i]
        status = '<span class="fallen">Fallen</span>' if fort.get('fallen') else '<span class="alive">Standing</span>'
        epitaph = '<p>%s</p>' % esc(fort['epitaph']) if fort.get('epitaph') else ''
        head = ('<article class="fort"><h3>%s</h3><p class="meta">%s · world %s · years %s to %s</p>'
                '<p>%s citizens now, %s at most, %s deaths recorded.</p>%s</article>') % (
            esc(title), status, esc(fort.get('world')), esc(fort.get('first_year')), esc(fort.get('last_year')),
            esc(fort.get('citizens')), esc(fort.get('peak_citizens')), esc(fort.get('deaths')), epitaph)
        # Diary entries and day checks share the game clock, so they interleave.
        stream = [((e.get('year', 0), e.get('tick', 0)),
                   '<article class="story"><p class="meta"><span class="kind">%s</span>%s%s</p><p class="diary">%s</p></article>' % (
                       'Dispatch' if e.get('kind') == 'dispatch' else 'Diary', esc(e.get('date')), written(e.get('written_at')),
                       esc(e.get('text'))))
                  for e in diary_entries(directories, title)] + checkup_cards(directories, title)
        story = ''.join(card for _, card in sorted(stream, key=lambda pair: pair[0]))
        story += ''.join(chronicle_cards(directories, title))
        diag = ''.join(postmortem_cards(directories, title)) + ''.join(diagnosis_card(e) for e in during[i])
        sections.append(head + changes_list(before[i], 'Changes to the overseer before this fortress') +
                        (story or '<article class="story"><p>No diary was kept.</p></article>') + diag)
    return ''.join(sections) or '<p>No fortress has been watched with story tracking yet.</p>'


TIMES = {}


def render():
    found = {p.parent for p in ROOT.glob('*-progress/saga.json')} | {ROOT / n for n in STATE_DIRS if (ROOT / n).is_dir()}
    directories = sorted(found, key=lambda d: (d / 'progress.json').stat().st_mtime if (d / 'progress.json').exists() else 0,
                         reverse=True)
    TIMES.clear()
    TIMES.update(history_times(directories))
    lessons = read_json(ROOT / 'lessons.json', {'lessons': []}).get('lessons', [])
    lesson_items = ''.join('<li>%s <span class="meta">(%s, year %s)</span></li>' % (
        esc(l.get('text')), esc(l.get('fortress')), esc(l.get('year'))) for l in reversed(lessons))
    body = '''<main><header><h1>Dwarf Civilization</h1>
<p>The log of a local AI learning to run dwarf fortresses: what happened, what went wrong, and what changed.</p>
<div class="legend"><span class="s">The overseer's diary and dispatches</span><span class="d">Diagnostics and changes to the code</span></div></header>
<h2>Right now</h2>%s
<h2>Fortresses</h2>%s
<h2>Lessons the overseer carries forward</h2>%s
<footer>Written %s by fortress_blog.py. Regenerated while the overseer runs; Open Blog.cmd refreshes it.</footer></main>''' % (
        ''.join(status_card(d) for d in directories[:1]) or '<p>No run is recorded yet.</p>',
        timeline(read_json(ROOT / 'world-history.json', {}), read_json(ROOT / 'harness-log.json', {'entries': []}), directories),
        '<ul>%s</ul>' % lesson_items if lesson_items else '<p>No lessons yet.</p>',
        time.strftime('%Y-%m-%d %H:%M'))
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Dwarf Civilization Blog</title><style>%s</style></head><body>%s</body></html>') % (STYLE, body)
    temp = PAGE.with_suffix('.tmp')
    temp.write_text(page, encoding='utf-8')
    temp.replace(PAGE)
    return PAGE


if __name__ == '__main__':
    print(render())
