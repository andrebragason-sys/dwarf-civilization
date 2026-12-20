"""Extra blog sections built from fortress_live's per-fort data:

  - what needs a look right now (stuck detector) and how Ollama is doing
  - fort cards, with fallen forts in a graveyard
  - a table and charts comparing every fort
  - where each lesson came from, and how the forts after it did

Everything here only reads files; a failure leaves the rest of the blog intact.
"""
import html
import time

import fortress_live
from fortress_live import read_json, ROOT

PALETTE = ['#2f7fb8', '#c0612b', '#5d8a3a', '#7b4fa3', '#b08a1e', '#3a8f8f', '#a33d5c']

STYLE = '''
.topnav{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 6px}
.topnav a{display:inline-block;padding:3px 12px;border:1px solid var(--line);border-radius:99px;font:600 13px/20px system-ui,sans-serif;color:var(--accent);background:var(--card);text-decoration:none}
.topnav a:hover{background:var(--accent);color:var(--card);border-color:var(--accent)}
.alert{border-radius:8px;padding:8px 14px;margin:0 0 8px;border-left:4px solid #b08a1e;background:var(--card);font:15px system-ui,sans-serif}
.alert.bad{border-left-color:var(--bad)}.alert b{font-size:11px;text-transform:uppercase;letter-spacing:.06em;margin-right:8px;color:#b08a1e}.alert.bad b{color:var(--bad)}
.health{font:14px system-ui,sans-serif;color:var(--muted);margin:0 0 14px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;margin:0 0 10px}
.fcard{background:var(--card);border:1px solid var(--line);border-top:4px solid var(--good);border-radius:10px;padding:12px 14px;font:14px/1.45 system-ui,sans-serif}
.fcard.dead{border-top-color:var(--bad);background:linear-gradient(var(--card),var(--bg))}
.fcard h3{font:700 19px Georgia,serif;margin:0}.fcard .nat{font:italic 14px Georgia,serif;color:var(--muted);margin:0 0 6px}
.fcard p{margin:4px 0}.fcard .cause{font:italic 14px Georgia,serif}
.fcard .links{margin-top:8px;display:flex;flex-wrap:wrap;gap:4px}
.fcard .links a{font:600 12px/20px system-ui,sans-serif;padding:0 8px;border:1px solid var(--line);border-radius:99px;text-decoration:none;color:var(--accent)}
.fcard .links a:hover{background:var(--accent);color:var(--card)}
h3.grave{font:700 17px Georgia,serif;margin:18px 0 8px;color:var(--muted)}
table.cmp{border-collapse:collapse;width:100%;font:12px system-ui,sans-serif;background:var(--card);border:1px solid var(--line)}
table.cmp th,table.cmp td{padding:6px 6px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
table.cmp th{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);background:var(--bg)}
table.cmp td.n{text-align:right;font-variant-numeric:tabular-nums}
.cmpwrap{overflow-x:auto;margin:0 0 14px}
.cchart{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:0 0 14px;font:13px system-ui,sans-serif}
.cchart svg{width:100%;height:auto;display:block}.cchart h4{margin:0 0 4px;font-size:14px}
.ckey{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted)}.ckey i{display:inline-block;width:14px;height:3px;margin-right:5px;vertical-align:middle}
.lesson .from{font:13px system-ui,sans-serif;color:var(--muted)}
h3.cmp-part{font:700 18px Georgia,serif;margin:22px 0 10px}h3.cmp-part .meta{font-weight:400}
.health a,.lesson a,.cmp a,p.meta a{color:var(--accent);font-weight:600}
'''


def esc(value):
    return html.escape(str(value if value is not None else ''))


def forts_by_title(directories, saga_title):
    """One summary per fortress: the state folder with the most history for that name."""
    best = {}
    for d in directories:
        title = saga_title(d)
        if not title or not (d / 'history.jsonl').exists():
            continue
        fort = fortress_live.Fort(d)
        s = fort.summary()
        s['title'] = title
        try:
            s['milestones'] = milestones(fort)
        except Exception as exc:
            print('milestones skipped for %s: %s' % (title, exc))
            s['milestones'] = {}
        if title not in best or len(fort.events) > best[title]['_events']:
            s['_events'] = len(fort.events)
            best[title] = s
    return sorted(best.values(), key=lambda s: (s.get('founded') or 0, s.get('first_event') or 0))


CHARTS_PAGE = 'Dwarf Civilization Charts.html'
GOALS_PAGE = 'Dwarf Civilization Goals.html'  # fortress_goalpage (owner, 2026-12-09: charts and goals apart)


def nav():
    """The story page's menu. Charts and goals live on their own page."""
    return ('<nav class="topnav"><a href="#forts">The fortress</a><a href="#timeline">The full story</a>'
            '<a href="#lessons">Lessons</a><a href="%s">Older forts</a><a href="%s">Goals</a><a href="%s">Charts</a>'
            '<a href="Dwarf Civilization Live.html">Live dashboard</a></nav>') % (ARCHIVE_PAGE, GOALS_PAGE, CHARTS_PAGE)


def archive_nav():
    return ('<nav class="topnav"><a href="Dwarf Civilization Blog.html">&larr; Back to the current fort</a>'
            '<a href="#forts">The older forts</a><a href="#timeline">Their stories</a>'
            '<a href="%s">Goals</a><a href="%s">Charts</a></nav>') % (GOALS_PAGE, CHARTS_PAGE)


def charts_nav():
    return ('<nav class="topnav"><a href="Dwarf Civilization Blog.html">&larr; Back to the story</a>'
            '<a href="#numbers">The hold in numbers</a><a href="#people">The people</a><a href="#compare">How the forts compare</a><a href="%s">Goals</a>'
            '<a href="Dwarf Civilization Live.html">Live dashboard</a></nav>') % GOALS_PAGE


def goals_nav():
    return ('<nav class="topnav"><a href="Dwarf Civilization Blog.html">&larr; Back to the story</a>'
            '<a href="#council">The council</a><a href="#now">Right now</a><a href="#promises">Promises</a><a href="#milestones">Milestones</a>'
            '<a href="%s">Charts</a><a href="Dwarf Civilization Live.html">Live dashboard</a></nav>') % CHARTS_PAGE


def now_extra(summaries):
    """Warnings and Ollama health for the fort being played (the most recently updated)."""
    live = [s for s in summaries if not s.get('fallen')]
    if not live:
        return ''
    s = max(live, key=lambda s: s.get('last_event') or 0)
    alerts = ''.join('<div class="alert %s"><b>%s</b>%s</div>' % (
        'bad' if w.get('level') == 'bad' else '', 'Needs attention' if w.get('level') == 'bad' else 'Stuck?', esc(w['text']))
        for w in s.get('stuck') or [])
    health = '<p class="health">Ollama in %s: %s decisions so far, %s timeouts logged%s. <a href="%s/live-history.html#calls">See every prompt and reply &rarr;</a></p>' % (
        esc(s['title']), s.get('decisions'), s.get('ollama_timeouts'),
        ', %s s per call on average' % s['ollama_avg'] if s.get('ollama_avg') else '', esc(s['folder']))
    return alerts + health


def card(s):
    link = lambda tab, text: '<a href="%s/live-history.html%s">%s</a>' % (esc(s['folder']), tab, text)
    years = 'year %s' % s['founded'] if s.get('founded') else ''
    if s.get('last_year') and s.get('last_year') != s.get('founded'):
        years += ' to %s' % s['last_year']
    if s.get('fallen'):
        body = '<p>Peak %s · %s dead%s</p><p class="cause">%s</p>' % (
            esc(s.get('peak')), esc(s.get('deaths')), ' · ' + esc(', '.join(s['causes'])) if s.get('causes') else '',
            esc((s.get('epitaph') or '').split('. ')[0].rstrip('.') + '.' if s.get('epitaph') else ''))
    else:
        body = '<p><b>%s</b> dwarves · %s dead</p>' % (esc(s.get('citizens')), esc(s.get('deaths') or 0))
    return ('<div class="fcard%s"><h3>%s</h3><p class="nat">%s</p><p class="meta">%s · %s</p>%s'
            '<div class="links">%s%s%s%s</div></div>') % (
        ' dead' if s.get('fallen') else '', esc(s['title']), esc(s.get('native')), esc(s.get('world')), esc(years), body,
        link('', 'Live history'), link('#charts', 'Charts'), link('#cast', 'Cast (%s)' % s.get('cast', 0)),
        (link('#map', 'Map (%s)' % s.get('maps', 0)) if s.get('maps') else link('#map', 'Map'))
        + '<a href="%s/book.html">Book</a>' % esc(s['folder']))


ARCHIVE_PAGE = 'Dwarf Civilization Older Forts.html'


def cards(summaries):
    """The front page shows only the newest fort; older ones are archived (archive_cards)."""
    if not summaries:
        return '<p>No fortress yet.</p>'
    older = len(summaries) - 1
    more = ('<p class="meta"><a href="%s">%d older fort%s in the archive &rarr;</a></p>' % (
        ARCHIVE_PAGE, older, '' if older == 1 else 's')) if older else ''
    return '<div class="fortrow"><div class="cards">%s</div>%s</div>%s' % (card(summaries[-1]), hold_panels(summaries[-1]), more)


def hold_panels(s):
    """Hopes, heart and shadows of the standing fort; dwarves to watch; pride, grudges and lately (fortress_hold)."""
    if s.get('fallen') or not s.get('folder'):
        return ''
    try:
        from fortress_hold import panels
        return panels(__import__('fortress_paths').fort_dir(s['folder'], ROOT), s['folder'])
    except Exception as exc:
        print('hold panels skipped: %s' % exc)
        return shadows_panel(s)


def shadows_panel(s):
    """The open questions of a standing fort: who drains the blood, where the titan went."""
    if s.get('fallen') or not s.get('folder'):
        return ''
    try:
        from fortress_grave import shadows
        rows = shadows(__import__('fortress_paths').fort_dir(s['folder'], ROOT))
    except Exception as exc:
        print('shadows skipped: %s' % exc)
        return ''
    if not rows:
        return ''
    items = []
    for row in rows:
        dead = row.get('the_dead') or row.get('citizens_it_killed') or []
        items.append('<li class="%s"><b>%s</b> %s%s</li>' % (
            esc(row.get('status') or row['thread'].split('-')[0]), esc(row['heading']), esc(row['summary']),
            '<span class="dead">%s</span>' % esc('; '.join(dead)) if dead else ''))
    return ('<div class="shadows"><h3>Shadows over the hold</h3><p class="meta">What the dwarves fear and '
            'cannot explain</p><ul>%s</ul></div>' % ''.join(items))


def archive_cards(summaries):
    older = summaries[:-1]
    standing = [s for s in older if not s.get('fallen')]
    fallen = [s for s in older if s.get('fallen')]
    out = ''
    if standing:
        out += '<div class="cards">%s</div>' % ''.join(card(s) for s in reversed(standing))
    if fallen:
        out += '<h3 class="grave">The graveyard</h3><div class="cards">%s</div>' % ''.join(card(s) for s in reversed(fallen))
    return out or '<p>No older forts yet.</p>'


def comparison(summaries):
    if not summaries:
        return ''
    rows = ''
    for s in summaries:
        well = ('%s days' % s['well_days']) if s.get('well_days') is not None else esc((s.get('well_status') or 'never started').replace('_', ' '))
        rows += ('<tr><td><b>%s</b><br><span class="meta">%s</span></td><td>%s</td><td class="n">%s</td><td class="n">%s</td>'
                 '<td class="n">%s</td><td>%s</td><td>%s</td><td class="n">%s</td><td>%s</td><td class="n">%s</td><td class="n">%s</td></tr>') % (
            esc(s['title']), 'fallen' if s.get('fallen') else 'standing', esc(s.get('founded')),
            esc(s['years']) if s.get('years') is not None else '—', esc(s.get('peak')), esc(s.get('deaths')),
            esc(', '.join(s.get('causes') or []) or '—'), well,
            esc(s['first_year_min_drink']) if s.get('first_year_min_drink') is not None else '—',
            esc(', '.join(s.get('rungs') or []) or '—'), esc(s.get('decisions')), esc(s.get('ollama_timeouts')))
    table = ('<div class="cmpwrap"><table class="cmp"><tr><th>Fort</th><th>Founded</th><th>Years lasted</th><th>Peak</th>'
             '<th>Deaths</th><th>Causes</th><th>Well working after</th><th>Fewest drinks, year 1</th><th>Ladder passed</th>'
             '<th>Ollama choices</th><th>Ollama time&shy;outs</th></tr>%s</table></div>') % rows
    tale = ('<h3 class="cmp-part">How the forts fared <span class="meta">· the tale</span></h3>' +
            compare_chart(summaries, 'drink', 'Drink in the cellars, by years since each fort was founded') +
            compare_chart(summaries, 'citizens', 'Dwarves in each fort, by years since it was founded') +
            tale_charts(summaries))
    ai = ('<h3 class="cmp-part">Is the overseer learning? <span class="meta">· how the AI is doing</span></h3>' +
          table)  # The milestone race is on the goals page now.
    return tale + ai


MILESTONES = [('arrival', 'First migrants arrive'), ('well', 'A working well'), ('caravan', 'First caravan'),
              ('season', 'A season with no deaths'), ('year', 'A year with no deaths'), ('birth', 'First child born'),
              ('artifact', 'First artifact made'), ('death', 'First death')]


def milestones(fort):
    """Game days from founding to each milestone, for one fort."""
    from fortress_live import game_time, read_json, WELL_DONE
    saga = read_json(fort.dir / 'saga.json', {})
    beats = sorted((b for b in saga.get('beats') or [] if isinstance(b, dict)),
                   key=lambda b: (b.get('year') or 0, b.get('tick') or 0))
    found = next((game_time(b.get('year'), b.get('tick')) for b in beats if b.get('kind') == 'founding'), None)
    if found is None:
        pts = fort.series()['points']
        found = pts[0]['g'] if pts else None
    if found is None:
        return {}
    out = {}

    def put(key, g):
        if g is not None and g >= found - 0.002 and key not in out:
            out[key] = max(0, int(round((g - found) * 336)))
    for b in beats:
        if b.get('kind') in ('arrival', 'birth', 'artifact', 'death'):
            put(b['kind'], game_time(b.get('year'), b.get('tick')))
    pairs = fort.time_pairs()
    for e in fort.events:
        if e.get('event') == 'ladder_rung_passed' and e.get('rung') in ('caravan', 'season', 'year'):
            put(e['rung'], fort.to_game(pairs, e.get('time', 0)))
        elif e.get('event') == 'well_progress' and e.get('status') in WELL_DONE:
            put('well', fort.to_game(pairs, e.get('time', 0)))
    return out


def milestone_race(summaries):
    """One row per milestone, a dot per fort at the game day it got there. Newer forts
    should reach the good milestones sooner and the first death later."""
    forts = [(s['title'], PALETTE[i % len(PALETTE)], s.get('milestones') or {}) for i, s in enumerate(summaries)]
    days = [d for _, _, m in forts for d in m.values()]
    if not days:
        return ''
    top = max(days) or 1
    step = next(x for x in (28, 56, 84, 112, 168, 336, 672, 1008, 1344, 2016, 4032) if top / x <= 8)
    top = (top // step + 1) * step
    W, row, L, R, T = 900, 30, 190, 20, 10
    H = T + row * len(MILESTONES) + 28
    x = lambda d: L + d / top * (W - L - R)
    svg = ''
    for k in range(0, top + 1, step):
        svg += '<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--line)"/><text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%s</text>' % (
            x(k), x(k), T, H - 24, x(k), H - 8, ('day %d' % k) if k < 336 or k % 336 else ('%d yr' % (k // 336)))
    for r, (key, label) in enumerate(MILESTONES):
        y = T + r * row + row / 2
        svg += '<text x="%d" y="%.1f" text-anchor="end" font-size="12" fill="%s">%s</text>' % (
            L - 10, y + 4, 'var(--bad)' if key == 'death' else 'var(--ink)', esc(label))
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)" stroke-dasharray="2 4"/>' % (L, W - R, y, y)
        for i, (name, color, m) in enumerate(forts):
            if key in m:
                svg += '<circle cx="%.1f" cy="%.1f" r="6" fill="%s" stroke="var(--card)" stroke-width="1.5"><title>%s: day %d</title></circle>' % (
                    x(m[key]), y + (i - (len(forts) - 1) / 2) * 3, color, esc(name), m[key])
    key_html = ''.join('<span><i style="background:%s;height:9px"></i>%s</span>' % (c, esc(n)) for n, c, _ in forts)
    return ('<div class="cchart"><h4>The milestone race</h4><p class="meta">Game days from founding to each milestone. '
            'A learning overseer gets there sooner, and puts off the first death. A missing dot means that fort never got there.</p>'
            '<svg viewBox="0 0 %d %d">%s</svg><div class="ckey">%s</div></div>') % (W, H, svg, key_html)


def compare_chart(summaries, key, title):
    lines = []
    for i, s in enumerate(summaries):
        pts = [p for p in (s.get('series') or {}).get('points', []) if p.get(key) is not None]
        if len(pts) >= 2:
            start = pts[0]['g']
            lines.append((s['title'], PALETTE[i % len(PALETTE)], [(p['g'] - start, p[key]) for p in pts],
                          [(d['g'] - start) for d in (s.get('series') or {}).get('deaths', [])]))
    if not lines:
        return ''
    W, H, L, R, T, B = 900, 260, 44, 16, 12, 30
    xmax = max(max(x for x, _ in pts) for _, _, pts, _ in lines) or 1
    ymax = max(max(y for _, y in pts) for _, _, pts, _ in lines) or 1
    power = 10 ** (len(str(int(ymax))) - 1)
    ymax = next(m * power for m in (1, 1.2, 1.6, 2, 2.4, 3, 4, 6, 8, 10) if m * power >= ymax)
    x = lambda v: L + v / xmax * (W - L - R)
    y = lambda v: H - B - v / ymax * (H - T - B)
    svg = ''
    for k in range(5):
        v = ymax * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%d</text>' % (
            L, W - R, y(v), y(v), L - 6, y(v) + 4, v)
    q = 0.25
    while q <= xmax + 1e-9:
        svg += '<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--line)" stroke-dasharray="%s"/>' % (
            x(q), x(q), T, H - B, '' if abs(q - round(q)) < 1e-9 else '2 4')
        if abs(q - round(q)) < 1e-9 or xmax < 1.5:
            svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%s</text>' % (
                x(q), H - B + 16, ('%g yr' % q))
        q += 0.25
    for name, color, pts, deaths in lines:
        d = ' '.join(('M' if i == 0 else 'L') + '%.1f %.1f' % (x(a), y(b)) for i, (a, b) in enumerate(pts))
        svg += '<path d="%s" fill="none" stroke="%s" stroke-width="2"><title>%s</title></path>' % (d, color, esc(name))
        for g in deaths:
            svg += '<circle cx="%.1f" cy="%d" r="3" fill="%s" stroke="var(--card)"><title>%s: a death</title></circle>' % (
                x(g), H - B - 4, color, esc(name))
    key_html = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _, _ in lines)
    return '<div class="cchart"><h4>%s</h4><svg viewBox="0 0 %d %d">%s</svg><div class="ckey">%s<span>dots on the axis: deaths</span></div></div>' % (
        esc(title), W, H, svg, key_html)


def lesson_items(lessons, summaries):
    """Each lesson with the fort it came from and how the forts after it did."""
    def source(lesson):
        when = lesson.get('recorded')
        if when:
            before = [s for s in summaries if (s.get('first_event') or 0) <= when]
            if before:
                return max(before, key=lambda s: s.get('first_event') or 0)
        year = lesson.get('year')
        matches = [s for s in summaries if s.get('founded') and year is not None and s['founded'] <= year <= (s.get('last_year') or s['founded'])]
        return matches[0] if matches else None

    out = []
    for lesson in reversed(lessons):
        src = source(lesson)
        if src:
            later = [s for s in summaries if (s.get('first_event') or 0) > (src.get('first_event') or 0)]
            since = '; '.join('%s %s' % (s['title'], ('fell (%s)' % ', '.join(s['causes'])) if s.get('fallen') and s.get('causes')
                                         else 'fell' if s.get('fallen') else 'is standing') for s in later)
            origin = 'Learned from <a href="%s/live-history.html%s">%s</a>%s%s' % (
                esc(src['folder']), '#t=%d' % lesson['recorded'] if lesson.get('recorded') else '', esc(src['title']),
                ' (year %s)' % esc(lesson.get('year')) if lesson.get('year') is not None else '',
                ('. Since then: ' + esc(since) + '.') if since else '. No fort has been played since.')
        else:
            origin = 'From %s, year %s' % (esc(lesson.get('fortress')), esc(lesson.get('year')))
        out.append('<li class="lesson">%s<br><span class="from">%s</span></li>' % (esc(lesson.get('text')), origin))
    return ''.join(out)


def sections(directories, saga_title, lessons):
    """All extra blog HTML, or empty strings if anything goes wrong."""
    empty = {'nav': '', 'now': '', 'cards': '', 'compare': '', 'lessons': None, 'style': ''}
    try:
        summaries = forts_by_title(directories, saga_title)
        return {'nav': nav(), 'charts_nav': charts_nav(), 'goals_nav': goals_nav(), 'race': milestone_race(summaries), 'archive_nav': archive_nav(), 'archive_cards': archive_cards(summaries), 'notes_style': NOTES_STYLE, 'now': now_extra(summaries), 'cards': cards(summaries), 'compare': comparison(summaries),
                'lessons': lesson_items(lessons, summaries), 'style': STYLE}
    except Exception as exc:
        print('blog extras skipped: %s' % exc)
        return empty


# ----------------------------------------------------------------- share links

SHARE_STYLE = '''
article.story,article.diag,article.fort{position:relative;scroll-margin-top:16px}
article.story,article.diag{padding-bottom:30px}
.share{position:absolute;right:8px;bottom:6px;width:26px;height:26px;padding:0;border:1px solid transparent;border-radius:99px;
 background:transparent;color:var(--muted);cursor:pointer;opacity:.6;display:flex;align-items:center;justify-content:center}
.share:hover,.share:focus-visible{opacity:1;border-color:var(--line);background:var(--card);color:var(--accent)}
.share svg{width:15px;height:15px}.share .ok{display:none}.share.done .ok{display:block}.share.done .link{display:none}
.share.done{opacity:1;color:var(--good)}
.share-tip{position:absolute;right:38px;bottom:9px;font:600 12px system-ui,sans-serif;background:var(--ink);color:var(--bg);
 padding:2px 8px;border-radius:6px;pointer-events:none}
article.linked{box-shadow:0 0 0 3px var(--accent)}
'''

SHARE_BUTTON = ('<button class="share" type="button" aria-label="Share a link to this entry" title="Copy a link to this entry">'
                '<svg class="link" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>'
                '<svg class="ok" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
                '<path d="M5 12.5l4.5 4.5L19 7.5"/></svg></button>')

SHARE_SCRIPT = '''<script>
(function(){
var SITE=%s;
function base(){ return /^https?:/.test(location.protocol)?location.href.split('#')[0]:(SITE||location.href.split('#')[0]); }
function copy(text){
  if(navigator.clipboard&&window.isSecureContext!==false) return navigator.clipboard.writeText(text).catch(function(){ return old(text); });
  return Promise.resolve(old(text)); }
function old(text){ var t=document.createElement('textarea'); t.value=text; t.style.position='fixed'; t.style.opacity='0';
  document.body.appendChild(t); t.select(); try{ document.execCommand('copy'); }catch(e){} t.remove(); }
function tip(b,text){ var a=b.parentNode, s=a.querySelector('.share-tip'); if(s) s.remove();
  s=document.createElement('span'); s.className='share-tip'; s.textContent=text; a.appendChild(s);
  b.classList.add('done'); setTimeout(function(){ s.remove(); b.classList.remove('done'); },1800); }
document.addEventListener('click',function(e){
  var b=e.target.closest('.share'); if(!b) return; e.preventDefault();
  var a=b.closest('article[id]'); if(!a) return;
  var url=base()+'#'+a.id, h=a.querySelector('h3,h4,.meta'), title=(h?h.textContent.trim().slice(0,80)+' · ':'')+'DF Chronicles';
  if(navigator.share&&matchMedia('(pointer: coarse)').matches){
    navigator.share({title:title,url:url}).catch(function(err){ if(err&&err.name!=='AbortError') copy(url).then(function(){ tip(b,'Link copied'); }); });
    return; }
  copy(url).then(function(){ tip(b,'Link copied'); }); });
function show(){ var id=decodeURIComponent(location.hash.slice(1)); if(!id) return; var a=document.getElementById(id);
  if(!a&&/^[a-z0-9-]+$/.test(id)&&!/Older/.test(decodeURIComponent(location.pathname))){ location.replace('Dwarf Civilization Older Forts.html#'+id); return; }  // archived since it was shared
  if(!a||a.tagName!=='ARTICLE') return; var own=a.querySelector(':scope>details'); if(own) own.open=true; var d=a.closest('details'); while(d){ d.open=true; d=d.parentElement&&d.parentElement.closest('details'); }
  [].forEach.call(document.querySelectorAll('article.linked'),function(x){ x.classList.remove('linked'); });
  a.classList.add('linked'); a.scrollIntoView({block:'start'}); }
window.addEventListener('hashchange',show); show();
})();
</script>'''


def site_url():
    """The public address of the published blog, from config.json, or '' if it is not published."""
    import json
    import re
    try:
        cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    if not cfg.get('publish_pages'):
        return ''
    m = re.match(r'https://github\.com/([^/]+)/([^/.]+)', cfg.get('publish_pages_repo') or '')
    return 'https://%s.github.io/%s/' % (m.group(1).lower(), m.group(2)) if m else ''


def shareable(page):
    """Give every entry a stable id built from its kind, date and content, and a
    share button in its bottom right corner. The same entry keeps the same link
    every time the blog is regenerated."""
    import hashlib
    import json
    import re
    used = set()

    def slug(text):
        return re.sub(r'[^a-z0-9]+', '-', html.unescape(re.sub(r'<[^>]+>', ' ', text)).lower()).strip('-')

    def add(match):
        opening, cls, body = match.group(1), match.group(2), match.group(3)
        if ' id=' in opening:
            return match.group(0)
        if 'fort' in cls.split():
            title = re.search(r'<h3>(.*?)</h3>', body, re.S)
            name = 'fort-' + (slug(title.group(1)) if title else 'next')[:50]
        else:
            kind = re.search(r'class="kind">(.*?)</span>(.*?)(?:·|<)', body, re.S)
            label = slug((kind.group(1) + ' ' + kind.group(2)) if kind else cls)[:48].strip('-')
            name = '%s-%s' % (label or 'entry', hashlib.sha1(re.sub(r'\s+', ' ', body).encode('utf-8')).hexdigest()[:6])
        n, final = 2, name
        while final in used:
            final, n = '%s-%d' % (name, n), n + 1
        used.add(final)
        return '<article id="%s"%s>%s%s</article>' % (final, opening, body, SHARE_BUTTON)

    page = re.sub(r'<article((?:\s+class="([^"]*)")[^>]*)>(.*?)</article>',
                  lambda m: add(m) if re.search(r'\b(story|diag|fort)\b', m.group(2) or '') else m.group(0), page, flags=re.S)
    page = filterable(page)  # Story-type buttons above the timeline.
    page = collapsible(page)  # Every story entry folds.
    script = SHARE_SCRIPT % json.dumps(site_url())
    page = page.replace('</style>', SHARE_STYLE + '</style>', 1)
    return page.replace('</body>', script + '</body>', 1)


# ----------------------------------------------------------------- folding the harness notes

NOTES_STYLE = '''
details.notes{width:88%;margin:0 0 14px auto;border-right:4px solid var(--diag-edge);border-radius:8px;background:var(--diag);
 font:13px system-ui,sans-serif;color:var(--diag-ink)}
details.notes>summary{cursor:pointer;padding:5px 12px;color:var(--diag-edge);font-weight:600;list-style-position:inside}
details.notes>summary .meta{font-weight:400;font-size:12px;margin:0}
details.notes[open]{padding-bottom:4px}details.notes[open]>summary{border-bottom:1px solid var(--line);margin-bottom:8px}
details.notes article.diag{width:auto;margin:0 8px 8px;border-right:none}
@media (max-width:520px){details.notes{width:94%}}
'''


def fold_notes(cards, label='notes from the harness'):
    """Keep the story in front: each run of consecutive diagnostic cards (watchdog,
    day checks, post-mortems...) becomes one small closed expandable."""
    import re
    out, run = [], []

    def flush():
        if not run:
            return
        kinds = {}
        for c in run:
            m = re.search(r'class="kind">(.*?)</span>', c)
            k = re.sub(r'<[^>]+>', '', m.group(1)).strip().lower() if m else 'note'
            kinds[k] = kinds.get(k, 0) + 1
        if len(kinds) == 1:
            kind = next(iter(kinds))
            head = '%d %s note%s' % (len(run), esc(kind), '' if len(run) == 1 else 's')
        else:
            head = '%d %s <span class="meta">(%s)</span>' % (len(run), label, esc(', '.join('%d %s' % (n, k) for k, n in kinds.items())))
        out.append('<details class="notes"><summary>%s</summary>%s</details>' % (head, ''.join(run)))
        del run[:]
    for card in cards:
        if card.lstrip().startswith('<article class="diag"'):
            run.append(card)
        else:
            flush()
            out.append(card)
    flush()
    return ''.join(out)


# ----------------------------------------------------------------- story filter

FILTER_STYLE = '''
.storyfilter{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 0;margin:0 0 12px;
 background:var(--bg);border-bottom:1px solid var(--line);font:13px system-ui,sans-serif}
.storyfilter span.lbl{color:var(--muted);margin-right:2px}
.storyfilter button{font:600 12px/20px system-ui,sans-serif;padding:1px 10px;border:1px solid var(--line);border-radius:99px;
 background:var(--card);color:var(--accent);cursor:pointer}
.storyfilter button b{font-weight:400;color:var(--muted);margin-left:3px}
.storyfilter button.on{background:var(--accent);border-color:var(--accent);color:var(--card)}.storyfilter button.on b{color:var(--card)}
.storyfilter button[disabled]{opacity:.4;cursor:default}
.filtered-out{display:none!important}
.filter-empty{color:var(--muted);font:14px system-ui,sans-serif;padding:8px 0}
'''

FILTER_BAR = '''<div class="storyfilter" id="storyfilter"><span class="lbl">Show:</span>
<button type="button" data-show="all" class="on">Everything</button>
<button type="button" data-show="chronicle">Chronicles of the year</button>
<button type="button" data-show="grave">Grave moments</button>
<button type="button" data-show="picture">With pictures</button>
<button type="button" data-show="chapter">Season chapters</button>
<button type="button" data-show="council">The council</button>
<button type="button" data-show="dispatch">Dispatches</button>
<button type="button" data-show="diary">Diary</button>
<button type="button" data-show="page">Pages from the dwarves</button>
<button type="button" data-show="notes">Harness notes</button></div>'''

FILTER_SCRIPT = '''<script>
(function(){
var bar=document.getElementById('storyfilter'); if(!bar) return;
function type(el){
  if(el.matches('details.notes')) return 'notes';
  if(el.dataset&&el.dataset.grave) return 'grave';
  if(el.dataset&&el.dataset.council) return 'council';
  var k=el.querySelector('.kind'); var t=k?k.textContent.trim().toLowerCase():'';
  if(t.indexOf('chronicle of year')===0) return 'chronicle';
  if(t==='chapter') return 'chapter';
  if(t==='dispatch') return 'dispatch';
  if(t==='diary') return 'diary';
  if(t.indexOf('a page from')===0) return 'page';
  return 'other'; }
var items=[].slice.call(document.querySelectorAll('main article.story, main details.notes'));
items.forEach(function(el){ el.dataset.type=type(el); if(el.querySelector('figure.pic')) el.dataset.pic='1'; });
var counts={all:0,picture:0}; items.forEach(function(el){ if(el.dataset.type!=='notes') counts.all++; if(el.dataset.pic) counts.picture++; counts[el.dataset.type]=(counts[el.dataset.type]||0)+(el.dataset.type==='notes'?el.querySelectorAll('article').length:1); });
[].forEach.call(bar.querySelectorAll('button[data-show]'),function(b){ var n=counts[b.dataset.show]||0;
  b.insertAdjacentHTML('beforeend','<b>'+n+'</b>'); if(!n&&b.dataset.show!=='all') b.disabled=true; });
var extras=[].slice.call(document.querySelectorAll('main details.changes'));
function apply(show,push){
  [].forEach.call(bar.querySelectorAll('button[data-show]'),function(b){ b.classList.toggle('on',b.dataset.show===show); });
  /* "With pictures" cuts across the kinds: any entry with a picture in it. */
  items.forEach(function(el){ el.classList.toggle('filtered-out',show!=='all'&&(show==='picture'?!el.dataset.pic:el.dataset.type!==show));
    if(show==='notes'&&el.dataset.type==='notes') el.open=true; });
  extras.forEach(function(el){ el.classList.toggle('filtered-out',show!=='all'&&show!=='notes'); });
  var u=new URL(location.href); if(show==='all') u.searchParams.delete('show'); else u.searchParams.set('show',show);
  if(push) history.replaceState(null,'',u.toString()); }
bar.addEventListener('click',function(e){ var b=e.target.closest('button[data-show]'); if(!b||b.disabled) return;
  apply(b.dataset.show,true); var t=document.getElementById('timeline'); if(t&&window.scrollY>t.offsetTop) t.scrollIntoView(); });
var start=new URL(location.href).searchParams.get('show');
if(start&&bar.querySelector('[data-show="'+start+'"]')){ apply(start,false);
  var linked=location.hash&&document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if(linked&&linked.closest('.filtered-out')) apply('all',true); }
// A link to one entry always shows it, whatever the filter.
window.addEventListener('hashchange',function(){ var a=document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if(a&&a.closest('.filtered-out')) apply('all',true); });
})();
</script>'''


PICTURE_STYLE = '''
p.byline{margin:2px 0 6px;font:600 13px/1.3 system-ui,sans-serif;letter-spacing:.04em;font-variant:small-caps;color:var(--muted)}
p.byline::before{content:"\\2014\\00a0"}
figure.pic{margin:8px 0 12px;padding:0}
figure.pic img{display:block;width:100%;height:auto;image-rendering:pixelated;image-rendering:crisp-edges;
 border-radius:6px;border:1px solid var(--line);background:#111}
figure.pic figcaption{margin-top:4px;font:italic 14px/1.4 Georgia,serif;color:var(--muted)}
figure.pic details.picprompt{margin-top:4px;font:13px/1.45 Georgia,serif;color:var(--muted)}
figure.pic details.picprompt summary{cursor:pointer;font-size:12px;letter-spacing:.03em}
figure.pic details.picprompt p{margin:4px 0 0}
article.story[data-picture] .kind{color:#5b4a8b}
'''
PICTURE_KINDS = {'beast': 'A great beast', 'siege': 'The host at the gate', 'followed': 'One to watch',
                 'burial': 'The hall of the dead', 'library': 'The library', 'portrait': 'The hold'}


def drained_names(directory):
    import json
    try:
        saga = json.loads((directory / 'saga.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return set()
    return {str(p.get('name')) for p in (saga.get('cast') or {}).values()
            if p.get('name') and str((p.get('death') or {}).get('cause') or '').upper() == 'DRAIN_BLOOD'}


def fair_picture(row, directory, drained=None):
    """Fair play: never a picture that names someone as the killer of a dwarf drained of blood."""
    caption = str(row.get('caption') or '') + ' ' + str(row.get('prompt') or '')
    if 'kill' not in caption.lower():
        return True
    drained = drained if drained is not None else drained_names(directory)
    return not any(name in caption for name in drained)


def attach_pictures(stream, directories, window=33600):
    """Each picture in <fort>/pictures.jsonl (fortress_pictures, harness 0.82) goes inside the story of
    its moment: the first story told at or after the picture's game time, within a month, and one that
    names someone in the picture if there is one. A picture no story is near gets a small card of its own.
    stream: [((year, tick), html)]; returns the same list with the pictures in it."""
    import json
    import re
    pictures = []
    for directory in directories:
        path = directory / 'pictures.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get('file') and (directory / row['file']).exists() and fair_picture(row, directory):
                # The file's time in the address: a redrawn picture is fetched afresh, not from a cache.
                row['src'] = '%s/%s?v=%d' % (directory.name, row['file'], int((directory / row['file']).stat().st_mtime))
                pictures.append(row)
    if not pictures:
        return stream
    stream = list(stream)
    used = set()
    YEAR = 403200
    # The pictures of great moments choose their story first; the quieter ones take what is left.
    for pic in sorted(pictures, key=lambda p: (0 if p.get('kind') in ('beast', 'siege', 'portrait') else 1,
                                               p.get('year') or 0, p.get('tick') or 0)):
        at = (pic.get('year') or 0) * YEAR + (pic.get('tick') or 0)
        shows = ''
        if pic.get('prompt'):  # The image prompt the picture was drawn from: what is really there (fortress_scene).
            import fortress_grave
            shows = '<details class="picprompt"><summary>What the picture shows</summary><p>%s</p></details>' % esc(
                fortress_grave.scrub(pic['prompt']))
        figure = '<figure class="pic"><img src="%s" alt="%s" loading="lazy"><figcaption>%s</figcaption>%s</figure>' % (
            esc(pic['src']), esc(pic.get('caption') or ''), esc(pic.get('caption') or ''), shows)
        best = None
        for i, ((year, tick), card) in enumerate(stream):
            when = (year or 0) * YEAR + (tick or 0)
            if i in used or not (0 <= when - at <= window) or 'class="story"' not in card or '<p class="diary">' not in card:
                continue
            kind = pic.get('kind')
            yearly = 'class="yearly"' in card
            if yearly != (kind == 'portrait'):
                continue  # The portrait at the turn of the year goes with the year's chronicle, and only it.
            if 'data-grave="bloodless"' in card:
                continue  # Never a face beside a body drained of blood: it would point at someone.
            if kind in ('burial', 'library') and 'data-grave=' in card:
                continue  # A quiet picture does not go with grave tidings.
            fits = (kind == 'beast' and re.search(r'data-grave="(?:titan|beast|forgotten|werebeast)"', card)) or \
                   (kind == 'siege' and 'data-grave="siege"' in card) or yearly
            named = any(str(n).split(' "')[0].split(',')[0] in card for n in pic.get('people') or [] if n)
            rank = (0 if fits else 1, 0 if named else 1, when - at)
            if best is None or rank < best[0]:
                best = (rank, i)
        if best is not None:
            i = best[1]
            key, card = stream[i]
            stream[i] = (key, card.replace('<p class="diary">', figure + '<p class="diary">', 1))
            used.add(i)
        else:
            from fortress_grave import game_date
            stream.append(((pic.get('year') or 0, pic.get('tick') or 0),
                           '<article class="story" data-picture="%s"><p class="meta"><span class="kind">%s</span>%s</p>%s'
                           '<p class="diary"></p></article>' % (
                               esc(pic.get('kind') or 'picture'), esc(PICTURE_KINDS.get(pic.get('kind'), 'A picture')),
                               esc(game_date(pic.get('year') or 0, pic.get('tick'))), figure)))
    return stream


def widescreen(page):
    """On a computer screen the story reads in a column with the filter beside it: wrap the
    filter bar in an aside and the stories after it (up to the next section) in a column.
    The layout itself is site_desktop.html; on a phone both wrappers change nothing."""
    start = page.find('<div class="storyfilter" id="storyfilter">')
    if start < 0 or 'class="stream"' in page:
        return page
    bar_end = page.find('</div>', start) + len('</div>')
    nxt = [i for i in (page.find('<h2', bar_end), page.find('</main>', bar_end)) if i >= 0]
    if bar_end < len('</div>') or not nxt:
        return page
    end = min(nxt)
    return (page[:start] + '<div class="stream"><aside class="streamside">' + page[start:bar_end] + '</aside>'
            '<div class="streammain">' + page[bar_end:end] + '</div></div>' + page[end:])


def filterable(page):
    """A row of buttons above a fort's story to show one kind of story at a time
    (chronicles, chapters, dispatches, diary, pages from dwarves, harness notes).
    The choice goes in the address (?show=chapter), so a filtered view can be shared."""
    import re
    if 'id="storyfilter"' in page:
        return page
    page, n = re.subn(r'(<h2 id="timeline">.*?</h2>)', lambda m: m.group(1) + FILTER_BAR, page, count=1, flags=re.S)
    if not n:
        return page
    page = page.replace('</style>', FILTER_STYLE + '</style>', 1)
    return page.replace('</body>', FILTER_SCRIPT + '</body>', 1)


# ----------------------------------------------------------------- collapsible entries

GRAVE_STYLE = '''
article.story[data-grave]{border-left-color:#8b1a1a;background:var(--card)}
article.story[data-council]{border-left-color:#6b3fa0}article.story[data-council] .kind{color:#6b3fa0}
article.story[data-council] .said{margin:6px 0;padding-left:10px;border-left:3px solid var(--line)}
article.story[data-council] .said b{font:600 13px system-ui,sans-serif;color:var(--muted);display:block}
article.story[data-council] table.promises{border-collapse:collapse;font:14px system-ui,sans-serif}
article.story[data-council] table.promises td{padding:3px 10px;border-bottom:1px solid var(--line)}
article.story[data-council] .kept{color:#2f7d3a;font-weight:600}article.story[data-council] .broken{color:#a33;font-weight:600}
article.story[data-grave]>details.entry>summary{margin:-16px -20px 12px;padding:12px 20px 12px 34px;background:#7a1515;color:#fff;
 border-radius:6px 9px 0 0;position:relative}
article.story[data-grave]>details.entry>summary::before{color:#f3c9c0;position:absolute;left:14px;top:14px}
article.story[data-grave]>details.entry>summary .kind{color:#f3c9c0;letter-spacing:.08em}
article.story[data-grave]>details.entry>summary .meta{color:#f6dcd6}
article.story[data-grave]>details.entry>summary .etitle{color:#fff;margin-left:0;font-size:1.15em}
article.story[data-grave]>details.entry:not([open])>summary{margin-bottom:0}
article.story[data-grave] .month{box-shadow:0 0 0 1px rgba(255,255,255,.35)}
div.shadows{margin:14px 0 6px;padding:12px 18px;border:1px solid #c9a3a0;border-left:4px solid #7a1515;border-radius:10px;
 background:var(--card)}
div.shadows h3{margin:0;color:#7a1515;font:700 17px Georgia,serif}
div.shadows .meta{margin:2px 0 6px}
div.shadows ul{margin:0;padding-left:18px}
div.shadows li{margin:5px 0;line-height:1.45}
div.shadows li .dead{display:block;font-size:.88em;color:var(--muted)}
div.shadows li.slain b{text-decoration:line-through}
@media (prefers-color-scheme:dark){div.shadows h3{color:#e7a39a}div.shadows{border-color:#5a3431}}
'''

COLLAPSE_STYLE = '''
article.story>details.entry>summary{cursor:pointer;list-style:none;margin:0 0 6px}
article.story>details.entry>summary::-webkit-details-marker{display:none}
article.story>details.entry>summary::before{content:"\\25BE";display:inline-block;width:14px;color:var(--story-edge);font-size:12px;transition:transform .15s}
article.story>details.entry:not([open])>summary::before{transform:rotate(-90deg)}
article.story>details.entry>summary .meta{display:inline;margin:0}
article.story>details.entry>summary .etitle{display:block;margin:4px 0 0 14px;font:700 1.05em Georgia,serif}
article.story>details.entry:not([open])>summary{margin:0}
article.story:has(>details.entry:not([open])){padding-bottom:14px}
.storyfilter .fold{margin-left:auto}
'''

FOLD_BUTTONS = ('<button type="button" class="fold" data-fold="close">Collapse all</button>'
                '<button type="button" class="fold" data-fold="open">Expand all</button>')

FOLD_SCRIPT = '''<script>
(function(){ var bar=document.getElementById('storyfilter'); if(!bar) return;
bar.addEventListener('click',function(e){ var b=e.target.closest('button.fold'); if(!b) return; e.stopPropagation();
  var open=b.dataset.fold==='open';
  [].forEach.call(document.querySelectorAll('main article.story>details'),function(d){ d.open=open; }); },true);
})();
</script>'''


def collapsible(page):
    """Every story entry folds: its date line (and title) becomes the header of a
    <details open>. Entries that already fold (the year's chronicle) are left alone.
    Runs after the ids are given, so links to entries do not change."""
    import re

    def fold(m):
        opening, body = m.group(1), m.group(2)
        if '<details' in body.split('<p class="diary">')[0][:400] or body.lstrip().startswith('<details'):
            return m.group(0)
        button = ''
        i = body.rfind('<button class="share"')
        if i >= 0:
            body, button = body[:i], body[i:]
        head = re.match(r'\s*(<p class="meta">.*?</p>)\s*(<h4>(.*?)</h4>)?', body, re.S)
        if not head:
            return m.group(0)
        meta = head.group(1).replace('<p class="meta">', '<span class="meta">', 1)[:-len('</p>')] + '</span>'
        title = '<span class="etitle">%s</span>' % head.group(3) if head.group(3) else ''
        rest = body[head.end():]
        return '%s<details class="entry" open><summary>%s%s</summary>%s</details>%s</article>' % (
            opening, meta, title, rest, button)

    page = re.sub(r'(<article id="[^"]*" class="story"[^>]*>)(.*?)</article>', fold, page, flags=re.S)
    if 'id="storyfilter"' in page and 'data-fold=' not in page:
        page = re.sub(
            r'(<div class="storyfilter" id="storyfilter">.*?)(</div>)', lambda m: m.group(1) + FOLD_BUTTONS + m.group(2),
            page, count=1, flags=re.S)
        page = page.replace('</body>', FOLD_SCRIPT + '</body>', 1)
    return page.replace('</style>', COLLAPSE_STYLE + GRAVE_STYLE + PICTURE_STYLE + '</style>', 1)


# ----------------------------------------------------------------- how the forts fared: more of the tale

CAUSE_WORDS = {'THIRST': 'thirst', 'STRUCK_DOWN': 'struck down', 'BLEED': 'bled out', 'SUFFOCATE': 'suffocated',
               'DRAIN_BLOOD': 'drained of blood', 'HUNGER': 'hunger', 'DROWN': 'drowned', 'OLD_AGE': 'old age',
               'INFECTION': 'infection', 'COLLISION': 'fell', 'FALLING_OBJECT': 'crushed', None: 'missing'}
CAUSE_COLORS = {'thirst': '#2f7fb8', 'struck down': '#9b2d20', 'bled out': '#c0612b', 'suffocated': '#7b4fa3',
                'drained of blood': '#5c1a14', 'hunger': '#b08a1e', 'missing': '#8a8378'}


def history_beats(path):
    """Every story beat the overseer logged for a fort (story_beat events in history.jsonl)."""
    import json
    found = []
    try:
        with open(path, encoding='utf-8', errors='replace') as handle:
            for line in handle:
                if '"story_beat"' not in line:
                    continue
                try:
                    beat = json.loads(line).get('beat')
                except ValueError:
                    continue
                if isinstance(beat, dict) and beat.get('n') is not None:
                    found.append(beat)
    except OSError:
        pass
    return found


def tale(s):
    """Everything the tale charts need for one fort, from its saga.json."""
    from fortress_live import game_time, read_json
    saga = read_json(__import__('fortress_paths').fort_dir(s['folder'], ROOT) / 'saga.json', {})
    # The saga keeps only its newest 600 beats, and a busy fort (Phantomstandard: hundreds
    # of lines of combat) pushes out its founding, arrivals and births. history.jsonl keeps
    # every beat ever told, so the two together are the whole record.
    beats = {b.get('n'): b for b in history_beats(__import__('fortress_paths').fort_dir(s['folder'], ROOT) / 'history.jsonl')}
    beats.update({b.get('n'): b for b in saga.get('beats') or [] if isinstance(b, dict)})
    beats = sorted(beats.values(), key=lambda b: b.get('n') or 0)
    cast = {str(c.get('id')): c for c in (saga.get('cast') or {}).values()}
    founding = next((b for b in beats if b.get('kind') == 'founding'), None)
    start = game_time(founding.get('year'), founding.get('tick')) if founding else None
    founders = [cast.get(str(i)) for i in (founding or {}).get('who') or [] if cast.get(str(i))]
    if start is None:  # No founding anywhere in the record: the first dwarves the overseer saw.
        seen = [tuple(c['first_seen']) for c in cast.values() if isinstance(c.get('first_seen'), list) and len(c['first_seen']) == 2]
        if seen:
            first = min(seen)
            start = game_time(*first)
            founders = [c for c in cast.values() if tuple(c.get('first_seen') or ()) == first]
    dead = [c for c in cast.values() if not c.get('alive', True)]
    when = lambda b: game_time(b.get('year'), b.get('tick'))
    stock = [r for r in saga.get('stock_log') or [] if isinstance(r, dict)]
    ends = [game_time(r.get('year'), r.get('tick')) for r in stock] + [
        game_time((c.get('death') or {}).get('year'), (c.get('death') or {}).get('tick')) for c in dead]
    ends = [g for g in ends if g is not None]
    return {
        'start': start, 'end': max(ends) if ends else start,
        'founders': founders,
        'migrants': sum(1 for b in beats if b.get('kind') == 'arrival'),
        'births': sum(1 for b in beats if b.get('kind') == 'birth'),
        'marriages': sum(1 for b in beats if b.get('kind') == 'marriage') // 2,
        'dead': dead,
        'causes': [CAUSE_WORDS.get((c.get('death') or {}).get('cause'), str((c.get('death') or {}).get('cause')).replace('_', ' ').lower())
                   for c in dead],
        'treasures': sorted(g for g in (when(b) for b in beats if b.get('kind') in ('artifact', 'book')) if g is not None),
        'stock': stock,
    }


def svg_box(title, note, svg, w, h, key=''):
    return ('<div class="cchart"><h4>%s</h4>%s<svg viewBox="0 0 %d %d">%s</svg>%s</div>') % (
        esc(title), '<p class="meta">%s</p>' % note if note else '', w, h, svg,
        '<div class="ckey">%s</div>' % key if key else '')


def nice(v):
    if v <= 0:
        return 1
    p = 10 ** (len(str(int(v))) - 1)
    return next(m * p for m in (1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10) if m * p >= v)


def line_chart(series, title, note='', band=None, ylabel=lambda v: '%g' % v):
    """series: [(name, color, [(years since founding, value)])]. band: (low, high, label) shaded."""
    series = [x for x in series if len(x[2]) >= 2]
    if not series:
        return ''
    W, H, L, R, T, B = 900, 260, 48, 16, 12, 30
    xmax = max(max(a for a, _ in pts) for _, _, pts in series) or 1
    ymax = nice(max(max(b for _, b in pts) for _, _, pts in series))
    x = lambda v: L + v / xmax * (W - L - R)
    y = lambda v: H - B - min(v, ymax) / ymax * (H - T - B)
    svg = ''
    if band:
        svg += '<rect x="%d" y="%.1f" width="%d" height="%.1f" fill="#9b2d20" opacity=".10"/><text x="%d" y="%.1f" font-size="11" fill="#9b2d20">%s</text>' % (
            L, y(band[1]), W - L - R, y(band[0]) - y(band[1]), L + 6, y(band[1]) + 13, esc(band[2]))
    for k in range(5):
        v = ymax * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%s</text>' % (
            L, W - R, y(v), y(v), L - 6, y(v) + 4, esc(ylabel(v)))
    yr = 1
    step = 1 if xmax <= 8 else 2
    while yr <= xmax:
        svg += '<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--line)"/><text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%d yr</text>' % (
            x(yr), x(yr), T, H - B, x(yr), H - 10, yr)
        yr += step
    for name, color, pts in series:
        d = ' '.join(('M' if i == 0 else 'L') + '%.1f %.1f' % (x(a), y(b)) for i, (a, b) in enumerate(pts))
        svg += '<path d="%s" fill="none" stroke="%s" stroke-width="2"><title>%s</title></path>' % (d, color, esc(name))
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _ in series)
    return svg_box(title, note, svg, W, H, key)


def tale_charts(summaries):
    if not summaries:
        return ''
    forts = []
    for i, s in enumerate(summaries):
        try:
            forts.append((s, PALETTE[i % len(PALETTE)], tale(s)))
        except Exception as exc:
            print('tale skipped for %s: %s' % (s.get('title'), exc))
    from fortress_live import game_time
    out = []

    # 1. Drink per dwarf, with the danger band.
    def per(key):
        rows = []
        for s, color, t in forts:
            pts = []
            for r in t['stock']:
                g = game_time(r.get('year'), r.get('tick'))
                if g is not None and t['start'] is not None and r.get(key) is not None and r.get('citizens'):
                    pts.append((max(0, g - t['start']), r[key] / r['citizens']))
            rows.append((s['title'], color, pts))
        return rows
    out.append(line_chart(per('drink'), 'Drink for each dwarf',
                          'The cellars shared out among everyone in the hold. Below the shaded line there is drink for a week or two at most.',
                          band=(0, 3, 'a week or two left'), ylabel=lambda v: '%g each' % v))
    # 2. Food in the larders.
    food = []
    for s, color, t in forts:
        pts = [(max(0, game_time(r.get('year'), r.get('tick')) - t['start']), r['food']) for r in t['stock']
               if t['start'] is not None and r.get('food') is not None and game_time(r.get('year'), r.get('tick')) is not None]
        food.append((s['title'], color, pts))
    out.append(line_chart(food, 'Food in the larders', 'By years since each fort was founded.'))

    # 3. The world's timeline.
    spans = [(s, c, t) for s, c, t in forts if t['start'] is not None]
    if spans:
        W, row, L, R = 900, 34, 200, 70
        y0 = int(min(t['start'] for _, _, t in spans))
        y1 = int(max(t['end'] for _, _, t in spans)) + 1
        H = 20 + row * len(spans) + 26
        x = lambda g: L + (g - y0) / max(1, y1 - y0) * (W - L - R)
        svg = ''
        for yv in range(y0, y1 + 1):
            svg += '<line x1="%.1f" x2="%.1f" y1="10" y2="%d" stroke="var(--line)"/><text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%d</text>' % (
                x(yv), x(yv), H - 22, x(yv), H - 6, yv)
        for r, (s, c, t) in enumerate(spans):
            yy = 16 + r * row
            fell = s.get('fallen')
            svg += '<text x="%d" y="%d" text-anchor="end" font-size="12" fill="var(--ink)">%s</text>' % (L - 10, yy + 15, esc(s['title']))
            svg += '<rect x="%.1f" y="%d" width="%.1f" height="20" rx="4" fill="%s" opacity=".85"><title>%s: %s</title></rect>' % (
                x(t['start']), yy, max(3, x(t['end']) - x(t['start'])), c, esc(s['title']),
                'fell' if fell else 'still standing')
            svg += '<text x="%.1f" y="%d" font-size="12" fill="%s">%s</text>' % (
                x(t['end']) + 6, yy + 15, 'var(--bad)' if fell else 'var(--good)', 'fell' if fell else 'standing &#8594;')
        out.append(svg_box("The world's timeline", 'Every fortress of this world, from founding to its fall.', svg, W, H))

    # 4. What became of the founders.
    rows = [(s, c, t) for s, c, t in forts if t['founders']]
    if rows:
        W, row, L = 900, 58, 200
        n = max(len(t['founders']) for _, _, t in rows)
        cell = min(90, (W - L - 10) / max(1, n))
        H = 10 + row * len(rows)
        svg = ''
        for r, (s, c, t) in enumerate(rows):
            yy = 10 + r * row
            svg += '<text x="%d" y="%d" text-anchor="end" font-size="12" fill="var(--ink)">%s</text>' % (L - 10, yy + 18, esc(s['title']))
            for j, f in enumerate(t['founders']):
                cx = L + j * cell + cell / 2
                alive = f.get('alive', True)
                d = f.get('death') or {}
                cause = CAUSE_WORDS.get(d.get('cause'), str(d.get('cause') or 'missing').lower().replace('_', ' '))
                why = 'still alive' if alive else {'thirst': 'died of thirst', 'hunger': 'died of hunger', 'missing': 'went missing',
                                                   'struck down': 'was struck down', 'drained of blood': 'was drained of blood',
                                                   'old age': 'died of old age'}.get(cause, cause)
                f = dict(f, name=(f.get('name') or '').replace('`', '').replace("'", '').strip())
                if alive:
                    svg += '<circle cx="%.1f" cy="%d" r="9" fill="var(--good)"><title>%s (%s): %s</title></circle>' % (cx, yy + 14, esc(f.get('name')), esc(f.get('profession')), why)
                else:
                    svg += ('<g><title>%s (%s): %s</title><circle cx="%.1f" cy="%d" r="9" fill="var(--card)" stroke="var(--bad)" stroke-width="2"/>'
                            '<path d="M%.1f %dL%.1f %dM%.1f %dL%.1f %d" stroke="var(--bad)" stroke-width="2"/></g>') % (
                        esc(f.get('name')), esc(f.get('profession')), esc(why), cx, yy + 14,
                        cx - 5, yy + 9, cx + 5, yy + 19, cx + 5, yy + 9, cx - 5, yy + 19)
                svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="10" fill="var(--muted)">%s</text>' % (
                    cx, yy + 38, esc((f.get('name') or '').strip('`\'" ').split(' ')[0].strip('`\'"')))
                # How many years they lasted (owner, 2026-12-19: "7y"), from the founding to their death,
                # or for the living to the fort's last record.
                from fortress_live import game_time
                seen = f.get('last_seen') if isinstance(f.get('last_seen'), list) and len(f['last_seen']) == 2 else None
                fin = game_time(d.get('year'), d.get('tick')) if not alive else (game_time(*seen) if seen else t.get('end'))
                if t.get('start') is not None and fin is not None:
                    lasted = fin - t['start']
                    svg += '<text x="%.1f" y="%d" font-size="10" font-weight="600" fill="var(--muted)">%s</text>' % (
                        cx + 12, yy + 18, '%dy' % lasted if lasted >= 1 else '&lt;1y')
        out.append(svg_box('What became of the founders', 'Each fort\'s founding party. Green is still alive; a cross has died. Hover for who they were and how they died.',
                           svg, W, H, '<span><i style="background:var(--good);height:9px;width:9px;border-radius:50%"></i>alive</span>'
                           '<span><i style="background:var(--bad);height:9px;width:9px"></i>died</span>'))

    # 5. Lives gained and lost.
    W, row, L, mid = 900, 34, 200, 0
    most_in = max((len(t['founders']) + t['migrants'] + t['births']) for _, _, t in forts) or 1
    most_out = max((len(t['dead'])) for _, _, t in forts) or 1
    span = W - L - 70
    unit = span / (most_in + most_out)
    zero = L + 28 + most_out * unit
    H = 14 + row * len(forts) + 10
    svg = '<line x1="%.1f" x2="%.1f" y1="6" y2="%d" stroke="var(--muted)"/>' % (zero, zero, H - 6)
    for r, (s, c, t) in enumerate(forts):
        yy = 10 + r * row
        svg += '<text x="%d" y="%d" text-anchor="end" font-size="12" fill="var(--ink)">%s</text>' % (L - 10, yy + 15, esc(s['title']))
        xx = zero
        for label, v, col in (('founders', len(t['founders']), 'var(--accent)'), ('migrants', t['migrants'], '#2f7fb8'), ('born here', t['births'], 'var(--good)')):
            if v:
                svg += '<rect x="%.1f" y="%d" width="%.1f" height="20" fill="%s" opacity=".85"><title>%s: %d %s</title></rect>' % (xx, yy, v * unit, col, esc(s['title']), v, label)
                xx += v * unit
        svg += '<text x="%.1f" y="%d" font-size="11" fill="var(--muted)">%d</text>' % (xx + 4, yy + 15, len(t['founders']) + t['migrants'] + t['births'])
        dead = len(t['dead'])
        if dead:
            svg += '<rect x="%.1f" y="%d" width="%.1f" height="20" fill="var(--bad)" opacity=".8"><title>%s: %d dead or missing</title></rect>' % (zero - dead * unit, yy, dead * unit, esc(s['title']), dead)
            svg += '<text x="%.1f" y="%d" text-anchor="end" font-size="11" fill="var(--bad)">%d</text>' % (zero - dead * unit - 4, yy + 15, dead)
    out.append(svg_box('Lives gained and lost', 'Right of the line: everyone who came to the fort or was born there. Left: the dead and missing.', svg, W, H,
                       '<span><i style="background:var(--accent);height:9px"></i>founders</span><span><i style="background:#2f7fb8;height:9px"></i>migrants</span>'
                       '<span><i style="background:var(--good);height:9px"></i>born here</span><span><i style="background:var(--bad);height:9px"></i>dead or missing</span>'))

    # 6. How they died.
    causes = sorted({k for _, _, t in forts for k in t['causes']}, key=lambda k: -sum(t['causes'].count(k) for _, _, t in forts))
    if causes:
        most = max(len(t['causes']) for _, _, t in forts) or 1
        W, row, L = 900, 34, 200
        unit = (W - L - 40) / most
        H = 10 + row * len(forts)
        svg = ''
        for r, (s, c, t) in enumerate(forts):
            yy = 6 + r * row
            svg += '<text x="%d" y="%d" text-anchor="end" font-size="12" fill="var(--ink)">%s</text>' % (L - 10, yy + 15, esc(s['title']))
            xx = L
            for k in causes:
                v = t['causes'].count(k)
                if v:
                    svg += '<rect x="%.1f" y="%d" width="%.1f" height="20" fill="%s"><title>%s: %d %s</title></rect>' % (
                        xx, yy, v * unit, CAUSE_COLORS.get(k, '#6f655c'), esc(s['title']), v, esc(k))
                    xx += v * unit
            if not t['causes']:
                svg += '<text x="%d" y="%d" font-size="11" fill="var(--muted)">nobody has died</text>' % (L, yy + 15)
        key = ''.join('<span><i style="background:%s;height:9px"></i>%s</span>' % (CAUSE_COLORS.get(k, '#6f655c'), esc(k)) for k in causes)
        out.append(svg_box('How they died', 'Every death in each fort, by its cause.', svg, W, H, key))

    # 7. Families.
    W, H, L, B, T = 900, 220, 48, 36, 12
    most = nice(max([t['marriages'] for _, _, t in forts] + [t['births'] for _, _, t in forts] + [1]))
    group = (W - L - 20) / len(forts)
    bw = min(40, group / 3)
    y = lambda v: H - B - v / most * (H - T - B)
    svg = ''
    for k in range(5):
        v = most * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%g</text>' % (
            L, W - 20, y(v), y(v), L - 6, y(v) + 4, v)
    for i, (s, c, t) in enumerate(forts):
        gx = L + i * group + group / 2
        for j, (label, v, col) in enumerate((('marriages', t['marriages'], '#b08a1e'), ('children born', t['births'], 'var(--good)'))):
            bx = gx - bw - 2 + j * (bw + 4)
            svg += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" opacity=".85"><title>%s: %d %s</title></rect>' % (
                bx, y(v), bw, y(0) - y(v), col, esc(s['title']), v, label)
            svg += '<text x="%.1f" y="%.1f" text-anchor="middle" font-size="11" fill="var(--muted)">%d</text>' % (bx + bw / 2, y(v) - 4, v)
        svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--ink)">%s</text>' % (gx, H - 14, esc(s['title']))
    out.append(svg_box('Families', 'Marriages and children born in each fort.', svg, W, H,
                       '<span><i style="background:#b08a1e;height:9px"></i>marriages</span><span><i style="background:var(--good);height:9px"></i>children born</span>'))

    # 8. Treasures.
    tre = []
    for s, color, t in forts:
        if t['start'] is None or not t['treasures']:
            continue
        pts, n = [(0, 0)], 0
        for g in t['treasures']:
            n += 1
            pts.append((max(0, g - t['start']), n))
        pts.append((max(0, t['end'] - t['start']), n))
        tre.append((s['title'], color, pts))
    if tre:
        out.append(line_chart(tre, 'Treasures', 'Artifacts and books made in each fort, piling up over the years since its founding.'))
    elif forts:
        out.append(svg_box('Treasures', 'No fort has made an artifact or a book yet.', '', 900, 10))
    # Never again a fort silently missing from a chart: name any gap on the page and in the log.
    gaps = []
    for s, color, t in forts:
        missing = [what for what, bad in (('its founding', t['start'] is None), ('its founders', not t['founders']),
                                          ('its stores', not t['stock'])) if bad]
        if missing:
            gaps.append('%s (%s)' % (s['title'], ', '.join(missing)))
    if gaps:
        print('chart data missing: ' + '; '.join(gaps))
        out.append('<p class="meta chartgap">Some of the record is missing, so these forts are left out of some charts: %s.</p>'
                   % esc('; '.join(gaps)))
    return ''.join(x for x in out if x)
