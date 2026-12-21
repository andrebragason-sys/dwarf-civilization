"""Write the Dwarf Civilization blog: one local HTML page about every fortress.

The page gathers what the harness already records: fortresses watched
(world-history.json), lessons (lessons.json), post-mortems, the overseer's
diary, the ladder, and the changes made to the harness (harness-log.json).
It is regenerated while the overseer runs and by Open Blog.cmd.
"""
import re
from fortress_readable import plain
import html
import json
import sys
from pathlib import Path
import time

from fortress_ai import ROOT

SITE = ROOT / 'site'  # The pages build here (clean-up phase 2, 2026-12-20); the syncer publishes this folder.
PAGE = SITE / 'Dwarf Civilization Blog.html'
STATE_DIRS = ('play-progress', 'season-test-progress', 'season-test-automation-progress', 'city-autonomy-progress')

STYLE = '''
a{color:var(--accent);text-underline-offset:2px}
:root{--bg:#f6f1e7;--card:#fffdf8;--ink:#2b2622;--muted:#6f655c;--line:#e4dccd;--accent:#8a4b1f;--good:#2f6b3a;--bad:#9b2d20;
--story:#fff6e6;--story-edge:#c9873e;--diag:#edf2f7;--diag-edge:#4f7396;--diag-ink:#2b3a48}
@media (prefers-color-scheme:dark){:root{--bg:#1b1916;--card:#24211d;--ink:#ece6dc;--muted:#a79d90;--line:#3a352f;--accent:#e09a5b;--good:#7fbf8a;--bad:#e5806f;
--story:#2b241b;--story-edge:#d39a55;--diag:#1e2630;--diag-edge:#7fa6cc;--diag-ink:#d6e2ee}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Georgia,"Iowan Old Style",serif}
main{max-width:780px;margin:0 auto;padding:32px 16px 64px}
header h1{font-size:34px;margin:0 0 4px}header p{color:var(--muted);margin:0 0 20px}
header .about{margin:0 0 20px;max-width:880px}header .about p{margin:0 0 6px;line-height:1.5}header .about b{color:var(--ink,inherit)}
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
.story h4{margin:.3em 0 .2em;font-size:1.05em}
details.plan{margin-top:.6em}details.plan summary{cursor:pointer}
.bar{height:8px;border-radius:4px;background:rgba(127,127,127,.25);margin:.5em 0;overflow:hidden}
.bar span{display:block;height:100%;background:var(--story-edge)}
ol.steps{list-style:none;padding-left:0;margin:.4em 0}ol.steps>li{margin:.25em 0}
ol.steps .mark{display:inline-block;width:1.2em;text-align:center}
li.step.done b{color:var(--story-edge)}li.step.not-built-yet,li.step.not-started{opacity:.6}
ul.checks{list-style:none;margin:.1em 0 .3em 1.6em;padding:0;font-size:.92em}
ul.checks li.yes{color:var(--story-edge)}ul.checks li.gap{opacity:.7}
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
    supplies = observation.get('supplies') or {}
    skills = autonomy.get('skills') or {}
    priorities = skills.get('priorities') or {}
    from fortress_priorities import STEPS as GOALS
    goal = GOALS.get(priorities.get('goal'), 'none: every step of the season plan is done')
    reason = (priorities.get('plan') or {}).get('reason')
    squad = (skills.get('defence') or {}).get('squad') or {}
    name = (read_json(directory / 'saga.json', {}).get('fort_name') or {})
    title = name.get('english') or name.get('native') or observation.get('save')
    tick = observation.get('tick') or 0
    season = SEASON_NAMES[min(3, tick // 100800)]
    stalls = sorted((autonomy.get('watchdog') or {}).get('stalls') or {})
    watch = ('<p class="meta">Watchdog: %d open %s.</p>' % (len(stalls), 'stall' if len(stalls) == 1 else 'stalls')) if stalls \
        else '<p class="meta">Watchdog: nothing is stuck.</p>'
    return ('<article><h3>Now: %s</h3><p class="meta">%s of year %s · updated %s</p>'
            '<p>%s dwarves · %s drinks in store · %s in the squad</p>'
            '<p>Current goal: <b>%s</b>%s</p>%s%s</article>') % (
        esc(title), esc(season), esc(observation.get('year')), esc(stamp((directory / 'progress.json').stat().st_mtime)),
        esc(observation.get('citizens')), esc(supplies.get('DRINK', 0)), esc(squad.get('members', 0)),
        esc(goal), (' <span class="meta">(%s)</span>' % esc(plain(reason))) if reason and reason != 'default' else '',
        watch, plan_card(autonomy, directory))


MARKS = {'done': '&#10003;', 'under way': '&#9680;', 'not started': '&#9675;', 'not built yet': '&#183;'}


def plan_card(autonomy, directory):
    """The 22 steps to a civilization, scored from recorded game facts."""
    from fortress_plan import progress, summary
    rows = progress(autonomy, directory)
    total = summary(rows)
    width = 100.0 * total['checks_done'] / max(1, sum(len(r['checks']) for r in rows) or 1)
    items = []
    for n, row in enumerate(rows, 1):
        checks = ''.join('<li class="%s">%s %s</li>' % (
            'yes' if value is True else 'no' if value is False else 'gap',
            '&#10003;' if value is True else '&#9675;' if value is False else '&#183;',
            esc(label) + ('' if value is not None else ' <span class="meta">(no rule for this yet)</span>'))
            for label, value in row['checks'])
        items.append('<li class="step %s"><span class="mark">%s</span> <b>%d. %s</b> <span class="meta">%s</span>%s</li>' % (
            row['state'].replace(' ', '-'), MARKS[row['state']], n, esc(row['title']),
            esc(row['state'] + (' \u00b7 ' + row['count'] if row.get('count') else '')),
            '<ul class="checks">%s</ul>' % checks if checks else ''))
    return ('<details class="plan" open><summary>The road to a civilization: <b>%d of %d steps done</b>, %d under way</summary>'
            '<div class="bar"><span style="width:%.0f%%"></span></div><ol class="steps">%s</ol>'
            '<p class="meta">Scored only from what the overseer has seen in the game. '
            'A dot marks something the overseer cannot build or measure yet.</p></details>') % (
        total['done'], total['total'], total['under_way'], width, ''.join(items))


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


LEADERS = {}


def byline(entry):
    """Every diary page starts with who wrote it (owner, 2026-12-08): the dwarf for a page
    from a dwarf; for the overseer's entries, dispatches and grave tidings, the hold's leader
    of that day (fortress_overseer: the expedition leader, then the mayor)."""
    author = entry.get('author')
    if entry.get('kind') != 'voice' and LEADERS.get(entry.get('_fort')):
        from fortress_overseer import writer_at
        keeper = writer_at(None, entry.get('year'), entry.get('tick'), LEADERS.get(entry.get('_fort')))
        if keeper and keeper.get('keeper') == 'council':  # The council keeps the diary (owner, 2026-12-10).
            return '<p class="byline">%s</p>' % esc('The council of the hold, in the bookkeeper\u2019s hand')
    if entry.get('kind') != 'voice' and (not author or author == 'The overseer'):
        leaders = LEADERS.get(entry.get('_fort'))
        if leaders:
            from fortress_overseer import writer_at
            leader = writer_at(None, entry.get('year'), entry.get('tick'), leaders)
            author = leader.get('label') if leader else author
    if not author:
        return '<p class="byline">The overseer</p>'
    name, _, role = str(author).partition(' the ')
    name = name.replace('`', '').replace("'", '').strip()  # A few early names came with stray quote marks.
    return '<p class="byline">%s</p>' % esc('%s, the %s' % (name, role) if role else name)


def diary_entries(directories, title):
    seen, entries = set(), []
    for directory in directories:
        if saga_title(directory) != title:
            continue
        path = directory / 'diary.jsonl'
        if not path.exists():
            continue
        try:  # The line of leaders, for the bylines (fortress_overseer).
            from fortress_overseer import load
            leaders = load(directory)
            if not leaders['leaders']:  # An older fort: its expedition leader kept the diary throughout.
                import re
                cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
                head = next((p for p in cast.values() if re.search(r'expedition leader|mayor|baron', str(p.get('profession') or ''), re.I)), None)
                if head:
                    leaders = {'leaders': [{'id': head.get('id'), 'label': '%s the %s' % (head.get('name'), str(head.get('profession')).lower()),
                                            'from': [0, 0], 'to': None}]}
            LEADERS[directory.name] = leaders
        except Exception:
            pass
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            key = (entry.get('year'), entry.get('tick'), entry.get('text'))
            if key not in seen:
                seen.add(key)
                entry.setdefault('written_at', TIMES.get((directory.name, entry.get('date'))))
                entry['_fort'] = directory.name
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


SEASON_NAMES = ['Spring', 'Summer', 'Autumn', 'Winter']


def chronicle_cards(directories, title):
    """Story chapters on the game clock: a short chapter as each season ends
    (shown open), and the long chronicle of the year at the new year (folded,
    so the timeline stays readable). Returns (game time, card) pairs."""
    seen, cards = set(), []
    for directory in fort_directories(directories, title):
        folder = directory / 'chronicles'
        for path in sorted(list(folder.glob('season-*.txt')) + list(folder.glob('year-*.txt'))):
            if path.name in seen:
                continue
            seen.add(path.name)
            text = plain(path.read_text(encoding='utf-8').strip())  # Older stories may hold code names.
            lines = text.splitlines()
            heading = re.sub(r'^title:\s*', '', lines[0].strip('#* '), flags=re.I).strip('#* ') if lines else path.stem
            body = '\n'.join(lines[1:]).strip() if len(lines) > 1 else text
            parts = path.stem.split('-')
            try:
                if parts[0] == 'season':
                    year, season = int(parts[1]), int(parts[2])
                    when = '%s of year %d' % (SEASON_NAMES[season], year)
                    cards.append(((year, (season + 1) * 100800 - 1),
                                  '<article class="story"><p class="meta"><span class="kind">Chapter</span>%s · %s</p>'
                                  '<h4>%s</h4><p class="diary">%s</p></article>' % (
                                      esc(when), esc(stamp(path.stat().st_mtime)), esc(heading), esc(body))))
                    continue
                year = int(parts[1])
            except (IndexError, ValueError):
                continue
            cards.append(((year + 1, 0),
                          '<article class="story"><details open><summary class="yearly"><span class="kind">Chronicle of year %d</span>%s '
                          '<span class="meta">(%s)</span></summary><p class="diary">%s</p></details></article>' % (
                              year, esc(heading), esc(stamp(path.stat().st_mtime)), esc(body))))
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


def stall_cards(directories, title):
    """What the watchdog found stuck: nothing may stall silently."""
    cards = []
    for directory in fort_directories(directories, title):
        path = directory / 'stalls.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                stall = json.loads(line)
            except ValueError:
                continue
            remedy = '<p>%s</p>' % esc(stall['remedy']) if stall.get('remedy') else ''
            cards.append(((stall.get('year', 0), stall.get('tick', 0)),
                          '<article class="diag"><h3><span class="kind">Watchdog</span>%s</h3><p class="meta">%s</p>%s</article>' % (
                              esc(plain(stall.get('text'))), esc(stamp(stall.get('written_at'))), remedy)))
    return cards


def acceptance_cards(directories, title):
    """The yearly report card: did the fortress run that year by itself?"""
    cards = []
    for directory in fort_directories(directories, title):
        path = directory / 'acceptance.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                card = json.loads(line)
            except ValueError:
                continue
            verdict = 'ran by itself: passed' if card.get('passed') else 'did not pass'
            reasons = ''.join('<li>%s</li>' % esc(r) for r in card.get('reasons') or [])
            cards.append(((card.get('year', 0) + 1, 1),
                          '<article class="diag"><h3><span class="kind">Year %s report card</span>%s</h3><p class="meta">%s · %s to %s dwarves</p>%s</article>' % (
                              esc(card.get('year')), esc(verdict), esc(stamp(card.get('written_at'))),
                              esc(card.get('citizens_start')), esc(card.get('citizens_end')),
                              '<ul>%s</ul>' % reasons if reasons else '')))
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


def timeline(history, log, directories, part='all'):
    """Every fortress, newest first: the changes made before it, then its story
    (left, warm) interleaved with diagnostics (right, cool).
    part='front': only the newest fort (and the next one's waiting changes);
    part='archive': every older fort, for the "Older forts" page."""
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
    if part != 'archive' and (not forts or forts[-1].get('fallen')) and before[len(forts)]:
        sections.append('<article class="fort"><h3>The next fortress</h3><p class="meta">Not founded yet</p>'
                        '<p>These changes will be in place when it starts.</p></article>' +
                        changes_list(before[len(forts)], 'Changes waiting for the next fortress'))
    for i in reversed(range(len(forts))):
        if (part == 'front' and i != len(forts) - 1) or (part == 'archive' and i == len(forts) - 1):
            continue  # Older forts are archived on their own page.
        fort, title = forts[i], titles[i]
        status = '<span class="fallen">Fallen</span>' if fort.get('fallen') else '<span class="alive">Standing</span>'
        epitaph = '<p>%s</p>' % esc(fort['epitaph']) if fort.get('epitaph') else ''
        head = ('<article class="fort"><h3>%s</h3><p class="meta">%s · world %s · years %s to %s</p>'
                '<p>%s citizens now, %s at most, %s deaths recorded.</p>%s</article>') % (
            esc(title), status, esc(fort.get('world')), esc(fort.get('first_year')), esc(fort.get('last_year')),
            esc(fort.get('citizens')), esc(fort.get('peak_citizens')), esc(fort.get('deaths')), epitaph)
        # Diary entries and day checks share the game clock, so they interleave.
        stream = [((e.get('year', 0), e.get('tick', 0)),
                   # Grave tidings: a titan, a siege, the dead walking. A dark red header and a title of their own.
                   '<article class="story" data-grave="%s"><p class="meta"><span class="kind">%s</span>%s%s</p><h4>%s</h4>%s<p class="diary">%s</p></article>' % (
                       esc(e.get('grave') or 'grave'), esc(e.get('heading') or 'Grave tidings'), esc(e.get('date')),
                       written(e.get('written_at')), esc(e.get('title') or ''), byline(e), esc(plain(e.get('text'))))
                   if e.get('kind') == 'tidings' else
                   '<article class="story"><p class="meta"><span class="kind">%s</span>%s%s</p>%s<p class="diary">%s</p></article>' % (
                       'Dispatch' if e.get('kind') == 'dispatch' else
                       esc('A page from %s' % e.get('author')) if e.get('kind') == 'voice' else 'Diary', esc(e.get('date')), written(e.get('written_at')),
                       byline(e), esc(plain(e.get('text')))))
                  for e in diary_entries(directories, title)] + checkup_cards(directories, title) + \
            chronicle_cards(directories, title) + stall_cards(directories, title) + \
            acceptance_cards(directories, title)
        try:  # Each season's council, where it met in the story (fortress_goalpage, owner 2026-12-10).
            import fortress_goalpage
            for d in directories:
                if saga_title(d) == title:
                    stream += fortress_goalpage.council_cards(d)
        except Exception as exc:
            print('council cards skipped: %s' % exc)
        try:  # The harness's pictures of important moments, beside the story of that moment.
            from fortress_blog_extras import attach_pictures
            stream = attach_pictures(stream, [d for d in directories if saga_title(d) == title])
        except Exception as exc:
            print('pictures skipped: %s' % exc)
        cards = [card for _, card in sorted(stream, key=lambda pair: pair[0], reverse=True)]  # Newest first, like the forts.
        diag_cards = list(postmortem_cards(directories, title)) + [diagnosis_card(e) for e in during[i]]
        try:  # The story in front: runs of diagnostic cards fold into small expandables.
            from fortress_blog_extras import fold_notes
            story = fold_notes(cards)
            diag = fold_notes(diag_cards, 'post-mortem and diagnosis notes')
        except Exception as exc:
            print('notes not folded: %s' % exc)
            story, diag = ''.join(cards), ''.join(diag_cards)
        # Every harness change made while this fort stood, newest first (each is also a note in the story).
        sections.append(head + changes_list(list(reversed(during[i])), 'Changes to the overseer during this fortress') +
                        changes_list(before[i], 'Changes to the overseer before this fortress') +
                        (story or '<article class="story"><p>No diary was kept.</p></article>') + diag)
    return ''.join(sections) or '<p>No fortress has been watched with story tracking yet.</p>'


TIMES = {}


def months(page):
    """Month names in coloured bubbles, in the game calendar's season colours (fortress_live.with_months)."""
    try:
        from fortress_grave import public
        page = public(page)  # Fair play, masks, plain words (fortress_grave.public).
    except ImportError:
        pass
    try:
        from fortress_live import with_months
        return with_months(page)
    except Exception as exc:
        print('month bubbles skipped: %s' % exc)
        return page


def numbers_html(directories):
    try:  # Wealth, foes and their fates, crime and justice (fortress_numbers).
        import fortress_numbers
        return fortress_numbers.charts(directories) + fortress_numbers.people_charts(directories)
    except Exception as exc:
        print('numbers skipped: %s' % exc)
        return ''


# The site's page code: a process that renders the blog (the harness, every five minutes) reloads these first, so a
# change to the pages shows at once instead of waiting for that process's restart (owner, 2026-12-21).
PAGE_MODULES = ('fortress_almanac', 'fortress_stack', 'fortress_bonds', 'fortress_legends', 'fortress_register',
                'fortress_numbers', 'fortress_site', 'fortress_blog_extras', 'fortress_settings')


def reload_page_code():
    import importlib
    for name in PAGE_MODULES:
        module = sys.modules.get(name)
        if module is not None:
            try:
                importlib.reload(module)
            except Exception as exc:
                print('page code %s not reloaded: %s' % (name, exc))


def render():
    SITE.mkdir(exist_ok=True)
    reload_page_code()
    found = {p.parent for p in __import__('fortress_paths').glob2(ROOT, '*-progress/saga.json')} | {ROOT / 'forts' / n for n in STATE_DIRS if (ROOT / 'forts' / n).is_dir()}
    directories = sorted(found, key=lambda d: (d / 'progress.json').stat().st_mtime if (d / 'progress.json').exists() else 0,
                         reverse=True)
    TIMES.clear()
    TIMES.update(history_times(directories))
    lessons = [l for l in read_json(ROOT / 'lessons.json', {'lessons': []}).get('lessons', [])
               if l.get('status') in ('verified', 'corrected')]  # Checked lessons only (0.100.42).
    lesson_items = ''.join('<li>%s <span class="meta">(%s, year %s)</span></li>' % (
        esc(l.get('text')), esc(l.get('fortress')), esc(l.get('year'))) for l in reversed(lessons))
    # The live pages and comparison sections (fortress_live, fortress_blog_extras)
    # are optional: the blog still renders if they are missing or fail.
    extra = {'nav': '', 'now': '', 'cards': '', 'compare': '', 'lessons': None, 'style': ''}
    try:
        import fortress_blog_extras
        extra = fortress_blog_extras.sections(directories, saga_title, lessons)
    except Exception as exc:
        print('blog extras skipped: %s' % exc)
    if extra.get('lessons'):
        lesson_items = extra['lessons']
    # The story page holds the stories; the charts and the goals have pages of their own.
    charts_body = '''<main><header><h1>DF Chronicles: charts</h1>
<p>The hold in numbers: how the forts fared side by side, and how the overseer is doing.</p>
%s</header>
%s
<h2 id="compare">How the forts compare</h2>%s
<footer>Written %s by fortress_blog.py.</footer></main>''' % (
        extra.get('charts_nav') or '', numbers_html(directories), extra.get('compare') or '<p>Nothing to compare yet.</p>',
        time.strftime('%Y-%m-%d %H:%M'))
    try:  # The goals page, apart from the charts (owner, 2026-12-09).
        import fortress_goalpage as fortress_goals
        goals = fortress_goals.goals_page(directories, ''.join(status_card(d) for d in directories[:1]), extra.get('now'),
                                          extra.get('race'), extra.get('goals_nav') or '', STYLE + (extra.get('style') or ''),
                                          time.strftime('%Y-%m-%d %H:%M'))
        goals_path = SITE / 'Dwarf Civilization Goals.html'
        goals_temp = goals_path.with_suffix('.tmp')
        goals_temp.write_text(months(goals), encoding='utf-8')
        goals_temp.replace(goals_path)
    except Exception as exc:
        print('goals page skipped: %s' % exc)
    body = '''<main><header><h1>DF Chronicles</h1>
<div class="about"><p><b>The overseer:</b> a local Ollama model (qwen3:8b) that plays Dwarf Fortress through DFHack, deciding what to dig, brew, build and defend. Each season it sits with the hold&rsquo;s officers to make a plan and promises, which the bookkeeper judges when the season ends. In the story it speaks as the hold&rsquo;s leader, whoever holds that office, and knows only what the dwarves know.</p>
<p><b>The harness:</b> the scaffolding around it that reads the game, checks the overseer&rsquo;s orders and records everything. It is improved on a loop: it changes when the fort teaches it something, or when a human pokes it to improve. Ideally it gets good enough that no human input is needed.</p>
<p><b>The chronicler:</b> Claude, writing the diary, dispatches, epitaphs and the council&rsquo;s yearly minutes, kept to the facts of the game. What you read below happened.</p></div>
%s<div class="legend"><span class="s">The overseer's diary and dispatches</span><span class="d">Diagnostics and changes to the code</span></div></header>
%s
<h2 id="timeline">The story so far</h2>%s
<h2 id="lessons">Lessons the overseer carries forward</h2>%s
<footer>Written %s by fortress_blog.py. Regenerated while the overseer runs; Open Blog.cmd refreshes it.</footer></main>''' % (
        extra.get('nav') or '',
        ('<h2 id="forts">The fortress</h2>' + extra['cards']) if extra.get('cards') else '',
        timeline(read_json(ROOT / 'world-history.json', {}), read_json(ROOT / 'harness-log.json', {'entries': []}), directories, 'front'),
        '<ul>%s</ul>' % lesson_items if lesson_items else '<p>No lessons yet.</p>',
        time.strftime('%Y-%m-%d %H:%M'))
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DF Chronicles</title><style>%s</style></head><body>%s</body></html>') % (
        STYLE + (extra.get('style') or '') + (extra.get('notes_style') or ''), body)
    try:  # Keep the live pages current and their background syncer running.
        import fortress_live
        fortress_live.refresh(directories)
        fortress_live.ensure_syncer()
    except Exception as exc:
        print('live pages skipped: %s' % exc)
    try:  # A stable link and a share button on every entry (fortress_blog_extras.shareable).
        import fortress_blog_extras
        page = fortress_blog_extras.shareable(page)
    except Exception as exc:
        print('share buttons skipped: %s' % exc)
    try:  # Older forts are archived on their own page once a newer fort exists.
        archive_body = '''<main><header><h1>DF Chronicles: older forts</h1>
<p>The archive: every fortress before the one being played now, with its whole story.</p>
%s<div class="legend"><span class="s">The overseer's diary and dispatches</span><span class="d">Diagnostics and changes to the code</span></div></header>
<h2 id="forts">The older forts</h2>%s
<h2 id="timeline">Their stories</h2>%s
<footer>Written %s by fortress_blog.py.</footer></main>''' % (
            extra.get('archive_nav') or '', extra.get('archive_cards') or '',
            timeline(read_json(ROOT / 'world-history.json', {}), read_json(ROOT / 'harness-log.json', {'entries': []}),
                     directories, 'archive') or '<p>No older forts yet.</p>',
            time.strftime('%Y-%m-%d %H:%M'))
        archive = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                   '<meta name="viewport" content="width=device-width,initial-scale=1">'
                   '<title>DF Chronicles: older forts</title><style>%s</style></head><body>%s</body></html>') % (
            STYLE + (extra.get('style') or '') + (extra.get('notes_style') or ''), archive_body)
        try:
            import fortress_blog_extras
            archive = fortress_blog_extras.shareable(archive)
        except Exception as exc:
            print('archive share buttons skipped: %s' % exc)
        archive_path = SITE / 'Dwarf Civilization Older Forts.html'
        archive_temp = archive_path.with_suffix('.tmp')
        archive_temp.write_text(months(archive), encoding='utf-8')
        archive_temp.replace(archive_path)
    except Exception as exc:
        print('older forts page skipped: %s' % exc)
    try:  # The charts and goals page, written alongside the story page.
        charts = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                  '<meta name="viewport" content="width=device-width,initial-scale=1">'
                  '<title>DF Chronicles: charts</title><style>%s</style></head><body>%s</body></html>') % (
            STYLE + (extra.get('style') or ''), charts_body)
        charts_path = SITE / 'Dwarf Civilization Charts.html'
        charts_temp = charts_path.with_suffix('.tmp')
        charts_temp.write_text(months(charts), encoding='utf-8')
        charts_temp.replace(charts_path)
    except Exception as exc:
        print('charts page skipped: %s' % exc)
    articles = []
    try:  # Finding your way, each dwarf's stories, and the year in review (fortress_site.py).
        import fortress_site
        page = fortress_site.review_link(page)
        articles = fortress_site.story_index(page, 'Dwarf Civilization Blog.html')
        old = SITE / 'Dwarf Civilization Older Forts.html'
        if old.exists():
            older = old.read_text(encoding='utf-8')
            if 'fortress_site.py' not in older:
                older = fortress_site.navigation(older)
                old.write_text(older, encoding='utf-8')
            articles += fortress_site.story_index(older, 'Dwarf Civilization Older Forts.html')
        fortress_site.write_story_links(directories, articles)
        review = fortress_site.year_in_review(directories, articles, STYLE + (extra.get('style') or ''), saga_title)
        review_path = SITE / fortress_site.REVIEW_PAGE
        review_temp = review_path.with_suffix('.tmp')
        review_temp.write_text(months(review), encoding='utf-8')
        review_temp.replace(review_path)
    except Exception as exc:
        print('site extras skipped: %s' % exc)
    page = months(page)
    try:  # Year jumps, search, older years folded (fortress_site.navigation): after the stream layout exists.
        import fortress_site
        page = fortress_site.unmask_notes(fortress_site.navigation(page), ROOT)
    except Exception as exc:
        print('navigation skipped: %s' % exc)
    try:  # The world, the artifacts and the wars; names in the stories link to them (fortress_legends).
        import fortress_legends
        for path in fortress_legends.write_pages(SITE, directories, articles, STYLE + (extra.get('style') or '')):
            path.write_text(months(path.read_text(encoding='utf-8')), encoding='utf-8')
        try:  # Every fight from the game's combat reports (fortress_almanac, owner 2026-12-20).
            import fortress_almanac
            battles = fortress_almanac.write_battles(SITE, directories, STYLE + (extra.get('style') or ''))
            if battles:
                battles.write_text(months(battles.read_text(encoding='utf-8')), encoding='utf-8')
        except Exception as exc:
            print('battles page skipped: %s' % exc)
        page = fortress_legends.linkify(fortress_legends.add_nav(page), directories)
        import fortress_settings  # Chronicle only: no links to the pages the playing AI fills.
        page = fortress_settings.trim_ai(page)
        for name in ('Dwarf Civilization Charts.html', 'Dwarf Civilization Goals.html', 'Dwarf Civilization Older Forts.html', 'Dwarf Civilization Year in Review.html'):
            other = SITE / name
            if other.exists():
                text = other.read_text(encoding='utf-8')
                new = fortress_settings.trim_ai(fortress_legends.add_nav(text))
                if name == 'Dwarf Civilization Year in Review.html':
                    new = fortress_legends.linkify(new, directories)
                if name == 'Dwarf Civilization Charts.html':
                    try:  # The fort in 3D, one sprite per floor (fortress_stack, owner 2026-12-18).
                        import fortress_stack
                        current = (ROOT / 'autonomy-runtime' / 'current-fort.txt').read_text(encoding='utf-8').strip()
                        about = json.loads((ROOT / 'autonomy-runtime' / 'current-fort.json').read_text(encoding='utf-8'))
                        new = fortress_stack.inject(new, __import__('fortress_paths').fort_dir(current, ROOT), about.get('name'))
                    except Exception as exc:
                        print('fort in 3D skipped: %s' % exc)
                    try:  # Friends and grudges through the years (fortress_bonds, owner 2026-12-19).
                        import fortress_bonds
                        new = fortress_bonds.inject(new, __import__('fortress_paths').fort_dir(current, ROOT), about.get('name'))
                    except Exception as exc:
                        print('bonds through the years skipped: %s' % exc)
                    try:  # The hologram time-lapse in its own window (fortress_stack, owner 2026-12-20).
                        viewer = fortress_stack.write_viewer(SITE, __import__('fortress_paths').fort_dir(current, ROOT), about.get('name'),
                                                             STYLE + (extra.get('style') or ''))
                        if viewer:
                            viewer.write_text(months(viewer.read_text(encoding='utf-8')), encoding='utf-8')
                    except Exception as exc:
                        print('fort through time skipped: %s' % exc)
                    try:  # Longings, feelings, loves, larders, rooms, infirmary, fighters, migrants, footsteps,
                        import fortress_almanac  # days, families and weather (owner, 2026-12-20).
                        new = fortress_almanac.inject(new, __import__('fortress_paths').fort_dir(current, ROOT), about.get('name'))
                    except Exception as exc:
                        print('almanac skipped: %s' % exc)
                if new != text:
                    other.write_text(new, encoding='utf-8')
    except Exception as exc:
        print('legends pages skipped: %s' % exc)
    temp = PAGE.with_suffix('.tmp')
    temp.write_text(page, encoding='utf-8')
    temp.replace(PAGE)
    return PAGE


if __name__ == '__main__':
    print(render())
