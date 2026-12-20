"""The hold in its world: a map, the peoples, the artifacts, the wars, and fuller dwarf pages
(owner, 2026-12-11: "implement your plan, 1-8", ideas borrowed from BenLubar/weblegends and built
our own way, on our own read-only observer).

world_observe.lua (read only) gives <fort>/world.json: the world map by kind of land, its age, every
site and civilization (with how each stands with ours), the hold's artifacts, and each dwarf's posts,
squads, gods, masters, apprentices, pets and kills. This module turns that and the fort's own records
(history.jsonl, kills.json, saga.json, pictures.jsonl, legends.json, trades and the stories) into:

  1. Dwarf Civilization World.html      the map of the world around the hold, the age, the peoples
  2. fuller dwarf pages                  (cast() extras: `lore`), with
  7. an infobox on each                  (live_template.html draws it)
  3. the peoples                         (on the world page, one card each, #civ-<id>)
  4. Dwarf Civilization Artifacts.html   #art-<id>
  5. Dwarf Civilization Wars.html        one section per siege or beast, #war-<year>-<tick>
  6. the world's age beside the council's own names for the hold's years (world page)
  8. links: names in the stories link to the dwarf, artifact, people or war (linkify)

Fair play, as everywhere: only what the dwarves know. Sites shown are only those of peoples the hold
has dealings with (its own, and those its civilization is at war or peace with); every page passes
through fortress_grave.public() (masks, drained-blood killers, plain death words); a dwarf going by a
name not their own shows nothing of their own life but their posts and squads here.
"""
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from fortress_site import MONTHS, esc, fold, read_json, read_jsonl

WORLD_PAGE = 'Dwarf Civilization World.html'
ARTIFACTS_PAGE = 'Dwarf Civilization Artifacts.html'
WARS_PAGE = 'Dwarf Civilization Wars.html'
PEOPLE_PAGE = 'live-history.html'
DAY = 1200
YEAR = 403200


def when(year, tick):
    if year is None:
        return ''
    if tick is None:
        return 'year %s' % year
    tick = int(tick)
    return '%d %s, year %s' % (tick % 33600 // DAY + 1, MONTHS[min(11, tick // 33600)], year)


def stamp(year, tick):
    return int(year or 0) * YEAR + int(tick or 0)


def public(text):
    try:
        from fortress_grave import public as fair
        return fair(text)
    except Exception:
        return text


def shown(name):
    """The name the hold knows someone by (a mask stays on until the dwarves find out)."""
    try:
        from fortress_grave import masked
        return masked(name or '')
    except Exception:
        return name or ''


def is_masked(name):
    return bool(name) and shown(name) != name


# ---------------------------------------------------------------- storing what the observer saw

def store(directory, found):
    """<fort>/world.json from one world_observe.lua reading. Artifacts once seen stay listed: one
    no longer in the hold is kept, marked gone."""
    directory = Path(directory)
    if found.get('status') != 'observed':
        return None
    old = read_json(directory / 'world.json', {}) or {}
    arts = {str(a['id']): dict(a, here=False) for a in old.get('artifacts') or [] if isinstance(a, dict)}
    for a in found.get('artifacts') or []:
        arts[str(a['id'])] = a
    found['artifacts'] = sorted(arts.values(), key=lambda a: a['id'])
    if found.get('people') == []:
        found['people'] = {}
    import time
    found['taken'] = time.time()
    text = json.dumps(found, ensure_ascii=False)
    temp = directory / 'world.json.tmp'
    temp.write_text(text, encoding='utf-8')
    temp.replace(directory / 'world.json')
    return directory / 'world.json'


# ---------------------------------------------------------------- the dwarves' pages (cast extras)

def person_lore(world, unit_id, name, cast_ids):
    """What a dwarf's page shows beyond the saga: posts, squads, gods, master and apprentices, pets,
    kills, born. Only posts and squads for one going by a name not their own."""
    row = ((world or {}).get('people') or {}).get(str(unit_id))
    if not row:
        return None

    def other(f):
        out = {'name': public(shown(f.get('name') or '')), 'english': f.get('english')}
        if f.get('unit_id') is not None and str(f['unit_id']) in cast_ids:
            out['unit_id'] = f['unit_id']
        if f.get('former'):
            out['former'] = True
        return out

    posts = [{'post': p.get('post'), 'from': p.get('from'), 'to': p.get('to')}
             for p in row.get('posts') or [] if p.get('post') and p.get('ours', True)]
    squads = [{'name': s.get('name'), 'from': s.get('from'), 'to': s.get('to')} for s in row.get('squads') or [] if s.get('name')]
    def once(rows, key):  # The game keeps a former post or squad once per change of office: show it once.
        seen, out = set(), []
        for r in sorted(rows, key=lambda r: (r['from'] or 0, r['to'] or 9999)):
            k = (r[key], r['from'], r['to'])
            if k not in seen:
                seen.add(k)
                out.append(r)
        return out
    posts, squads = once(posts, 'post'), once(squads, 'name')
    out = {'posts': posts, 'squads': squads}
    if is_masked(name):
        return out
    gods = sorted(row.get('gods') or [], key=lambda g: -(g.get('strength') or 0))
    out.update({
        'born': row.get('born'),
        'kills': row.get('kills'),
        'gods': [{'name': g.get('english') or g.get('name'), 'strength': g.get('strength')} for g in gods[:5]],
        'masters': [other(f) for f in row.get('masters') or []],
        'apprentices': [other(f) for f in row.get('apprentices') or []],
        'pets': [{'name': p.get('name') or None, 'race': p.get('race'), 'alive': p.get('alive')} for p in row.get('pets') or []],
    })
    return out


def worship(strength):
    """weblegends' tiers, in words: how much a dwarf holds to a god."""
    if strength is None:
        return 'worships'
    if strength >= 90:
        return 'ardent worshipper'
    if strength >= 50:
        return 'faithful worshipper'
    if strength >= 25:
        return 'worshipper'
    return 'casual worshipper'


# ---------------------------------------------------------------- the peoples the hold knows

def peoples(world, directory):
    """The civilizations shown: ours, and those our civilization is at war or peace with, with the
    hold's own dealings with each (caravans of their race, sieges, wars it remembers)."""
    directory = Path(directory)
    civs = [c for c in (world or {}).get('civs') or [] if c.get('ours') or c.get('stance')]
    caravans = Counter()
    for e in read_jsonl(directory / 'history.jsonl'):
        if e.get('event') == 'caravan_arrived':
            for c in e.get('caravans') or []:
                caravans[str(c.get('race') or '').lower()] += 1
    wars = (read_json(directory / 'legends.json', {}) or {}).get('wars') or []
    for c in civs:
        race = (c.get('race') or '').lower()
        singular = {'dwarves': 'dwarf', 'elves': 'elf'}.get(race, race[:-1] if race.endswith('s') else race)
        c['caravans'] = caravans.get(singular, 0)
        c['wars'] = [w for w in wars if c.get('name') in (w.get('attackers') or []) + (w.get('defenders') or [])
                     or c.get('native') in (w.get('attackers') or []) + (w.get('defenders') or [])]
        c['singular'] = singular
    civs.sort(key=lambda c: (not c.get('ours'), c.get('stance') != 'war', -(c.get('caravans') or 0), c.get('name') or ''))
    return civs


# ---------------------------------------------------------------- the wars: sieges and beasts

def wars(directory):
    """One episode per time the hold saw a threat until it was over (history.jsonl threat_seen and
    threat_over), placed in game time by the series rows, with the deaths in it (kills.json), the
    dwarves who fell (saga.json), the pictures and the stories told of it."""
    directory = Path(directory)
    series = [(r.get('time'), r.get('year'), r.get('tick')) for r in read_jsonl(directory / 'series.jsonl')
              if r.get('time') and r.get('year') is not None]
    series.sort()

    def game(t):
        if not series:
            return None, None
        lo, hi = 0, len(series) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if series[mid][0] < t:
                lo = mid + 1
            else:
                hi = mid
        best = min((series[i] for i in (lo - 1, lo) if 0 <= i < len(series)), key=lambda r: abs(r[0] - t))
        return best[1], best[2]

    episodes, open_ = [], None
    for e in read_jsonl(directory / 'history.jsonl'):
        kind = e.get('event')
        if kind == 'threat_seen':
            if open_ is None:
                open_ = {'start': e['time'], 'end': e['time'], 'threats': []}
                episodes.append(open_)
            open_['end'] = e['time']
            # Fair play: only hosts at the gate and the great beasts the hold plainly saw. A threat seen
            # because it "killed one of ours", or a night creature going by a trade, may be one the
            # dwarves have not found out; those stay off this page.
            open_['threats'] += [t for t in e.get('threats') or [] if t.get('kind') in ('invader', 'great beast') or
                                 (t.get('kind') == 'night creature' and re.search(r',\s*[A-Z][^,]*$', t.get('name') or ''))]
        elif kind == 'threat_over' and open_ is not None:
            open_['end'] = e['time']
            open_ = None
    out = []
    for ep in [e for e in episodes if e['threats']]:
        y0, t0 = game(ep['start'])
        y1, t1 = game(ep['end'])
        if y0 is None:
            continue
        names = []
        for t in ep['threats']:
            n = t.get('name') or ''
            if n and n not in names:
                names.append(n)
        beasts = [n for t, n in ((t, t.get('name')) for t in ep['threats']) if t.get('kind') != 'invader' and n]
        invaders = [t.get('name') for t in ep['threats'] if t.get('kind') == 'invader' and t.get('name')]
        out.append({'start': (y0, t0), 'end': (y1, t1), 'beasts': list(dict.fromkeys(beasts)),
                    'invaders': list(dict.fromkeys(invaders))})
    # Merge episodes that run into each other within three days.
    merged = []
    for ep in out:
        if merged and stamp(*ep['start']) - stamp(*merged[-1]['end']) <= 3 * DAY:
            m = merged[-1]
            m['end'] = max(m['end'], ep['end'], key=lambda v: stamp(*v))
            m['beasts'] = list(dict.fromkeys(m['beasts'] + ep['beasts']))
            m['invaders'] = list(dict.fromkeys(m['invaders'] + ep['invaders']))
        else:
            merged.append(ep)
    deaths = (read_json(directory / 'kills.json', {}) or {}).get('deaths') or []
    cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
    pictures = []
    try:
        from fortress_blog_extras import drained_names, fair_picture
        drained = drained_names(directory)
        pictures = [r for r in read_jsonl(directory / 'pictures.jsonl')
                    if r.get('picture_kind') in ('siege', 'beast', 'battle', 'death') and fair_picture(r, directory, drained)]
    except Exception:
        pass
    for ep in merged:
        a, b = stamp(*ep['start']), stamp(*ep['end']) + DAY
        ep['id'] = 'war-%s-%s' % ep['start']
        inside = [d for d in deaths if a <= stamp(d.get('year'), d.get('tick')) <= b]
        ep['slain'] = sum(1 for d in inside if d.get('victim') == 'enemy' and d.get('killer') == 'ours')
        ep['foes_dead'] = sum(1 for d in inside if d.get('victim') in ('enemy', 'undead'))
        ep['lost'] = sum(1 for d in inside if d.get('victim') == 'ours')
        ep['fallen'] = sorted(({'id': c.get('id'), 'name': c.get('name'), 'profession': c.get('profession'),
                                'cause': (c.get('death') or {}).get('cause'),
                                'date': when((c.get('death') or {}).get('year'), (c.get('death') or {}).get('tick'))}
                               for c in cast.values() if c.get('death') and
                               a <= stamp(c['death'].get('year'), c['death'].get('tick')) <= b),
                              key=lambda p: p['date'])
        ep['pictures'] = [p for p in pictures if a - DAY <= stamp(p.get('year'), p.get('tick')) <= b]
        kinds = Counter()
        for n in ep['invaders']:
            m = re.search(r',\s*([^,]+)$', n)
            kinds[(m.group(1) if m else 'enemy').strip()] += 1
        ep['host'] = kinds.most_common()
        y, t = ep['start']
        month = MONTHS[min(11, int(t or 0) // 33600)]
        if ep['invaders'] and ep['beasts']:
            ep['title'] = 'A host and a beast at the gate, %s, year %s' % (month, y)
        elif ep['invaders']:
            ep['title'] = ('The siege of %s, year %s' if ep['foes_dead'] >= 30 else 'An attack in %s, year %s') % (month, y)
        else:
            beast = re.sub(r',\s*[^,]+$', '', ep['beasts'][0]) if ep['beasts'] else 'a beast'
            ep['title'] = 'The coming of %s, %s, year %s' % (beast, month, y)
    return merged


# ---------------------------------------------------------------- page building

STYLE = '''
.lore{max-width:1100px;margin:0 auto;padding:1rem}
.lore main a,.lore section a,.lore .card a,.lore footer a{color:var(--accent);text-decoration-color:color-mix(in srgb,var(--accent) 45%,transparent);text-underline-offset:2px}
.lore section a:hover,.lore .card a:hover{background:none;color:var(--ink);text-decoration-color:currentColor}
.lore summary{color:var(--muted)}
.lore h2{margin-top:2rem}
.lore .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:.8rem}
.lore .card{border:1px solid var(--line,#ccc);border-radius:8px;padding:.7rem .9rem;background:var(--card,#fff)}
.lore .card h3{margin:.1rem 0 .3rem;font-size:1.05rem}
.lore .card:target,.lore section:target{outline:3px solid #c58a3a}
.lore .sub{color:var(--muted,#777);font-size:.9rem;margin:.1rem 0 .4rem}
.lore .war{border-left:4px solid #9b2d20;padding:.2rem 0 .2rem 1rem;margin:1.2rem 0}
.lore .peace{border-left-color:#3d8bd0}
.lore .tag{display:inline-block;font-size:.8rem;padding:0 .4rem;border-radius:4px;background:#eee;color:#333;margin-right:.3rem}
.lore .tag.war{background:#9b2d20;color:#fff;border:0;margin:0}
.lore .tag.peace{background:#3d8bd0;color:#fff}
.lore .tag.ours{background:#c58a3a;color:#fff}
.lore figure{margin:.5rem 0}.lore figure img{max-width:100%;image-rendering:pixelated;border-radius:6px}
.worldmap{position:relative;max-width:900px}
.worldmap canvas{width:100%;image-rendering:pixelated;border-radius:8px;border:1px solid var(--line,#ccc)}
.worldmap svg{position:absolute;left:0;top:0;width:100%;height:100%}
.legend span{display:inline-block;margin:0 .8rem .3rem 0;font-size:.85rem}
.legend i{display:inline-block;width:.9rem;height:.9rem;border-radius:2px;vertical-align:-2px;margin-right:.3rem}
.ages li{margin:.2rem 0}
'''

LAND = {'o': ('#2f5f8f', 'Ocean'), 'l': ('#4d8fc9', 'Lake'), 'f': ('#3f6f35', 'Forest'), 'r': ('#9bb35a', 'Grassland'),
        's': ('#5f7f5a', 'Swamp'), 'd': ('#d8c48a', 'Desert'), 'j': ('#2f7a45', 'Jungle'), 'm': ('#8a8278', 'Mountains'),
        'h': ('#9f9a6a', 'Hills'), 'g': ('#e8eef2', 'Glacier'), 't': ('#b9c2b0', 'Tundra'), 'p': ('#b5b46a', 'Steppe'),
        '?': ('#777777', 'Unknown')}


def nav(here):
    links = [('Dwarf Civilization Blog.html', '&larr; Back to the story'), (WORLD_PAGE, 'The world'),
             (ARTIFACTS_PAGE, 'Artifacts'), (WARS_PAGE, 'Wars'), ('Dwarf Civilization Justice.html', 'Justice'),
             ('Dwarf Civilization Battles.html', 'Battles'), ('Dwarf Civilization Goals.html', 'Goals'),
             ('Dwarf Civilization Charts.html', 'Charts'), ('Dwarf Civilization Through Time.html', 'The fort through time')]
    return '<nav class="topnav">%s</nav>' % ''.join('<a href="%s">%s</a>' % (esc(h), t) for h, t in links if h != here)


def page(title, intro, body, here, style):
    text = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head>'
            '<body><main class="lore"><header><h1>%s</h1><p>%s</p>%s</header>%s'
            '<footer><p class="sub">Written by fortress_legends.py from what the hold knows (ideas from weblegends).</p></footer>'
            '</main></body></html>') % (esc(title), style + STYLE, esc(title), intro, nav(here), body)
    try:
        import fortress_settings
        text = fortress_settings.trim_ai(text)
    except Exception:
        pass
    return public(text)


def dwarf_link(fort, unit_id, name):
    return '<a href="%s/%s#cast-%s">%s</a>' % (esc(fort), PEOPLE_PAGE, esc(unit_id), esc(name))


def world_page(directory, articles, style):
    directory = Path(directory)
    world = read_json(directory / 'world.json', {}) or {}
    fort = directory.name
    w = world.get('world') or {}
    civs = peoples(world, directory)
    shown_civs = {c['id']: c for c in civs}
    legends = read_json(directory / 'legends.json', {}) or {}
    land = read_json(directory / 'land.json', {}) or {}
    parts = []
    first = []
    # 6. The world's age, and the council's own names for the hold's years.
    eras = world.get('eras') or []
    era = eras[-1] if eras else None
    years = sorted({(a.get('year'), a.get('date'), a.get('id'), a.get('page')) for a in articles
                    if str(a.get('kind') or '').startswith('Chronicle of year') and a.get('date')}, key=lambda r: r[0] or 0)
    ages = ['<section id="age"><h2>The age of the world</h2>']
    if era:
        ages.append('<p>The world of %s is still in the <b>%s</b>, the age it has known since it began. Within it, the hold '
                    'has given its own years their names, in the council\'s minutes at each year\'s turning:</p>' % (
                        esc(w.get('english') or w.get('name') or 'this world'), esc(era.get('name'))))
    if years:
        ages.append('<ul class="ages">%s</ul>' % ''.join('<li><a href="%s#%s">Year %s: %s</a></li>' % (
            esc(p), esc(i), esc(y), esc(n)) for y, n, i, p in years))
    ages.append('</section>')
    first.append(''.join(ages))
    # 1. The map.
    rows = w.get('rows') or []
    if rows:
        here = next((s for s in world.get('sites') or [] if s.get('id') == world.get('site_id')), None)
        sites = [s for s in world.get('sites') or [] if s.get('civ') in shown_civs or s.get('owner') in shown_civs]
        marks = []
        colour = lambda c: '#c58a3a' if c.get('ours') else ('#d33' if c.get('stance') == 'war' else '#fff')
        for s in sites:
            c = shown_civs.get(s.get('civ')) or shown_civs.get(s.get('owner'))
            marks.append('<a href="#civ-%s"><rect x="%s" y="%s" width="1.6" height="1.6" fill="%s" stroke="#000" stroke-width=".35">'
                         '<title>%s (%s), a %s of %s</title></rect></a>' % (
                             c['id'], s['x'] - .3, s['y'] - .3, colour(c), esc(s.get('name')), esc(s.get('native')),
                             esc(re.sub(r'(?<!^)([A-Z])', r' \1', s.get('kind') or 'site').lower()), esc(c.get('name'))))
        if here:
            marks.append('<g><circle cx="%s" cy="%s" r="3.2" fill="none" stroke="#c58a3a" stroke-width="1.2"/>'
                         '<circle cx="%s" cy="%s" r="1.3" fill="#c58a3a" stroke="#000" stroke-width=".4"><title>%s, the hold</title></circle></g>' % (
                             here['x'] + .5, here['y'] + .5, here['x'] + .5, here['y'] + .5, esc(here.get('name'))))
        palette = {k: v[0] for k, v in LAND.items()}
        used = Counter(ch.lower() for r in rows for ch in r)
        legend = ''.join('<span><i style="background:%s"></i>%s</span>' % (LAND[k][0], LAND[k][1]) for k in LAND if used.get(k))
        legend += ('<span><i style="background:#c58a3a"></i>Our holds</span><span><i style="background:#d33"></i>Holds of peoples at war with us</span>'
                   '<span><i style="background:#fff;border:1px solid #000"></i>Holds of peoples at peace with us</span>'
                   '<span>Darker land: evil</span>')
        script = ('<script>(function(){var rows=%s,pal=%s,c=document.getElementById("wmap"),x=c.getContext("2d");'
                  'c.width=rows[0].length;c.height=rows.length;var img=x.createImageData(c.width,c.height),d=img.data;'
                  'function hx(h){return [parseInt(h.substr(1,2),16),parseInt(h.substr(3,2),16),parseInt(h.substr(5,2),16)];}'
                  'for(var j=0;j<rows.length;j++)for(var i=0;i<rows[j].length;i++){var ch=rows[j][i],ev=ch!==ch.toLowerCase(),'
                  'k=hx(pal[ch.toLowerCase()]||"#777777"),o=(j*c.width+i)*4,f=ev?0.55:1;d[o]=k[0]*f;d[o+1]=k[1]*f;d[o+2]=k[2]*f;d[o+3]=255;}'
                  'x.putImageData(img,0,0);})();</script>') % (json.dumps(rows), json.dumps(palette))
        width, height = len(rows[0]), len(rows)
        region = ''
        region_name = world.get('here_region') or {}
        if region_name.get('name'):
            region = ' in %s, a %s' % (esc(region_name['name']), esc(str(region_name.get('kind') or 'land').lower()))
        parts.append('<section id="map"><h2>The world around the hold</h2><p>%s lies%s. Each square is a stretch of the '
                     'world as the dwarves\' maps show it. Marked are the holds of the peoples the hold has dealings with; '
                     'hover over one for its name, or follow it to the people it belongs to.</p>'
                     '<div class="worldmap"><canvas id="wmap"></canvas><svg viewBox="0 0 %d %d" preserveAspectRatio="none">%s</svg></div>'
                     '<p class="legend">%s</p>%s</section>' % (
                         esc((legends.get('site') or {}).get('name') or 'The hold'), region, width, height, ''.join(marks), legend, script))
    # About the land itself (land.json): what the dwarves see around them.
    if land.get('biome'):
        r = land.get('region') or {}
        parts.append('<p class="sub">Around the hold: %s; savagery %s, evil %s, rainfall %s, temperature %s (the game\'s own '
                     'measures, 0 to 100).</p>' % (esc(land['biome'].replace('_', ' ').lower()), r.get('savagery'), r.get('evilness'),
                                                   r.get('rainfall'), r.get('temperature')))
    # 3. The peoples.
    episodes = wars(directory)
    cards = []
    for c in civs:
        tag = ('<span class="tag ours">our people</span>' if c.get('ours') else
               '<span class="tag %s">%s</span>' % (c.get('stance'), 'at war with us' if c.get('stance') == 'war' else 'at peace with us'))
        n = c.get('sites') or 0
        lines = ['%s of the %s, %d hold%s' % (esc(c.get('native')), esc(c.get('race')), n, '' if n == 1 else 's')]
        if c.get('ours'):
            rulers = legends.get('rulers') or []
            if rulers:
                lines.append('Rulers: ' + ', '.join('%s (%s)' % (esc(r.get('name_english') or r.get('name')), esc(r.get('title')))
                                                     for r in rulers[:4]))
        seen = [ep for ep in episodes if any(k.lower().startswith(c.get('singular') or '~') for k, _ in ep['host'])]
        if seen and not c.get('ours'):
            lines.append('Hosts of %s at our gate: <a href="%s#%s">%d</a> (the last %s)' % (
                esc(c.get('race')), WARS_PAGE, seen[-1]['id'], len(seen), esc(when(*seen[-1]['start']))))
        if c.get('caravans'):
            lines.append('Caravans of %s at our depot: %d' % (esc(c.get('race')), c['caravans']))
        for war in c.get('wars') or []:
            lines.append('%s: begun in year %s, %s battles' % (esc(war.get('name')), esc(war.get('started')), esc(war.get('battles'))))
        cards.append('<div class="card" id="civ-%s"><h3>%s</h3>%s<p class="sub">%s</p></div>' % (
            c['id'], esc(c.get('name')), tag, '<br>'.join(lines)))
    if cards:
        parts.append('<section id="peoples"><h2>The peoples</h2><p>Every people the hold\'s own civilization has dealings '
                     'with, at war or at peace, and what the hold itself has seen of them.</p><div class="cards">%s</div></section>' % ''.join(cards))
    parts += first
    intro = 'The hold in its world: where it lies, the peoples around it, and the age it lives in.'
    return page('DF Chronicles: the world', intro, ''.join(parts), WORLD_PAGE, style)


def item_words(text):
    """'☼«☼cave spider silk cloak☼»☼' -> 'cave spider silk cloak' (the game's quality marks off)."""
    return re.sub(r'^[\s☼«»≡*+\-]+|[\s☼«»≡*+\-]+$', '', text or '')


def artifact_card(a, fort, cast_ids, stories):
    maker = dict(a.get('maker') or {})
    if maker.get('name') and str(maker.get('unit_id')) not in cast_ids:
        by_name = [k for k, v in cast_ids.items() if v == shown(maker['name'])]
        if by_name:
            maker['unit_id'] = by_name[0]
    name = a.get('english') or a.get('name')
    made_by = ''
    if maker.get('name'):
        mname = shown(maker['name'])
        who = dwarf_link(fort, maker['unit_id'], mname) if str(maker.get('unit_id')) in cast_ids else esc(mname)
        made_by = 'Made by %s%s' % (who, (', a %s' % esc(maker.get('race'))) if maker.get('race') and maker.get('race') != 'dwarf' else '')
        if a.get('year') is not None:
            made_by += ', %s' % esc(when(a.get('year'), a.get('tick')))
    where = ''
    if a.get('here'):
        if a.get('held_by') is not None and str(a['held_by']) in cast_ids:
            where = 'In the hold, carried by %s.' % dwarf_link(fort, a['held_by'], cast_ids[str(a['held_by'])])
        else:
            where = 'In the hold.'
    elif a.get('made_here'):
        where = 'No longer in the hold.'
    told = ''.join('<li><a href="%s#%s">%s</a></li>' % (esc(s['page']), esc(s['id']), esc(s.get('title') or s.get('kind')))
                   for s in stories[:6])
    return ('<div class="card" id="art-%s"><h3>%s</h3><p class="sub">%s%s</p><p>%s</p><p>%s%s</p>%s</div>') % (
        a['id'], esc(name), esc(a.get('name')) if a.get('name') != name else '',
        (' · worth %s' % esc(a.get('value'))) if a.get('value') else '', esc(item_words(a.get('item'))), made_by + ('. ' if made_by else ''),
        where, ('<details><summary>Stories that tell of it (%d)</summary><ul>%s</ul></details>' % (len(stories), told)) if stories else '')


def artifacts_page(directory, articles, style):
    directory = Path(directory)
    world = read_json(directory / 'world.json', {}) or {}
    cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
    cast_ids = {str(k): shown(v.get('name')) for k, v in cast.items()}
    fort = directory.name
    folded = [(a, fold(a.get('text') or '')) for a in articles]
    groups = {'mood': [], 'written': [], 'brought': []}
    for a in world.get('artifacts') or []:
        maker = a.get('maker') or {}
        names = [fold(n) for n in (a.get('english'), a.get('name')) if n and len(n) >= 6 and n not in (maker.get('name'), maker.get('english'))]
        stories = [s for s, t in folded if any(n in t for n in names)]
        card = artifact_card(a, fort, cast_ids, stories)
        if a.get('made_here') and a.get('kind') not in ('TOOL', 'BOOK'):
            groups['mood'].append((a.get('year') or 0, a.get('tick') or 0, card))
        elif a.get('made_here'):
            groups['written'].append((a.get('year') or 0, a.get('tick') or 0, card))
        elif a.get('here'):
            groups['brought'].append((0, a['id'], card))
    parts = []
    titles = {'mood': ('Wonders made in the hold', 'Artifacts made here, most in a strange mood that took a dwarf and would not let go.'),
              'written': ('Written in the hold', 'Works the hold\'s scholars and scribes set down.'),
              'brought': ('Brought to the hold', 'Artifacts made elsewhere that now lie in the hold: books from the libraries of other '
                                                 'peoples, gifts and trade.')}
    for key in ('mood', 'written', 'brought'):
        rows = sorted(groups[key], key=lambda r: r[:2], reverse=key != 'brought')
        if rows:
            parts.append('<section id="%s"><h2>%s (%d)</h2><p>%s</p><div class="cards">%s</div></section>' % (
                key, titles[key][0], len(rows), titles[key][1], ''.join(r[2] for r in rows)))
    intro = 'Every artifact the hold has made or holds: who made it, when, where it is now, and the stories that tell of it.'
    return page('DF Chronicles: the artifacts', intro, ''.join(parts) or '<p>No artifact is recorded yet.</p>', ARTIFACTS_PAGE, style)


def wars_page(directory, articles, style):
    directory = Path(directory)
    fort = directory.name
    episodes = wars(directory)
    cast = (read_json(directory / 'saga.json', {}) or {}).get('cast') or {}
    parts = []
    for ep in reversed(episodes):
        a, b = stamp(*ep['start']), stamp(*ep['end'])
        told = [s for s in articles if s.get('_stamp') is not None and a - DAY <= s['_stamp'] <= b + 10 * DAY
                and not re.search(r'mask|Moot|mood|Chronicle|council|plan', str(s.get('kind')), re.I)]
        lines = ['<p class="sub">From %s to %s</p>' % (esc(when(*ep['start'])), esc(when(*ep['end'])))]
        if ep['host']:
            lines.append('<p>Seen among the host: %s.</p>' % ', '.join(esc(plural(k)) for k, n in ep['host']))
        if ep['beasts']:
            lines.append('<p>%s</p>' % ', '.join('<b>%s</b>' % esc(n) for n in ep['beasts']))
        if ep['foes_dead'] or ep['lost']:
            lines.append('<p>%s foes died%s; the hold lost %s of its own.</p>' % (
                ep['foes_dead'] or 'No', (', %d of them by the hold\'s hand' % ep['slain']) if ep['slain'] else '', ep['lost'] or 'none'))
        else:
            lines.append('<p>No one died.</p>')
        if ep['fallen']:
            lines.append('<details><summary>The fallen (%d)</summary><ul>%s</ul></details>' % (len(ep['fallen']), ''.join(
                '<li>%s, %s <span class="sub">(%s%s)</span></li>' % (
                    dwarf_link(fort, p['id'], shown(p['name'])), esc((p.get('profession') or '').lower()), esc(p['date']),
                    (', ' + esc(str(p.get('cause') or '').replace('_', ' ').lower())) if p.get('cause') else '')
                for p in ep['fallen'])))
        for pic in ep['pictures'][:2]:
            lines.append('<figure><img src="%s/%s" alt="" loading="lazy"><figcaption class="sub">%s</figcaption></figure>' % (
                esc(fort), esc(pic['file']), esc(pic.get('caption') or '')))
        if told:
            lines.append('<details open><summary>The stories (%d)</summary><ul>%s</ul></details>' % (len(told), ''.join(
                '<li><a href="%s#%s">%s</a> <span class="sub">%s</span></li>' % (
                    esc(s['page']), esc(s['id']), esc(s.get('title') or s.get('kind')),
                    esc((s.get('kind') + ', ' if s.get('title') else '') + (s.get('date') or '')))
                for s in told[:10])))
        parts.append('<section class="war" id="%s"><h2>%s</h2>%s</section>' % (ep['id'], esc(ep['title']), ''.join(lines)))
    intro = ('Every time the hold saw a host at its gate or a beast on its land, until the danger was over: the foes, '
             'the dead, the pictures and the stories told of it. Newest first.')
    return page('DF Chronicles: the wars', intro, ''.join(parts) or '<p>No war is recorded yet.</p>', WARS_PAGE, style)


def plural(kind):
    """'Goblin Hammerman' -> 'goblin hammermen', 'Goblin Thief' -> 'goblin thieves'."""
    words = kind.lower().split(' ')
    last = words[-1]
    if last.endswith('man'):
        last = last[:-3] + 'men'
    elif last.endswith('f'):
        last = last[:-1] + 'ves'
    elif not last.endswith('s'):
        last += 's'
    return ' '.join(words[:-1] + [last])


def date_stamp(text):
    m = re.search(r'(\d{1,2}) (%s), year (\d{2,4})' % '|'.join(MONTHS), text or '')
    if not m:
        return None
    return int(m.group(3)) * YEAR + MONTHS.index(m.group(2)) * 33600 + (int(m.group(1)) - 1) * DAY


# ---------------------------------------------------------------- 8. names in the stories become links

def link_targets(directory):
    """{shown text: href}: the dwarves (full names), the artifacts, the peoples and the beasts."""
    directory = Path(directory)
    fort = directory.name
    out = {}
    for k, c in ((read_json(directory / 'saga.json', {}) or {}).get('cast') or {}).items():
        name = public(shown(c.get('name') or ''))
        if name and len(name.split(' ')) >= 2:
            out[name] = '%s/%s#cast-%s' % (fort, PEOPLE_PAGE, k)
    world = read_json(directory / 'world.json', {}) or {}
    for a in world.get('artifacts') or []:
        if a.get('made_here') or a.get('here'):
            maker = a.get('maker') or {}
            for n in (a.get('english'), a.get('name')):
                if n and len(n) >= 8 and ' ' in n and n not in (maker.get('name'), maker.get('english')):
                    out.setdefault(n, '%s#art-%s' % (ARTIFACTS_PAGE, a['id']))
    for c in peoples(world, directory):
        if c.get('name') and len(c['name']) >= 8:
            out.setdefault(c['name'], '%s#civ-%s' % (WORLD_PAGE, c['id']))
    for ep in wars(directory):
        for b in ep['beasts']:
            n = re.sub(r',\s*[^,]+$', '', b)
            if len(n) >= 4:
                out.setdefault(public(n), '%s#%s' % (WARS_PAGE, ep['id']))
    return out


def linkify(page_html, directories):
    """In each story (<article>), the first time a known name appears in the text, it links to its
    page. Never inside a tag, a link, a heading, a script or a style."""
    targets = {}
    for d in directories:
        for k, v in link_targets(d).items():
            targets.setdefault(k, v)
    if not targets:
        return page_html
    names = sorted(targets, key=len, reverse=True)
    pattern = re.compile(r'(?<!\w)(%s)(?!\w)' % '|'.join(re.escape(html.escape(n, quote=False)) for n in names))
    unesc = {html.escape(n, quote=False): n for n in names}

    def article(m):
        body = m.group(0)
        pieces = re.split(r'(<script\b.*?</script>|<style\b.*?</style>|<a\b.*?</a>|<h\d\b.*?</h\d>|<summary\b.*?</summary>|'
                          r'<details class="picprompt".*?</details>|<[^>]+>)', body, flags=re.S)
        done = set()

        def one(mm):
            name = unesc.get(mm.group(1), mm.group(1))
            if name in done:
                return mm.group(0)
            done.add(name)
            return '<a class="lorelink" href="%s">%s</a>' % (esc(targets[name]), mm.group(1))
        for i in range(0, len(pieces), 2):
            if pattern.search(pieces[i]):
                pieces[i] = pattern.sub(one, pieces[i])
        return ''.join(pieces)
    out = re.sub(r'<article id="[^"]+"(?![^>]*class="fort")[^>]*>.*?</article>', article, page_html, flags=re.S)
    return out.replace('</style>', '.lorelink{color:inherit;text-decoration:underline dotted}</style>', 1)


def add_nav(page_html):
    """The world, the artifacts and the wars in a page's top menu."""
    if 'Dwarf Civilization Battles.html' in page_html:
        return page_html
    page_html = re.sub(r'<a href="%s">The world</a><a href="%s">Artifacts</a><a href="%s">Wars</a>(<a href="%s">Justice</a>)?' % (
        re.escape(WORLD_PAGE), re.escape(ARTIFACTS_PAGE), re.escape(WARS_PAGE), re.escape('Dwarf Civilization Justice.html')),
        '', page_html, count=1)
    links = '<a href="%s">The world</a><a href="%s">Artifacts</a><a href="%s">Wars</a><a href="%s">Justice</a><a href="%s">Battles</a>' % (
        WORLD_PAGE, ARTIFACTS_PAGE, WARS_PAGE, 'Dwarf Civilization Justice.html', 'Dwarf Civilization Battles.html')
    return re.sub(r'(<nav class="topnav">.*?)(</nav>)', lambda m: m.group(1) + links + m.group(2), page_html, count=1, flags=re.S)


def write_pages(root, directories, articles, style):
    """The three pages, for the fort being played (the newest directory with world.json)."""
    root = Path(root)
    current = [Path(d) for d in directories if (Path(d) / 'world.json').exists()]
    if not current:
        return []
    directory = max(current, key=lambda d: (d / 'world.json').stat().st_mtime)
    for a in articles:
        a['_stamp'] = date_stamp(a.get('date') or '') or date_stamp((a.get('text') or '')[:300])
    written = []
    for name, build in ((WORLD_PAGE, world_page), (ARTIFACTS_PAGE, artifacts_page), (WARS_PAGE, wars_page)):
        text = build(directory, articles, style)
        path = root / name
        temp = path.with_suffix('.tmp')
        temp.write_text(text, encoding='utf-8')
        temp.replace(path)
        written.append(path)
    try:  # The Moot's register (fortress_register): who was sentenced, and if and when it was done.
        import fortress_register
        path = root / fortress_register.JUSTICE_PAGE
        temp = path.with_suffix('.tmp')
        temp.write_text(fortress_register.page(directory, style), encoding='utf-8')
        temp.replace(path)
        written.append(path)
    except Exception as exc:
        print('justice page skipped: %s' % exc)
    return written
