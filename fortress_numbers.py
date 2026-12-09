"""The hold in numbers: wealth, foes and their fates, crime and justice (owner, 2026-12-09: "Add
graphs for fort wealth, and kills against appearances of forgotten beasts, enemies and sieges. Also
track how crimes and how many are being solved and convicted and interrogated").

The live-page syncer reads three read-only observers every half hour (`collect`):
  wealth_observe.lua  -> <fort>/wealth.jsonl  (the game's own wealth count: total, buildings,
                                               furniture, weapons, armour, other, imported, exported)
  kills_observe.lua   -> <fort>/kills.json    (every death at the fort: who died, by whose hand)
  justice_observe.lua -> <fort>/justice.json  (every crime the fort has on record)
and `charts(directories)` draws them for the charts page.

Fair play, as everywhere: only what the dwarves know. A death by drained blood has no known
killer; a crime counts only once discovered; "solved" means the fort accused someone, never the
game's secret culprit.
"""
import json
import time
from pathlib import Path

YEAR, SEASON = 403200, 100800
COLOURS = {'total': '#6b3fa0', 'architecture': '#2f7fb8', 'furniture': '#b08a1e', 'arms': '#a33d5c', 'other': '#5d8a3a',
           'imported': '#3a8f8f', 'exported': '#c0612b'}


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def read_jsonl(path):
    rows = []
    try:
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return rows


def esc(v):
    import html
    return html.escape(str(v if v is not None else ''), quote=True)


# ---------------------------------------------------------------- collecting

def collect(fort, info):
    """Run the three observers for the fort being played (fortress_live.Fort)."""
    done = []
    wealth = fort.observe_script(info, 'wealth_observe.lua', 'WEALTH_RESULT:')
    if wealth.get('status') == 'observed' and wealth.get('wealth'):
        rows = read_jsonl(fort.dir / 'wealth.jsonl')
        last = rows[-1] if rows else {}
        if (last.get('year'), (last.get('tick') or 0) // 8400) != (wealth['year'], wealth['tick'] // 8400):
            with open(fort.dir / 'wealth.jsonl', 'a', encoding='utf-8') as f:
                f.write(json.dumps({'time': time.time(), 'year': wealth['year'], 'tick': wealth['tick'],
                                    **wealth['wealth']}) + '\n')
        done.append('wealth')
    kills = fort.observe_script(info, 'kills_observe.lua', 'KILLS_RESULT:')
    if kills.get('status') == 'observed':
        kills['taken'] = time.time()
        (fort.dir / 'kills.json').write_text(json.dumps(kills), encoding='utf-8')
        done.append('kills')
    justice = fort.observe_script(info, 'justice_observe.lua', 'JUSTICE_RESULT:')
    if justice.get('status') == 'observed':
        justice['taken'] = time.time()
        (fort.dir / 'justice.json').write_text(json.dumps(justice), encoding='utf-8')
        done.append('justice')
    return done


# ---------------------------------------------------------------- drawing

def nice(v):
    if v <= 0:
        return 1
    p = 10 ** (len(str(int(v))) - 1)
    return next(m * p for m in (1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10) if m * p >= v)


def box(title, note, svg, w, h, key):
    return ('<div class="cchart"><h4>%s</h4>%s<svg viewBox="0 0 %d %d">%s</svg><div class="ckey">%s</div></div>') % (
        esc(title), '<p class="meta">%s</p>' % note if note else '', w, h, svg, key)


def bars(groups, series, title, note=''):
    """groups: [label]; series: [(name, colour, [value per group])]. Bars side by side per group."""
    if not groups or not series:
        return ''
    W, H, L, R, T, B = 900, 260, 44, 12, 12, 30
    top = nice(max([max(v) for _, _, v in series] + [1]))
    gw = (W - L - R) / len(groups)
    bw = max(3, min(22, (gw - 10) / len(series)))
    y = lambda v: H - B - v / top * (H - T - B)
    svg = ''
    for k in range(5):
        v = top * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%g</text>' % (
            L, W - R, y(v), y(v), L - 6, y(v) + 4, v)
    for gi, label in enumerate(groups):
        x0 = L + gi * gw + (gw - bw * len(series)) / 2
        for si, (name, colour, values) in enumerate(series):
            v = values[gi]
            if v:
                svg += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"><title>%s, %s: %s</title></rect>' % (
                    x0 + si * bw, y(v), bw - 1, H - B - y(v), colour, esc(label), esc(name), v)
        svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%s</text>' % (L + gi * gw + gw / 2, H - 10, esc(label))
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _ in series)
    return box(title, note, svg, W, H, key)


def lines(series, title, note='', fmt=lambda v: '%g' % v):
    """series: [(name, colour, [(year as a number, value)])]."""
    series = [s for s in series if len(s[2]) >= 2]
    if not series:
        return ''
    W, H, L, R, T, B = 900, 260, 64, 12, 12, 30
    xs = [a for _, _, pts in series for a, _ in pts]
    x0, x1 = min(xs), max(xs)
    if x1 - x0 < 1e-6:
        x1 = x0 + 1
    top = nice(max(b for _, _, pts in series for _, b in pts))
    x = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    y = lambda v: H - B - v / top * (H - T - B)
    svg = ''
    for k in range(5):
        v = top * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%s</text>' % (
            L, W - R, y(v), y(v), L - 6, y(v) + 4, esc(fmt(v)))
    step = 0.25 if x1 - x0 <= 2 else 1
    q = (int(x0 / step) + 1) * step
    while q <= x1:
        whole = abs(q - round(q)) < 1e-9
        svg += '<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--line)"%s/>' % (x(q), x(q), T, H - B, '' if whole else ' stroke-dasharray="2 4"')
        label = ('year %d' % round(q)) if whole else ('%s %d' % (('spring', 'summer', 'autumn', 'winter')[int(round((q % 1) * 4)) % 4], int(q)))
        svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%s</text>' % (x(q), H - 10, esc(label))
        q += step
    for name, colour, pts in series:
        d = ' '.join(('M' if i == 0 else 'L') + '%.1f %.1f' % (x(a), y(b)) for i, (a, b) in enumerate(pts))
        svg += '<path d="%s" fill="none" stroke="%s" stroke-width="2"><title>%s</title></path>' % (d, colour, esc(name))
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _ in series)
    return box(title, note, svg, W, H, key)


def wealth_chart(directory):
    rows = read_jsonl(Path(directory) / 'wealth.jsonl')
    if len(rows) < 2:
        return ('<div class="cchart"><h4>The hold&rsquo;s wealth</h4><p class="meta">Counting began on 9 December 2026; '
                'the line appears once there are two readings.</p></div>') if rows else ''
    t = lambda r: r['year'] + r['tick'] / YEAR
    series = [('Everything the hold owns', COLOURS['total'], [(t(r), r.get('total', 0)) for r in rows]),
              ('Buildings and rooms', COLOURS['architecture'], [(t(r), r.get('architecture', 0)) for r in rows]),
              ('Furniture', COLOURS['furniture'], [(t(r), r.get('furniture', 0)) for r in rows]),
              ('Weapons and armour', COLOURS['arms'], [(t(r), r.get('weapons', 0) + r.get('armor', 0)) for r in rows]),
              ('Brought in by trade', COLOURS['imported'], [(t(r), r.get('imported', 0)) for r in rows]),
              ('Sent away by trade', COLOURS['exported'], [(t(r), r.get('exported', 0)) for r in rows])]
    last = rows[-1]
    return lines(series, 'The hold’s wealth', 'As the game counts it, in its coin (&#9788;). Now %s in all.' % format(last.get('total', 0), ','),
                 fmt=lambda v: format(int(v), ','))


def foes_chart(directory):
    directory = Path(directory)
    kills = (read_json(directory / 'kills.json', {}) or {}).get('deaths') or []
    beasts = ((read_json(directory / 'beasts.json', {}) or {}).get('known') or {}).values()
    saga = read_json(directory / 'saga.json', {}) or {}
    years = sorted({d['year'] for d in kills if d.get('year') is not None} |
                   {b.get('year') for b in saga.get('beats') or [] if b.get('year') is not None})
    if not years:
        return ''
    foes = ('enemy', 'undead', 'forgotten beast', 'great beast')
    count = lambda pred: [sum(1 for d in kills if d.get('year') == y and pred(d)) for y in years]
    slain = count(lambda d: d['victim'] in ('enemy', 'undead') and d['killer'] == 'ours')
    lost = count(lambda d: d['victim'] == 'ours' and d['killer'] in foes)
    try:
        from fortress_grave import moments
        attacks = [m for m in moments(saga.get('beats') or []) if m['key'] == 'siege']
    except Exception:
        attacks = []
    sieges = [sum(1 for m in attacks if m['year'] == y) for y in years]
    came = [sum(1 for b in beasts if b.get('kind') == 'forgotten beast' and (b.get('first_seen') or {}).get('year') == y)
            for y in years]
    beasts_slain = count(lambda d: d['victim'] == 'forgotten beast')
    labels = ['year %d' % y for y in years]
    return (bars(labels, [
        ('Sieges and ambushes', '#7a6a58', sieges),
        ('Forgotten beasts that came', '#6b3fa0', came),
        ('Forgotten beasts slain', '#b08a1e', beasts_slain)],
        'What came against the hold, year by year',
        'Each siege or ambush the hold lived through, and each forgotten beast that came up out of the depths.') +
        bars(labels, [
            ('Enemies and walking dead slain by our dwarves', '#2f7fb8', slain),
            ('Our dwarves killed by foes', '#a33d5c', lost)],
            'Kills and losses, year by year',
            'From the game&rsquo;s record of every death at the hold. A death by drained blood is counted for no side.'))


def justice_charts(directory):
    data = read_json(Path(directory) / 'justice.json', {}) or {}
    crimes = [c for c in data.get('crimes') or [] if 'discovered' in (c.get('flags') or [])]  # Only what the fort knows of.
    if not crimes:
        return ''
    year = lambda c: c.get('discovered_year') if (c.get('discovered_year') or -1) >= 0 else c.get('year')
    years = sorted({year(c) for c in crimes if year(c) is not None})
    per = lambda pred: [sum(1 for c in crimes if year(c) == y and pred(c)) for y in years]
    chart = bars(['year %d' % y for y in years], [
        ('Crimes discovered', '#7a6a58', per(lambda c: True)),
        ('Witnesses heard or reports taken', '#3a8f8f', per(lambda c: (c.get('reports') or 0) + (c.get('witnesses') or 0)
                                                      + (c.get('counterintelligence') or 0) > 0)),
        ('Solved: someone accused', '#2f7fb8', per(lambda c: (c.get('accused') or -1) >= 0)),
        ('Convicted and sentenced', '#5d8a3a', per(lambda c: 'sentenced' in (c.get('flags') or []))),
        ('Murders still unsolved', '#a33d5c', per(lambda c: c.get('kind') == 'Murder' and (c.get('accused') or -1) < 0))],
        'Crime and justice, year by year', 'Crimes the hold has found out about, by the year they came to light. '
        '&ldquo;Solved&rdquo; means the hold accused someone; the true culprit of an unsolved crime is not known to the dwarves.')
    kinds = {}
    for c in crimes:
        row = kinds.setdefault(c.get('kind') or 'Other', [0, 0, 0])
        row[0] += 1
        row[1] += (c.get('accused') or -1) >= 0
        row[2] += 'sentenced' in (c.get('flags') or [])
    import re
    table = ''.join('<tr><td>%s</td><td class="n">%d</td><td class="n">%d</td><td class="n">%d</td></tr>' % (
        esc(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', k).lower().capitalize()), n, s, v)
        for k, (n, s, v) in sorted(kinds.items(), key=lambda kv: -kv[1][0]))
    waiting = sum(1 for c in crimes if 'needs_trial' in (c.get('flags') or []))
    return chart + ('<div class="cchart"><h4>The book of crimes</h4><p class="meta">%d found out in all, %d still waiting for '
                    'a trial, %d punishments under way.</p><table class="cmp"><tr><th>Crime</th><th>Found out</th>'
                    '<th>Solved</th><th>Convicted</th></tr>%s</table></div>') % (
        len(crimes), waiting, data.get('punishments') or 0, table)


def charts(directories):
    """The new charts for the fort being played (the newest)."""
    if not directories:
        return ''
    d = directories[0]
    parts = [wealth_chart(d), foes_chart(d), justice_charts(d)]
    body = ''.join(p for p in parts if p)
    return ('<h2 id="numbers">The hold in numbers</h2>' + body) if body else ''
