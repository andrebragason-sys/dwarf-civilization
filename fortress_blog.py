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
:root{--bg:#f6f1e7;--card:#fffdf8;--ink:#2b2622;--muted:#6f655c;--line:#e4dccd;--accent:#8a4b1f;--good:#2f6b3a;--bad:#9b2d20}
@media (prefers-color-scheme:dark){:root{--bg:#1b1916;--card:#24211d;--ink:#ece6dc;--muted:#a79d90;--line:#3a352f;--accent:#e09a5b;--good:#7fbf8a;--bad:#e5806f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Georgia,"Iowan Old Style",serif}
main{max-width:760px;margin:0 auto;padding:32px 16px 64px}
header h1{font-size:34px;margin:0 0 4px}header p{color:var(--muted);margin:0 0 28px}
h2{font-size:22px;margin:40px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:0 0 16px}
article h3{margin:0 0 4px;font-size:19px}.meta{color:var(--muted);font-size:14px;margin:0 0 10px;font-family:system-ui,sans-serif}
dl{margin:0}dt{font:600 13px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.04em;color:var(--accent);margin-top:10px}dd{margin:2px 0 0}
ul{margin:6px 0 0;padding-left:20px}.tag{display:inline-block;font:600 12px system-ui,sans-serif;padding:2px 8px;border-radius:99px;border:1px solid var(--line);margin-right:6px}
.fallen{color:var(--bad)}.alive{color:var(--good)}.diary{font-style:italic;white-space:pre-wrap}
table{width:100%;border-collapse:collapse;font:15px system-ui,sans-serif}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-weight:600}
footer{color:var(--muted);font:13px system-ui,sans-serif;margin-top:40px}
'''


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def esc(value):
    return html.escape(str(value if value is not None else ''))


def fort_cards(history):
    cards = []
    forts = sorted(history.get('fortresses', {}).values(), key=lambda f: (f.get('first_year') or 0), reverse=True)
    for fort in forts:
        name = fort.get('name') or {}
        title = name.get('english') or name.get('native') or fort.get('save') or 'Unnamed fortress'
        status = '<span class="fallen">Fallen</span>' if fort.get('fallen') else '<span class="alive">Standing</span>'
        epitaph = '<p>%s</p>' % esc(fort['epitaph']) if fort.get('epitaph') else ''
        cards.append('<article><h3>%s</h3><p class="meta">%s · world %s · years %s to %s</p>'
                     '<p>%s citizens now, %s at most, %s deaths recorded.</p>%s</article>' % (
                         esc(title), status, esc(fort.get('world')), esc(fort.get('first_year')),
                         esc(fort.get('last_year')), esc(fort.get('citizens')), esc(fort.get('peak_citizens')),
                         esc(fort.get('deaths')), epitaph))
    return ''.join(cards) or '<p>No fortress has been watched with story tracking yet.</p>'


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
    return ('<article><h3>Now: %s</h3><p class="meta">Year %s · tick %s · state folder %s</p>'
            '<p>%s citizens · %s drinks · strategist focus: <b>%s</b>%s</p><p>%s</p></article>') % (
        esc(title), esc(observation.get('year')), esc(observation.get('tick')), esc(directory.name),
        esc(observation.get('citizens')), esc(supplies.get('DRINK', 0)), esc(strategy.get('focus', 'not chosen yet')),
        ' (' + esc(strategy.get('reason')) + ')' if strategy.get('reason') else '', rungs)


def diary_section(directories):
    entries = []
    for directory in directories:
        path = directory / 'diary.jsonl'
        if path.exists():
            for line in path.read_text(encoding='utf-8').splitlines()[-6:]:
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    pass
    entries.sort(key=lambda e: (e.get('year', 0), e.get('tick', 0)), reverse=True)
    return ''.join('<article><p class="meta">%s · %s</p><p class="diary">%s</p></article>' % (
        esc(e.get('date')), 'Dispatch' if e.get('kind') == 'dispatch' else 'Diary', esc(e.get('text')))
        for e in entries[:6]) or '<p>The overseer has not written yet.</p>'


def postmortems(directories):
    cards = []
    for directory in directories:
        for path in sorted((directory / 'post-mortems').glob('*.md'), reverse=True)[:6]:
            lines = path.read_text(encoding='utf-8').splitlines()
            title = lines[0].lstrip('# ') if lines else path.stem
            body = []
            for line in lines[1:]:
                if line.startswith('## '):
                    body.append('<dt>%s</dt>' % esc(line[3:]))
                elif line.startswith('- '):
                    body.append('<dd>&bull; %s</dd>' % esc(line[2:]))
                elif line.strip():
                    body.append('<dd>%s</dd>' % esc(line))
            cards.append('<article><h3>%s</h3><p class="meta">%s</p><dl>%s</dl></article>' % (
                esc(title), esc(directory.name), ''.join(body)))
    return ''.join(cards) or '<p>No post-mortem yet: nobody has died since story tracking began.</p>'


def harness_posts(log):
    posts = []
    entries = list(enumerate(log.get('entries', [])))
    for _, entry in sorted(entries, key=lambda pair: (pair[1].get('date', ''), pair[0]), reverse=True):
        fields = ''.join('<dt>%s</dt><dd>%s</dd>' % (label, esc(entry[key]))
                         for key, label in (('went_wrong', 'What went wrong'), ('learned', 'What we learned'),
                                            ('tweak', 'What changed'))
                         if entry.get(key))
        posts.append('<article><h3>%s</h3><p class="meta">%s · %s</p><dl>%s</dl></article>' % (
            esc(entry.get('title')), esc(entry.get('date')), esc(entry.get('fort', '')), fields))
    return ''.join(posts)


def render():
    found = {p.parent for p in ROOT.glob('*-progress/saga.json')} | {ROOT / n for n in STATE_DIRS if (ROOT / n).is_dir()}
    directories = sorted(found, key=lambda d: (d / 'progress.json').stat().st_mtime if (d / 'progress.json').exists() else 0,
                         reverse=True)
    lessons = read_json(ROOT / 'lessons.json', {'lessons': []}).get('lessons', [])
    lesson_items = ''.join('<li>%s <span class="meta">(%s, year %s)</span></li>' % (
        esc(l.get('text')), esc(l.get('fortress')), esc(l.get('year'))) for l in reversed(lessons))
    body = '''<main><header><h1>Dwarf Civilization</h1>
<p>The log of a local AI learning to run dwarf fortresses: what happened, what went wrong, and what changed.</p></header>
<h2>Right now</h2>%s
<h2>From the overseer's diary</h2>%s
<h2>Lessons the overseer carries forward</h2>%s
<h2>Post-mortems</h2>%s
<h2>Fortresses</h2>%s
<h2>Changes to the overseer</h2>%s
<footer>Written %s by fortress_blog.py. Regenerated while the overseer runs; Open Blog.cmd refreshes it.</footer></main>''' % (
        ''.join(status_card(d) for d in directories[:1]) or '<p>No run is recorded yet.</p>',
        diary_section(directories),
        '<ul>%s</ul>' % lesson_items if lesson_items else '<p>No lessons yet.</p>',
        postmortems(directories),
        fort_cards(read_json(ROOT / 'world-history.json', {})),
        harness_posts(read_json(ROOT / 'harness-log.json', {'entries': []})),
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
