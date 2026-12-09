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
    if record_trades(fort.dir):  # Who does what, for the trades over time.
        done.append('trades')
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
    questioned = {}
    try:  # The guard's interrogations (the harness's interrogation reports), by the year they took place.
        import fortress_desk
        questioned = fortress_desk.interrogations_by_year(directory)
    except Exception:
        pass
    chart = bars(['year %d' % y for y in years], [
        ('Crimes discovered', '#7a6a58', per(lambda c: True)),
        ('Suspects questioned by the guard', '#b08a1e', [questioned.get(y, 0) for y in years]),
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


# ---------------------------------------------------------------- the people of the hold
# (owner, 2026-12-09: "Do number 2 and 3 and 4 and 6": who does what, the friendships, the age
# pyramid with born against arrived, and how long dwarves live here.)

TRADES = (  # Each trade family, and the words its professions contain.
    ('Children', '#c8a96a', ('child', 'baby')),
    ('Leaders and officers', '#6b3fa0', ('mayor', 'manager', 'bookkeeper', 'broker', 'commander', 'captain', 'sheriff',
                                         'hammerer', 'baron', 'count', 'duke', 'king', 'queen', 'liaison', 'clerk', 'administrator')),
    ('Healers', '#c0612b', ('doctor', 'surgeon', 'diagnos', 'suturer', 'bone setter', 'chief medical')),
    ('Soldiers', '#a33d5c', ('axe', 'spear', 'sword', 'marks', 'hammerdwarf', 'mace', 'recruit', 'wrestler', 'lasher', 'pike',
                             'lord', 'champion', 'siege operator', 'hunter', 'crossbow', 'bowman', 'master')),
    ('Miners and stoneworkers', '#7a6a58', ('miner', 'stonecutter', 'stoneworker', 'mason', 'engraver', 'stone carver')),
    ('Smiths and furnaces', '#5a5a6e', ('smith', 'furnace', 'smelter', 'armorer', 'metal', 'glassmaker', 'potash', 'wax')),
    ('Craftsdwarves', '#2f7fb8', ('craft', 'carver', 'jeweler', 'gem', 'carpenter', 'bowyer', 'mechanic', 'potter', 'clothier',
                                  'weaver', 'tanner', 'leather', 'dyer', 'spinner', 'woodcutter', 'woodworker')),
    ('Food and farms', '#5d8a3a', ('planter', 'farmer', 'brewer', 'cook', 'butcher', 'fish', 'thresher', 'miller', 'herbalist',
                                   'cheese', 'milker', 'shearer', 'presser', 'animal', 'gelder', 'trapper', 'beekeeper')),
    ('Scholars and artists', '#3a8f8f', ('scholar', 'poet', 'bard', 'dancer', 'musician', 'scribe', 'philosopher', 'historian',
                                         'mathematician', 'astronomer', 'chemist', 'geographer', 'naturalist', 'librarian')),
    ('Peasants and others', '#9a9a8c', ()),
)
LEVELS = (('dabbling to skilled', 0, '#d9cdb4'), ('proficient to professional', 5, '#a9b98a'),
          ('accomplished to grand master', 10, '#5d8a3a'), ('legendary', 15, '#2d4f1e'))  # The game's own skill names.


def trade(profession):
    p = str(profession or '').lower()
    for name, colour, words in TRADES:
        if any(w in p for w in words):
            return name
    return 'Peasants and others'


def best(person):
    return max([s.get('rating') or 0 for s in person.get('skills') or []] + [0])


def level(rating):
    return [name for name, low, _ in LEVELS if rating >= low][-1]


def record_trades(directory, saga=None):
    """One reading of who does what, for the line over time (<fort>/trades.jsonl)."""
    directory = Path(directory)
    saga = saga if saga is not None else (read_json(directory / 'saga.json', {}) or {})
    alive = [p for p in (saga.get('cast') or {}).values() if p.get('alive')]
    if not alive:
        return None
    counts = {}
    for p in alive:
        counts[trade(p.get('profession'))] = counts.get(trade(p.get('profession')), 0) + 1
    rows = read_jsonl(directory / 'trades.jsonl')
    year, tick = max(tuple(p.get('last_seen') or (0, 0)) for p in alive)
    if rows and (rows[-1].get('year'), rows[-1].get('tick', 0) // 8400) == (year, tick // 8400):
        return None
    row = {'time': time.time(), 'year': year, 'tick': tick, 'trades': counts,
           'levels': {name: sum(1 for p in alive if level(best(p)) == name) for name, _, _ in LEVELS}}
    with open(directory / 'trades.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(row) + '\n')
    return row


def stacked(groups, series, title, note=''):
    """Horizontal bars, one per group, split into the series: [(name, colour, [value per group])]."""
    if not groups:
        return ''
    W, L, R, row, T = 900, 190, 60, 22, 6
    H = T + row * len(groups) + 8
    top = max(sum(v[i] for _, _, v in series) for i in range(len(groups))) or 1
    svg = ''
    for gi, label in enumerate(groups):
        y0 = T + gi * row
        svg += '<text x="%d" y="%.1f" text-anchor="end" font-size="12" fill="var(--ink,#333)">%s</text>' % (L - 8, y0 + 14, esc(label))
        x = L
        total = 0
        for name, colour, values in series:
            v = values[gi]
            if v:
                w = v / top * (W - L - R)
                svg += '<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="%s"><title>%s, %s: %s</title></rect>' % (
                    x, y0 + 2, w, row - 6, colour, esc(label), esc(name), v)
                x += w
                total += v
        svg += '<text x="%.1f" y="%.1f" font-size="11" fill="var(--muted)">%d</text>' % (x + 6, y0 + 14, total)
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _ in series)
    return box(title, note, svg, W, H, key)


def trades_charts(directory):
    saga = read_json(Path(directory) / 'saga.json', {}) or {}
    alive = [p for p in (saga.get('cast') or {}).values() if p.get('alive')]
    if not alive:
        return ''
    names = [n for n, _, _ in TRADES if any(trade(p.get('profession')) == n for p in alive)]
    series = [(lv, colour, [sum(1 for p in alive if trade(p.get('profession')) == n and level(best(p)) == lv) for n in names])
              for lv, _, colour in LEVELS]
    now = stacked(names, series, 'Who does what, and how well',
                  'Every dwarf of the hold by trade, shaded by the game&rsquo;s rank of their best skill.')
    rows = read_jsonl(Path(directory) / 'trades.jsonl')
    over = ''
    if len(rows) >= 2:
        t = lambda r: r['year'] + r['tick'] / YEAR
        over = lines([(n, c, [(t(r), (r.get('trades') or {}).get(n, 0)) for r in rows]) for n, c, _ in TRADES
                      if any((r.get('trades') or {}).get(n) for r in rows)], 'The trades over time',
                     'How many dwarves follow each trade, at each reading.')
    elif rows:
        over = ('<div class="cchart"><h4>The trades over time</h4><p class="meta">Counting began on 9 December 2026; '
                'the lines appear with the second reading.</p></div>')
    return now + over


def friendship_web(directory):
    """Who counts whom a friend, and who holds a grudge: a web of the living."""
    import math
    import random
    directory = Path(directory)
    people = (read_json(directory / 'people.json', {}) or {}).get('people') or {}
    saga = read_json(directory / 'saga.json', {}) or {}
    cast = {str(k): v for k, v in (saga.get('cast') or {}).items() if v.get('alive')}
    edges = {}
    for uid, row in people.items():
        if uid not in cast:
            continue
        for kind in ('friends', 'grudges'):
            for f in row.get(kind) or []:
                other = str(f.get('unit_id'))
                if other in cast and other != uid:
                    key = tuple(sorted((uid, other)))
                    if kind == 'grudges' or key not in edges:
                        edges[key] = 'grudge' if kind == 'grudges' else ('close' if (f.get('love') or 0) >= 90 else 'friend')
    nodes = sorted({u for e in edges for u in e})
    if len(nodes) < 3:
        return ''
    W, H = 900, 640
    r = random.Random(7)
    pos = {u: [r.uniform(60, W - 60), r.uniform(40, H - 40)] for u in nodes}
    k = math.sqrt(W * H / len(nodes)) * 0.45
    for step in range(300):  # A small force layout: friends pull together, everyone pushes apart, the middle holds.
        temp = 24 * (1 - step / 300) + 0.5
        move = {u: [0.0, 0.0] for u in nodes}
        for u in nodes:  # Gravity towards the middle, so loose groups do not drift to the edges.
            move[u][0] += (W / 2 - pos[u][0]) * 0.06 * k / 40
            move[u][1] += (H / 2 - pos[u][1]) * 0.09 * k / 40
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                d = math.hypot(dx, dy) or 0.01
                f = k * k / d
                move[a][0] += dx / d * f; move[a][1] += dy / d * f
                move[b][0] -= dx / d * f; move[b][1] -= dy / d * f
        for (a, b), kind in edges.items():
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            d = math.hypot(dx, dy) or 0.01
            f = d * d / k * (0.3 if kind == 'grudge' else 1.0)
            move[a][0] -= dx / d * f; move[a][1] -= dy / d * f
            move[b][0] += dx / d * f; move[b][1] += dy / d * f
        for u in nodes:
            dx, dy = move[u]
            d = math.hypot(dx, dy) or 0.01
            pos[u][0] = min(W - 30, max(30, pos[u][0] + dx / d * min(d, temp)))
            pos[u][1] = min(H - 20, max(20, pos[u][1] + dy / d * min(d, temp)))
    colour = {n: c for n, c, _ in TRADES}
    degree = {u: 0 for u in nodes}
    for a, b in edges:
        degree[a] += 1
        degree[b] += 1
    svg = ''
    style = {'friend': ('#8fae7a', '1', ''), 'close': ('#3f7a2f', '1.8', ''), 'grudge': ('#b03a3a', '1.6', ' stroke-dasharray="4 3"')}
    for (a, b), kind in sorted(edges.items(), key=lambda e: e[1] == 'grudge'):
        c, w, dash = style[kind]
        svg += '<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="%s" opacity=".7"%s/>' % (
            pos[a][0], pos[a][1], pos[b][0], pos[b][1], c, w, dash)
    folder = directory.name
    for u in nodes:
        p = cast[u]
        rad = 3 + min(7, degree[u] * 0.6)
        name = str(p.get('name') or '')
        svg += ('<a href="%s/live-history.html#cast-%s"><circle cx="%.0f" cy="%.0f" r="%.1f" fill="%s" stroke="var(--card,#fff)">'
                '<title>%s, %s: %d bonds</title></circle></a>') % (
            esc(folder), esc(u), pos[u][0], pos[u][1], rad, colour.get(trade(p.get('profession')), '#999'),
            esc(name), esc(str(p.get('profession') or '').lower()), degree[u])
        if degree[u] >= 8:
            svg += '<text x="%.0f" y="%.0f" font-size="10" text-anchor="middle" fill="var(--muted)">%s</text>' % (
                pos[u][0], pos[u][1] - rad - 3, esc(name.split(' ')[0]))
    grudges = sum(1 for v in edges.values() if v == 'grudge')
    key = ('<span><i style="background:#3f7a2f"></i>close friends</span><span><i style="background:#8fae7a"></i>friends</span>'
           '<span><i style="background:#b03a3a"></i>grudges</span>' +
           ''.join('<span><i style="background:%s;border-radius:50%%"></i>%s</span>' % (c, esc(n)) for n, c, _ in TRADES
                   if any(trade(cast[u].get('profession')) == n for u in nodes)))
    return box('Friends and grudges', '%d dwarves, %d friendships and %d grudges, from how the game counts each dwarf&rsquo;s '
               'affection and trust for another. Larger dots have more bonds; click a dot for that dwarf&rsquo;s page.' % (
                   len(nodes), len(edges) - grudges, grudges), svg, W, H, key)


def age_pyramid(directory):
    """The living by age and sex, and each year's newcomers: born here or arrived."""
    directory = Path(directory)
    saga = read_json(directory / 'saga.json', {}) or {}
    cast = saga.get('cast') or {}
    try:
        from fortress_grave import masked
    except Exception:
        masked = lambda t: t
    alive = [p for p in cast.values() if p.get('alive') and p.get('age') is not None
             and masked(p.get('name') or '') == (p.get('name') or '')]  # A hidden curse fakes its age: left out.
    if not alive:
        return ''
    bands = [(0, 12, 'children, under 12'), (12, 20, '12 to 19'), (20, 40, '20 to 39'), (40, 60, '40 to 59'),
             (60, 80, '60 to 79'), (80, 100, '80 to 99'), (100, 1000, '100 and over')]
    W, H, mid, row, T = 900, 30 + 26 * len(bands), 450, 26, 10
    count = lambda sex, lo, hi: sum(1 for p in alive if p.get('sex') == sex and lo <= p['age'] < hi)
    top = max([count(s, lo, hi) for s in ('female', 'male') for lo, hi, _ in bands] + [1])
    scale = (mid - 120) / top
    svg = ''
    for i, (lo, hi, label) in enumerate(reversed(bands)):
        y0 = T + i * row
        f, m = count('female', lo, hi), count('male', lo, hi)
        svg += '<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="#b0608a"><title>%s: %d women</title></rect>' % (
            mid - 50 - f * scale, y0, f * scale, row - 6, esc(label), f)
        svg += '<rect x="%d" y="%d" width="%.1f" height="%d" fill="#2f7fb8"><title>%s: %d men</title></rect>' % (
            mid + 50, y0, m * scale, row - 6, esc(label), m)
        svg += '<text x="%d" y="%d" text-anchor="middle" font-size="11" fill="var(--muted)">%s</text>' % (mid, y0 + 14, esc(label.split(',')[0]))
        if f:
            svg += '<text x="%.1f" y="%d" text-anchor="end" font-size="11" fill="var(--muted)">%d</text>' % (mid - 54 - f * scale, y0 + 14, f)
        if m:
            svg += '<text x="%.1f" y="%d" font-size="11" fill="var(--muted)">%d</text>' % (mid + 54 + m * scale, y0 + 14, m)
    pyramid = box('The hold by age', 'Every living dwarf by age: women to the left, men to the right.', svg, W, T + row * len(bands) + 4,
                  '<span><i style="background:#b0608a"></i>women</span><span><i style="background:#2f7fb8"></i>men</span>')
    # Born here or come from elsewhere, year by year.
    now_year = max([tuple(p.get('last_seen') or (0, 0))[0] for p in cast.values()] + [0])
    founded = min([tuple(p.get('first_seen') or (9999, 0))[0] for p in cast.values()] + [now_year])
    born, came = {}, {}
    for p in cast.values():
        first = (p.get('first_seen') or [None])[0]
        if first is None:
            continue
        age = p.get('age')
        seen = ((p.get('death') or {}).get('year') if p.get('death') else None) or (p.get('last_seen') or p.get('first_seen') or [first])[0]
        # Born here: no older than a year when the hold first knew them, after the founding.
        here = isinstance(age, (int, float)) and age < 170 and first > founded and age - (seen - first) <= 1
        (born if here else came)[first] = (born if here else came).get(first, 0) + 1
    years = sorted(set(born) | set(came))
    flow = bars(['year %d' % y for y in years], [('Born in the hold', '#5d8a3a', [born.get(y, 0) for y in years]),
                                                 ('Came from elsewhere', '#2f7fb8', [came.get(y, 0) for y in years])],
                'Born here or come from elsewhere',
                'Each dwarf by the year the hold first knew them. The founders came in the first year.')
    return pyramid + flow


CAUSES = (('SUFFOCATE', 'suffocated', '#7b4fa3'), ('DRAIN_BLOOD', 'found drained of blood', '#4a1414'),
          ('STRUCK_DOWN', 'struck down', '#a33d5c'), ('BLEED', 'bled out', '#c0612b'), ('THIRST', 'thirst', '#2f7fb8'),
          ('INFECTION', 'infection', '#7a6a58'), ('HUNGER', 'hunger', '#b08a1e'), ('OLD_AGE', 'old age', '#5d8a3a'))


def lifespans(directory):
    """How long the dead lived here, from first sight to death, by how they died."""
    saga = read_json(Path(directory) / 'saga.json', {}) or {}
    dead = [p for p in (saga.get('cast') or {}).values() if p.get('death') and p.get('first_seen')]
    if not dead:
        return ''
    spans = (('under a season', 0, 0.25), ('a season to a year', 0.25, 1), ('1 to 2 years', 1, 2), ('2 to 4 years', 2, 4),
             ('4 to 8 years', 4, 8), ('8 years or more', 8, 1000))
    stay = lambda p: ((p['death'].get('year') or 0) + (p['death'].get('tick') or 0) / YEAR) - (p['first_seen'][0] + p['first_seen'][1] / YEAR)
    known = {c for c, _, _ in CAUSES}
    cause = lambda p: str(p['death'].get('cause') or '').upper() if str(p['death'].get('cause') or '').upper() in known else 'OTHER'
    series = [(words, colour, [sum(1 for p in dead if cause(p) == code and lo <= stay(p) < hi) for _, lo, hi in spans])
              for code, words, colour in CAUSES + (('OTHER', 'other causes', '#9a9a8c'),)]
    series = [s for s in series if sum(s[2])]
    chart = stacked([s[0] for s in spans], series, 'How long the dead lived here',
                    'From the day the hold first knew them to the day they died, by how they died.')
    rows = ''
    for code, words, colour in CAUSES + (('OTHER', 'other causes', '#9a9a8c'),):
        group = [stay(p) for p in dead if cause(p) == code]
        if group:
            group.sort()
            rows += '<tr><td><i style="display:inline-block;width:10px;height:10px;background:%s"></i> %s</td><td class="n">%d</td><td class="n">%.1f years</td><td class="n">%.1f years</td></tr>' % (
                colour, esc(words), len(group), group[len(group) // 2], sum(group) / len(group))
    return chart + ('<div class="cchart"><h4>Time in the hold, by cause of death</h4><table class="cmp"><tr><th>How they died</th>'
                    '<th>Dead</th><th>Middle stay</th><th>Average stay</th></tr>%s</table></div>') % rows


def deaths_over_time(directory):
    """What kills the dwarves, year by year: one line for each cause (owner, 2026-12-09)."""
    saga = read_json(Path(directory) / 'saga.json', {}) or {}
    dead = [p for p in (saga.get('cast') or {}).values() if (p.get('death') or {}).get('year') is not None]
    if not dead:
        return ''
    known = {c for c, _, _ in CAUSES}
    cause = lambda p: str(p['death'].get('cause') or '').upper() if str(p['death'].get('cause') or '').upper() in known else 'OTHER'
    first = min([tuple(p.get('first_seen') or (9999, 0))[0] for p in (saga.get('cast') or {}).values()] +
                [min(p['death']['year'] for p in dead)])
    last = max([tuple(p.get('last_seen') or (0, 0))[0] for p in (saga.get('cast') or {}).values()] +
               [max(p['death']['year'] for p in dead)])
    years = list(range(first, last + 1))
    series = []
    for code, words, colour in CAUSES + (('OTHER', 'other causes', '#9a9a8c'),):
        counts = [sum(1 for p in dead if cause(p) == code and p['death']['year'] == y) for y in years]
        if sum(counts):
            series.append(('%s (%d)' % (words, sum(counts)), colour, [(y + 0.5, n) for y, n in zip(years, counts)]))
    return lines(series, 'What the dwarves die of, year by year',
                 'Deaths in each year of the hold, one line for each cause. Hover a line for its cause.',
                 fmt=lambda v: '%g' % v)


def people_charts(directories):
    if not directories:
        return ''
    d = directories[0]
    parts = []
    for part in (trades_charts, friendship_web, age_pyramid, deaths_over_time, lifespans):
        try:
            parts.append(part(d))
        except Exception as exc:
            print('%s skipped: %s' % (part.__name__, exc))
    body = ''.join(p for p in parts if p)
    return ('<h2 id="people">The people of the hold</h2>' + body) if body else ''
