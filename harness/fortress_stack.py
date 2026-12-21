"""The fort in 3D: a rotatable sprite stack on the charts page (owner, 2026-12-18: "create a 3d
looking preview of the fort via the sprite stacking method (rotateable), one sprite = one floor").

Each floor of the newest map snapshot (<fort>/maps/<year>-<season>.js, written by the syncer from
map_snapshot.lua, read only) becomes one sprite: one pixel per tile, coloured as on the live map.
Open air and ground not yet uncovered are clear, so the dug halls show through. The sprites are
drawn bottom to top, each a few pixels thick, rotated and squashed, in a canvas: drag to turn it,
and peel floors off the top to look inside.
"""
import json
import re
from pathlib import Path

# The live map's colours (live_template.html COLORS, light): tile letter -> colour; None = clear.
PALETTE = {'?': None, ' ': None, '#': '#7a6d5c', '%': '#9a7b55', '=': '#3d3a36', '.': '#e9dfcc', ',': '#b9d49a',
           '+': '#d8cdb8', '<': '#c58a3a', '>': '#c58a3a', 'X': '#c58a3a', '^': '#b59a72', 'v': '#b59a72',
           'T': '#4f7a3a', '"': '#8db36a', '~': '#3d8bd0', '!': '#e0561f', '|': '#5c5246', 'W': '#8a4b1f',
           'F': '#8a4b1f', 'b': '#6b4fa3', 't': '#a2611c', 'c': '#a2611c', 'd': '#2f6b3a', 'O': '#1f5f9b',
           'D': '#9b2d20', 'f': '#7c9a3a', 's': '#c9b48a', 'h': '#2f6b3a', 'k': '#a2611c', 'C': '#555555',
           'S': '#555555', 'g': '#1f5f9b', 'r': '#555555'}
LEGEND = [('#e9dfcc', 'Dug floor'), ('#7a6d5c', 'Rock wall'), ('#3d3a36', 'Built wall'), ('#c58a3a', 'Stairs'),
          ('#8a4b1f', 'Workshop'), ('#6b4fa3', 'Bed'), ('#a2611c', 'Furniture'), ('#2f6b3a', 'Door'),
          ('#c9b48a', 'Stockpile'), ('#3d8bd0', 'Water'), ('#e0561f', 'Magma'), ('#4f7a3a', 'Trees'), ('#b9d49a', 'Grass')]


def rle(row):
    """'????..#' -> '?4.2#': each tile letter, then how many (no number for one). No tile letter is a digit."""
    return ''.join(m.group(0)[0] + (str(len(m.group(0))) if len(m.group(0)) > 1 else '') for m in re.finditer(r'(.)\1*', row))


def store(directory, found):
    """<fort>/stack.json from one stack_observe.lua reading: the whole embark, every floor with
    something dug, built or uncovered on it, rows run-length packed."""
    if not found or not found.get('levels'):
        return None
    import time
    out = {'taken': time.time(), 'year': found.get('year'), 'tick': found.get('tick'), 'gate': found.get('gate'),
           'x0': (found.get('x') or 0) - (found.get('radius') or 0), 'y0': (found.get('y') or 0) - (found.get('radius') or 0),
           'offset': found['region_z'] - 100 if isinstance(found.get('region_z'), int) else None,
           'buildings': found.get('buildings') or [],
           'levels': [{'z': l['z'], 'rows': [rle(r) for r in l['rows']]} for l in found['levels']]}
    if out['buildings'] == {}:
        out['buildings'] = []
    path = Path(directory) / 'stack.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
    temp.replace(path)
    try:  # The time-lapse: when each tile was first uncovered and when it last changed (owner, 2026-12-20).
        timelapse(directory, found, out['x0'], out['y0'])
    except Exception as exc:
        print('time-lapse skipped: %s' % exc)
    return path


# ---------------------------------------------------------------- the time-lapse
# Owner, 2026-12-20: "For the fort growing. Timelapse it would be cool to see like we currently see the 3d preview, but
# also to have a holographic mode so it's generally blue colored and see through with zones and workshops by type
# standing out by coloration against the blue." <fort>/stack-age.json keeps, for every tile of the whole embark, the
# letter it shows now, the season it was first uncovered, the season it last changed and the letter before that. It is
# seeded once from the seasonal map snapshots (<fort>/maps/<year>-<season>.js, a smaller window round the halls) and
# moved on by each whole-fort reading. Seasons are kept as one character each (chr(256 + n): never a digit, so the
# rows pack with rle()).
CLEAR = '? '


def season_of(year, tick):
    return [int(year), min(3, int(tick or 0) // 100800)]


def age_char(n):
    return chr(256 + n)


def age_of(ch):
    return ord(ch) - 256 if ch and ord(ch) >= 256 else None


def load_ages(directory):
    try:
        data = json.loads(Path(directory, 'stack-age.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    for l in data.get('levels', {}).values():
        for key in ('cur', 'first', 'since', 'prev'):
            l[key] = [list(unrle(r)) for r in l[key]]
    return data


def save_ages(directory, data):
    out = {'stamps': data['stamps'], 'width': data['width'], 'height': data['height'], 'levels': {}}
    for z, l in data['levels'].items():
        out['levels'][z] = {key: [rle(''.join(r)) for r in l[key]] for key in ('cur', 'first', 'since', 'prev')}
    path = Path(directory) / 'stack-age.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temp.replace(path)


def apply_reading(data, when, levels, dx=0, dy=0):
    """Move the time-lapse on by one reading: levels [{'z', 'rows'}] whose (0, 0) is (dx, dy) on the whole embark."""
    if when not in data['stamps']:
        data['stamps'].append(when)
        data['stamps'].sort()
    idx = age_char(data['stamps'].index(when))
    W, H = data['width'], data['height']
    for level in levels:
        z = str(level['z'])
        l = data['levels'].get(z)
        if l is None:
            l = data['levels'][z] = {key: [[' '] * W for _ in range(H)] for key in ('cur', 'first', 'since', 'prev')}
        for j, row in enumerate(level['rows']):
            y = j + dy
            if not 0 <= y < H:
                continue
            cur, first, since, prev = l['cur'][y], l['first'][y], l['since'][y], l['prev'][y]
            for i, ch in enumerate(row):
                if ch in CLEAR:
                    continue
                x = i + dx
                if not 0 <= x < W:
                    continue
                old = cur[x]
                if old in CLEAR:
                    cur[x], first[x], since[x], prev[x] = ch, idx, idx, ' '
                elif old != ch:
                    prev[x], cur[x], since[x] = old, ch, idx


def timelapse(directory, found, x0, y0):
    levels = found.get('levels') or []
    if not levels:
        return
    W, H = len(levels[0]['rows'][0]), len(levels[0]['rows'])
    data = load_ages(directory)
    if not data or data.get('width') != W or data.get('height') != H:
        data = {'stamps': [], 'width': W, 'height': H, 'levels': {}}
        for snap in sorted(Path(directory, 'maps').glob('*.js'), key=lambda p: [int(x) for x in p.stem.split('-')[:2]]):
            try:
                text = snap.read_text(encoding='utf-8')
                old = json.loads(text[text.index('(') + 1:text.rindex(')')])
                year, season = [int(x) for x in snap.stem.split('-')[:2]]
            except (OSError, ValueError):
                continue
            r = old.get('radius') or 0
            apply_reading(data, [year, season], old.get('levels') or [], (old.get('x') or 0) - r - x0, (old.get('y') or 0) - r - y0)
    apply_reading(data, season_of(found.get('year'), found.get('tick')), levels)
    save_ages(directory, data)


def refresh(fort, gate_z=None):
    """Read the whole fort (the syncer, every three hours): from just above the gate to 100 floors down."""
    snap = newest_snapshot(fort.dir)
    top = max([l['z'] for l in (snap or {}).get('levels') or []] or [gate_z or 0]) or None
    found = fort.observe_script(fort.info, 'stack_observe.lua', 'STACK_RESULT:', {'z': top, 'depth': 100}, timeout=150)
    found['gate'] = (snap or {}).get('z')
    return store(fort.dir, found)


def unrle(row):
    return ''.join(m.group(1) * int(m.group(2) or 1) for m in re.finditer(r'(\D)(\d*)', row))


def newest_whole(directory):
    data = None
    try:
        data = json.loads(Path(directory, 'stack.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    for l in data.get('levels') or []:
        l['rows'] = [unrle(r) for r in l['rows']]
    return data


def newest_snapshot(directory):
    maps = sorted(Path(directory, 'maps').glob('*.js'), key=lambda p: p.stat().st_mtime)
    if not maps:
        return None
    text = maps[-1].read_text(encoding='utf-8')
    try:
        return json.loads(text[text.index('(') + 1:text.rindex(')')])
    except ValueError:
        return None


def section(directory, fort_name=None):
    """The 3D preview's HTML, or '' when the fort has no map snapshot yet."""
    data = newest_whole(directory) or newest_snapshot(directory)
    if not data or not data.get('levels'):
        return ''
    if data.get('gate') and not data.get('z'):
        data['z'] = data['gate']
    if not data.get('label') and data.get('year'):
        data['label'] = 'in year %s' % data['year']
    levels = sorted(data['levels'], key=lambda l: l['z'])  # Bottom first.
    keep = [l for l in levels if any(PALETTE.get(ch) for row in l['rows'] for ch in row)]
    if not keep:
        return ''
    # Crop to what is there on any floor, so the fort turns about its own middle.
    xs, ys = [], []
    for l in keep:
        for y, row in enumerate(l['rows']):
            hits = [x for x, ch in enumerate(row) if PALETTE.get(ch)]
            if hits:
                xs += [hits[0], hits[-1]]
                ys.append(y)
    x0, x1, y0, y1 = max(0, min(xs) - 1), max(xs) + 2, max(0, min(ys) - 1), max(ys) + 2
    keep = [{'z': l['z'], 'rows': [row[x0:x1] for row in l['rows'][y0:y1]]} for l in keep]
    caverns = []
    try:  # The caverns' floors (fortress_depths: the bands under this embark), for the Caverns switch.
        import fortress_depths
        caverns = [[b['top'], b['bottom']] for b in fortress_depths.load(directory)[0] if b['name'].endswith('cavern')]
    except Exception:
        pass
    payload = {'caverns': caverns, 'levels': [{'z': l['z'], 'rows': [rle(r) for r in l['rows']]} for l in keep], 'gate': data.get('z'),
               'palette': {k: v for k, v in PALETTE.items() if v}, 'offset': elevation_offset(directory, data)}
    try:  # The time-lapse and the hologram's rooms (owner, 2026-12-20).
        lapse(payload, directory, data, x0, x1, y0, y1)
    except Exception as exc:
        print('time-lapse not shown: %s' % exc)
    legend = ''.join('<span><i style="background:%s"></i>%s</span>' % c for c in LEGEND)
    holo = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, n) for n, c in HOLO_LEGEND)
    off = payload.get('offset')
    fname = lambda z: ('Elevation %d' % (z + off)) if off is not None else 'level %s' % z
    gate = data.get('z')  # Open on the halls: the floors below the surface, the surface a slide away.
    start = max([i + 1 for i, l in enumerate(keep) if gate is not None and l['z'] < gate] or [0])
    if not start:  # No gate known: the surface is the lowest of the top floors mostly lit (grass, trees); open just below it.
        lit = [sum(1 for row in l['rows'] for ch in row if PALETTE.get(ch)) / max(1, sum(len(r) for r in l['rows'])) for l in keep]
        surface = next((i for i in range(len(keep)) if all(f > 0.5 for f in lit[i:i + 1])
                        and i >= len(keep) - 8), None)
        start = surface if surface else len(keep)
    return ('<section id="fort3d" class="fort3d"><h2>The fort in 3D</h2>'
            '<p class="note">%s as the map stood %s: one layer for each floor, %d floors from %s to %s. '
            'It opens as a slowly turning hologram, see-through blue with the rooms and workshops lit by kind, on the floors just below the surface; drag to turn it, untick Hologram for the solid floors, slide the top floor up to lay the land back on, or down to look inside. Open air and rock not yet dug are left clear. '
            '<b>Construction history</b> and Play show the fort being dug out and built, season by season. The view centres on the halls, rooms and workshops; the zoom buttons at its top right bring it closer or take it back. '
            'The early seasons were mapped only round the halls, so deeper floors appear once the whole fort began to be mapped.</p>'
            '<div class="stackrow"><div class="stackwrap"><canvas id="stack3d" width="900" height="720" aria-label="A turnable 3D view of the fort, one layer per floor"></canvas>'
            '<div class="zoomctl"><button type="button" id="st-zin" title="Zoom in" aria-label="Zoom in">+</button>'
            '<button type="button" id="st-zout" title="Zoom out" aria-label="Zoom out">&minus;</button>'
            '<button type="button" id="st-zfit" title="Fit the fort" aria-label="Fit the fort">&#10530;</button></div></div>'
            '<div class="stackctl"><label>Turn <input type="range" id="st-rot" min="0" max="359" value="75"></label>'
            '<label>Top floor <input type="range" id="st-top" min="1" max="%d" value="%d"> <span id="st-topz"></span></label>'
            '<label>Floor height <input type="range" id="st-gap" min="1" max="14" value="%d"></label>'
            '<label>Spin speed <input type="range" id="st-speed" min="1" max="20" value="2"></label>'
            '<label class="chk"><input type="checkbox" id="st-spin" checked> Spin</label>'
            '<label class="chk"><input type="checkbox" id="st-cave"> Caverns</label>'
            '<label class="chk"><input type="checkbox" id="st-holo" checked> Hologram</label>'
            '<div class="lapse" id="st-lapse"><label>Construction history <input type="range" id="st-time" min="0" max="0" value="0"> '
            '<span id="st-when"></span></label><button type="button" id="st-play">Play</button>'
            '<label>Play speed <input type="range" id="st-pace" min="1" max="10" value="10"></label></div></div></div>'
            '<p class="legend" id="st-legend">%s</p><p class="legend" id="st-hololegend" hidden>%s</p>'
            '<p class="openview"><a href="Dwarf Civilization Through Time.html" target="_blank" rel="noopener">'
            'Open the hologram time-lapse in its own window &#8599;</a></p>'
            '<script>var STACK=%s;</script><script>%s</script></section>') % (
        esc(fort_name or 'The hold'), esc(data.get('label') or ''), len(keep), fname(keep[0]['z']), fname(keep[-1]['z']),
        len(keep), start, 8, legend, holo, json.dumps(payload, ensure_ascii=False, separators=(',', ':')), SCRIPT)


# The hologram's colours for rooms and workshops by kind (owner, 2026-12-20).
HOLO = {'Bedroom': '#c77dff', 'Dormitory': '#c77dff', 'DiningHall': '#ffb703', 'MeetingHall': '#ffb703',
        'INN_TAVERN': '#ff8c42', 'TEMPLE': '#ffe066', 'LIBRARY': '#2ec4b6', 'HOSPITAL': '#ff4d6d', 'GUILDHALL': '#9ef01a',
        'Office': '#e0fbfc', 'Tomb': '#cdd3d8', 'Barracks': '#ef233c', 'ArcheryRange': '#ef233c', 'Dungeon': '#9d0208',
        'AnimalTraining': '#a68a64', 'Pen': '#a68a64', 'Pasture': '#a68a64', 'Dump': '#6c757d', 'FishingArea': '#48cae4',
        'workshop': '#ff9f1c', 'furnace': '#ff5400', 'stockpile': '#e9c46a', 'farm': '#52b788', 'TradeDepot': '#f72585'}
HOLO_LEGEND = [('Bedrooms', '#c77dff'), ('Halls', '#ffb703'), ('Tavern', '#ff8c42'), ('Temples', '#ffe066'),
               ('Library', '#2ec4b6'), ('Hospital', '#ff4d6d'), ('Guildhalls', '#9ef01a'), ('Offices', '#e0fbfc'),
               ('Tombs', '#cdd3d8'), ('Barracks', '#ef233c'), ('Workshops', '#ff9f1c'), ('Furnaces', '#ff5400'),
               ('Stockpiles', '#e9c46a'), ('Farms', '#52b788'), ('Trade depot', '#f72585'), ('Animals', '#a68a64')]


def elevation_offset(directory, data):
    if isinstance(data.get('offset'), int):
        return data['offset']
    for name in ('steps.json', 'survey.json'):
        try:
            v = json.loads(Path(directory, name).read_text(encoding='utf-8')).get('offset')
        except (OSError, ValueError):
            v = None
        if isinstance(v, int):
            return v
    return None


def lapse(payload, directory, data, x0, x1, y0, y1):
    """Add the time-lapse (each tile's first season, last change and the letter before) and the rooms and workshops
    by kind, cropped like the floors, to the 3D view's payload."""
    ages = load_ages(directory)
    if ages and data.get('levels') and len(ages['stamps']) > 1:
        for l in payload['levels']:
            a = ages['levels'].get(str(l['z']))
            if not a:
                n = len(unrle(l['rows'][0])) if l['rows'] else 0
                l['first'] = [rle(age_char(0) * n)] * len(l['rows'])
                continue
            for key in ('first', 'since', 'prev'):
                l[key] = [rle(''.join(r[x0:x1])) for r in a[key][y0:y1]]
        payload['stamps'] = ['%s %d' % (('spring', 'summer', 'autumn', 'winter')[s], y) for y, s in ages['stamps']]
    now = (data.get('year') or 0) * 403200 + (data.get('tick') or 0)
    stamps = (ages or {}).get('stamps') or []
    zs = {l['z'] for l in payload['levels']}
    blds = []
    for b in data.get('buildings') or []:
        if b.get('z') not in zs:
            continue
        built = now - (b.get('age') or 0)
        key = season_of(built // 403200, built % 403200)
        when = next((i for i, st in enumerate(stamps) if st >= key), len(stamps) - 1) if stamps else 0
        colour = HOLO.get(b.get('t')) or HOLO.get(b.get('k')) or '#ffffff'
        blds.append([b['z'], b['x1'] - x0, b['y1'] - y0, b['x2'] - x0, b['y2'] - y0, colour, max(0, when), b.get('t')])
    payload['buildings'] = blds


def esc(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


# The hologram time-lapse in a window of its own (owner, 2026-12-20 14:58: "I dont see the hologram mode for seeing the
# fort build out over time, maybe this should be a separate window"). The same view as the charts page's, full size,
# opening in hologram mode, slowly turning, with its construction history and Play beneath it.
VIEWER_PAGE = 'Dwarf Civilization Through Time.html'
VIEWER_STYLE = ('.fort3d.viewer .stackrow{display:block}.fort3d.viewer .stackwrap{max-width:none;background:#050b18;border-color:#1b2a44}'
                '.fort3d.viewer .stackctl{display:flex;flex-direction:row;flex-wrap:wrap;width:auto;gap:.6rem 1.6rem;margin:.8rem 0}'
                '.fort3d.viewer .stackctl label{display:flex;flex-direction:column;gap:.3rem}'
                '.fort3d.viewer .stackctl label.chk{flex-direction:row;align-items:center}'
                '.fort3d.viewer .lapse{order:-1;flex-basis:100%;flex-direction:row;flex-wrap:wrap;align-items:center;gap:.6rem 1.4rem;'
                'border:0;border-bottom:1px solid var(--line);padding:0 0 .8rem}'
                '.fort3d.viewer .lapse label:first-child{flex:1;min-width:260px}.fort3d.viewer #st-time{width:100%}'
                '.fort3d.viewer #st-when{font-size:1.3rem;color:var(--accent)}'
                '.fort3d.viewer .lapse button{font-size:1.05rem;padding:.45rem 1.6rem}'
                'main.lore:has(.viewer){max-width:1500px}')


def viewer_html(directory, fort_name=None):
    """The viewer's body: the 3D section, opened in hologram mode, turning, at full size."""
    html = section(directory, fort_name)
    if not html:
        return ''
    html = html.replace('<section id="fort3d" class="fort3d">', '<section id="fort3d" class="fort3d viewer">', 1)
    html = html.replace('<h2>The fort in 3D</h2>', '', 1)
    html = html.replace('width="900" height="720"', 'width="1400" height="960"', 1)
    return html


def write_viewer(root, directory, fort_name, style):
    """Write the viewer page next to the others; None when the fort has no whole-fort reading yet."""
    body = viewer_html(directory, fort_name)
    if not body:
        return None
    import fortress_legends
    text = fortress_legends.page('%s through time' % (fort_name or 'The fort'),
                                 'The whole fort as a hologram, floor above floor, rooms and workshops lit by kind. '
                                 'Press Play to watch its construction history, season by season, or drag the slider; the buttons at the top right zoom. '
                                 'Drag the fort to turn it; untick Hologram for the plain colours.',
                                 body, VIEWER_PAGE, style + STYLE + VIEWER_STYLE)
    path = Path(root) / VIEWER_PAGE
    temp = path.with_suffix('.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)
    return path


STYLE = ('.fort3d .stackwrap{position:relative;max-width:900px;border:1px solid var(--line);border-radius:10px;background:var(--card);overflow:hidden}'
         '.fort3d .zoomctl{position:absolute;top:8px;right:8px;display:flex;gap:4px}'
         '.fort3d .zoomctl button{width:30px;height:30px;padding:0;font-size:17px;line-height:28px;border:1px solid var(--line);'
         'border-radius:6px;background:var(--card);color:var(--accent);cursor:pointer;opacity:.9}'
         '.fort3d .zoomctl button:hover{opacity:1}'
         '.fort3d canvas{width:100%;height:auto;display:block;cursor:grab;touch-action:none}'
         '.fort3d canvas:active{cursor:grabbing}'
         '.fort3d input{accent-color:var(--accent)}'
         '.fort3d .stackctl{display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;margin:.6rem 0;font-size:.9rem;align-items:center}'
         '@media (min-width:900px){.fort3d .stackrow{display:flex;gap:1.2rem;align-items:flex-start}'
         '.fort3d .stackrow .stackwrap{flex:1;min-width:0}'
         '.fort3d .stackctl{flex-direction:column;flex-wrap:nowrap;align-items:stretch;width:190px;margin:0;gap:1rem}'
         '.fort3d .stackctl label{display:flex;flex-direction:column;gap:.3rem}'
         '.fort3d .stackctl label.chk{flex-direction:row;align-items:center}}'
         '.fort3d .legend{margin-top:.8rem}.fort3d .legend[hidden]{display:none}'
         '.fort3d .openview a{display:inline-block;margin:.4rem 0;padding:.5rem 1.1rem;border:1px solid var(--accent);'
         'border-radius:8px;color:var(--accent);text-decoration:none;font-weight:600}'
         '.fort3d.viewer .openview{display:none}'
         '.fort3d .lapse{display:flex;flex-direction:column;gap:.5rem;border-top:1px solid var(--line);padding-top:.6rem}'
         '.fort3d .lapse button{align-self:flex-start;padding:.3rem 1rem;border:1px solid var(--line);border-radius:6px;'
         'background:var(--card);color:var(--accent);cursor:pointer}'
         '.fort3d .legend span{display:inline-block;margin:0 .8rem .3rem 0;font-size:.85rem}'
         '.fort3d .legend i{display:inline-block;width:.9rem;height:.9rem;border-radius:2px;vertical-align:-2px;margin-right:.3rem}')

SCRIPT = r'''
(function(){
var cv=document.getElementById('stack3d'); if(!cv||!window.STACK) return;
var ctx=cv.getContext('2d'), L=STACK.levels, P=STACK.palette, OFF=STACK.offset;
function unrle(r){ return r.replace(/(\D)(\d*)/g,function(m,c,n){ return c.repeat(n?+n:1); }); }
var W=unrle(L[0].rows[0]).length, H=L[0].rows.length, N=W*H, STAMPS=STACK.stamps||[], LAST=Math.max(0,STAMPS.length-1), BLD=STACK.buildings||[];
function inCave(z){ return (STACK.caverns||[]).some(function(c){ return z<=c[0]&&z>=c[1]; }); }
function age(ch){ return ch?ch.charCodeAt(0)-256:0; }
// Smooth playback (owner, 2026-12-21: "the playback of construction history feels sluggish"): every floor is unpacked
// once into typed arrays (each tile's letter, the season it was uncovered, its last change and the letter before), and a
// step repaints only the floors that changed since the season shown, into canvases kept for reuse.
var CODE={}, CH=[]; function code(ch){ if(!(ch in CODE)){ CODE[ch]=CH.length; CH.push(ch); } return CODE[ch]; }
code(' ');
L.forEach(function(l){ var rows=l.rows.map(unrle), cur=new Uint16Array(N), o=0, j, i;
  for(j=0;j<H;j++){ var r=rows[j]; for(i=0;i<W;i++) cur[o++]=code(r[i]); }
  l.cur=cur; l.cnt=null;
  if(l.first){ var fr=l.first.map(unrle), sr=l.since?l.since.map(unrle):null, pr=l.prev?l.prev.map(unrle):null,
      fi=new Int16Array(N), si=new Int16Array(N), pv=new Uint16Array(N), mark=new Uint8Array(LAST+2); o=0;
    for(j=0;j<H;j++){ for(i=0;i<W;i++,o++){ var fc=fr[j][i], f=fc===' '?32767:age(fc), sc=sr?age(sr[j][i]):f, p=pr?pr[j][i]:' ';
      fi[o]=f; si[o]=sc; pv[o]=code(p===' '?'.':p); if(f>=0&&f<=LAST) mark[f]=1; if(sc>=0&&sc<=LAST) mark[sc]=1; } }
    l.fi=fi; l.si=si; l.pv=pv; l.mark=mark; }
  else l.mark=new Uint8Array(LAST+2);
  delete l.rows; delete l.first; delete l.since; delete l.prev; });
BLD.forEach(function(b){ L.forEach(function(l){ if(l.z===b[0]&&b[6]>=0&&b[6]<=LAST) l.mark[b[6]]=1; }); });
// cnt[t]: how many seasons up to t changed the floor, so "did it change between a and b" is one subtraction.
L.forEach(function(l){ var c=new Uint16Array(LAST+2), a=0; for(var t=0;t<=LAST+1;t++){ a+=l.mark[t]; c[t]=a; } l.cnt=c; delete l.mark; });
function hex(h){return [parseInt(h.substr(1,2),16),parseInt(h.substr(3,2),16),parseInt(h.substr(5,2),16)];}
function px(r,g,b,a){ return ((a<<24)|(b<<16)|(g<<8)|r)>>>0; }
var NATURAL={'.':1,',':1,'"':1,'T':1,'#':1,'%':1,'~':1,'^':1,'v':1};
var HWALL={'#':1,'%':1,'=':1,'|':1}, HSOFT={',':1,'"':1,'T':1,'^':1,'v':1}, HWATER={'~':1};
function holoCol(ch){ if(ch==='!') return [255,110,40,200]; if(HWATER[ch]) return [90,200,255,110];
  if(HWALL[ch]) return [40,110,230,40]; if(HSOFT[ch]) return [40,90,200,18]; return [80,170,255,95]; }
// One colour per letter, worked out once: the top, its shaded side, the hologram, and whether it is natural ground.
var TOPC=new Uint32Array(CH.length), SIDEC=new Uint32Array(CH.length), HOLOC=new Uint32Array(CH.length), NAT=new Uint8Array(CH.length);
CH.forEach(function(ch,c){ if(!P[ch]) return; var k=hex(P[ch]), h=holoCol(ch);
  TOPC[c]=px(k[0],k[1],k[2],255); SIDEC[c]=px(k[0]*.62|0,k[1]*.62|0,k[2]*.62|0,255); HOLOC[c]=px(h[0],h[1],h[2],h[3]); NAT[c]=NATURAL[ch]?1:0; });
function sprite(i,hide,t,holo,sp){
  var l=L[i];
  if(!sp){ var c=document.createElement('canvas'); c.width=W; c.height=H; var s=document.createElement('canvas'); s.width=W; s.height=H;
    var x=c.getContext('2d'), y=s.getContext('2d'), im=x.createImageData(W,H), jm=y.createImageData(W,H);
    sp={top:c, side:s, x:x, y:y, im:im, jm:jm, d:new Uint32Array(im.data.buffer), e:new Uint32Array(jm.data.buffer), z:l.z, box:[0,0,-1,-1]}; }
  var d=sp.d, e=sp.e, cur=l.cur, fi=l.fi, si=l.si, pv=l.pv, full=t>=LAST||!fi, COL=holo?HOLOC:TOPC;
  d.fill(0); if(!holo) e.fill(0);
  var bx0=W,bx1=-1,by0=H,by1=-1, o=0;
  for(var j=0;j<H;j++){ var row=false;
    for(var q=0;q<W;q++,o++){ var k=cur[o];
      if(!full){ if(fi[o]>t) continue; if(si[o]>t) k=pv[o]; }
      var v=COL[k]; if(!v||(hide&&NAT[k])) continue;
      d[o]=v; if(!holo) e[o]=SIDEC[k]; if(q<bx0)bx0=q; if(q>bx1)bx1=q; row=true; }
    if(row){ if(j<by0)by0=j; by1=j; } }
  sp.x.putImageData(sp.im,0,0); if(!holo) sp.y.putImageData(sp.jm,0,0);
  if(holo){ BLD.forEach(function(b){ if(b[0]!==l.z||b[6]>t) return; sp.x.fillStyle=b[5]; sp.x.globalAlpha=0.8;
    sp.x.fillRect(b[1],b[2],b[3]-b[1]+1,b[4]-b[2]+1);
    bx0=Math.max(0,Math.min(bx0,b[1])); by0=Math.max(0,Math.min(by0,b[2])); bx1=Math.min(W-1,Math.max(bx1,b[3])); by1=Math.min(H-1,Math.max(by1,b[4])); });
    sp.x.globalAlpha=1; }
  sp.box=[bx0,by0,bx1,by1]; sp.t=t; sp.holo=holo; sp.hide=hide; return sp; }
var rot=document.getElementById('st-rot'), top=document.getElementById('st-top'), gap=document.getElementById('st-gap'),
    spin=document.getElementById('st-spin'), speed=document.getElementById('st-speed'), topz=document.getElementById('st-topz'),
    cave=document.getElementById('st-cave'), holo=document.getElementById('st-holo'), time=document.getElementById('st-time'),
    when=document.getElementById('st-when'), play=document.getElementById('st-play'), pace=document.getElementById('st-pace');
if(!(STACK.caverns||[]).length||!L.some(function(l){ return inCave(l.z); })) cave.parentNode.style.display='none';
if(STAMPS.length<2) document.getElementById('st-lapse').style.display='none';
time.max=LAST; time.value=LAST;
var sprites=[], frame=null, ZOOM=1;
// The fort's centre of mass (owner, 2026-12-20): its rooms and workshops by area, the middle 80% of them on each axis
// and in height, so far stairs, tunnels and pastures neither pull the view nor shrink the fort in its frame.
var OUTDOOR={AnimalTraining:1,Pen:1,Pasture:1,FishingArea:1,Dump:1,WaterSource:1};
var CORE=(function(){ var idx={}, pts=[]; L.forEach(function(l,i){ idx[l.z]=i; });
  BLD.forEach(function(b){ if(OUTDOOR[b[7]]||!(b[0] in idx)) return;
    pts.push([(b[1]+b[3]+1)/2,(b[2]+b[4]+1)/2,idx[b[0]],Math.min(400,(b[3]-b[1]+1)*(b[4]-b[2]+1))]); });
  if(pts.length<3) return null;
  function q(k,f){ var s=pts.slice().sort(function(a,b){ return a[k]-b[k]; }), tot=0, acc=0;
    s.forEach(function(p){ tot+=p[3]; }); for(var i=0;i<s.length;i++){ acc+=s[i][3]; if(acc>=f*tot) return s[i][k]; } return s[s.length-1][k]; }
  var x0=q(0,.1),x1=q(0,.9),y0=q(1,.1),y1=q(1,.9);
  return {x:(x0+x1)/2, y:(y0+y1)/2, span:Math.max(16,(x1-x0)*1.5,(y1-y0)*1.5), f0:q(2,.1), f1:q(2,.9)}; })();
function zoom(f){ ZOOM=f?Math.max(0.3,Math.min(8,ZOOM*f)):1; draw(); }
document.getElementById('st-zin').addEventListener('click',function(){ zoom(1.25); });
document.getElementById('st-zout').addEventListener('click',function(){ zoom(0.8); });
document.getElementById('st-zfit').addEventListener('click',function(){ zoom(0); });
function build(){ var t=+time.value, h=holo.checked;
  sprites=L.map(function(l,i){ var sp=sprites[i], hide=!cave.checked&&inCave(l.z);
    if(sp&&sp.holo===h&&sp.hide===hide&&sp.t!==LAST&&t!==LAST&&l.cnt[Math.max(sp.t,t)]===l.cnt[Math.min(sp.t,t)]){ sp.t=t; return sp; }
    if(sp&&sp.t===t&&sp.holo===h&&sp.hide===hide) return sp;
    return sprite(i,hide,t,h,sp); });
  if(t>=LAST) frame=sprites.map(function(s){ return s.box.slice(); });
  when.textContent=STAMPS.length?STAMPS[t]:'';
  document.getElementById('st-legend').hidden=h; document.getElementById('st-hololegend').hidden=!h; }
var angle=+rot.value*Math.PI/180;
function draw(){ if(!sprites.length) return;
  var n=+top.value, g=+gap.value, G=g*ZOOM, h=holo.checked;
  ctx.setTransform(1,0,0,1,0,0); ctx.clearRect(0,0,cv.width,cv.height); ctx.imageSmoothingEnabled=false;
  if(h){ ctx.fillStyle='#050b18'; ctx.fillRect(0,0,cv.width,cv.height); }
  var mx, my, span, mid, depth;
  if(CORE){ mx=CORE.x; my=CORE.y; span=CORE.span; var f1=Math.min(CORE.f1,n-1), f0=Math.min(CORE.f0,f1); mid=(f0+f1)/2; depth=f1-f0; }
  else { var b0=W,b1=H,b2=0,b3=0;  // No rooms known: turn about the middle of the floors shown.
    for(var q=0;q<n;q++){ var bx=frame?frame[q]:sprites[q].box; if(bx[2]<0) continue; b0=Math.min(b0,bx[0]); b1=Math.min(b1,bx[1]); b2=Math.max(b2,bx[2]); b3=Math.max(b3,bx[3]); }
    if(b2<b0){ b0=0;b1=0;b2=W-1;b3=H-1; }
    mx=(b0+b2+1)/2; my=(b1+b3+1)/2; span=Math.max(b2-b0+1,b3-b1+1,8); mid=(n-1)/2; depth=n; }
  var scale=Math.max(1,Math.min(cv.width*0.92/(span*1.45),Math.max(cv.height*0.3,cv.height*0.9-depth*g)/(span*0.75)))*ZOOM;
  var base=cv.height/2+mid*G;  // The core's middle floor at the middle of the view.
  // The hologram: each floor see-through over the dark, so the rooms and workshops shine through the blue.
  // Only each floor's lit part is drawn, empty floors not at all, and the solid floors' sides use at most ~900 layers
  // between them (a thin side looks the same with fewer), so turning and playing stay smooth.
  var lit=0; for(var i=0;i<n;i++) if(sprites[i].box[2]>=0) lit++;
  var full=h?1:Math.max(1,Math.min(24,Math.round(G)-1)), slices=Math.max(1,Math.min(full,Math.floor(900/Math.max(1,lit))));
  for(var i=0;i<n;i++){ var sp=sprites[i], bx=sp.box; if(bx[2]<0) continue;
    var w=bx[2]-bx[0]+1, hh=bx[3]-bx[1]+1;
    for(var t=0;t<slices;t++){ var lift=i*G+(h?G-1:(slices>1?Math.round(t*(full-1)/(slices-1)):full-1)), img=(h||t===slices-1)?sp.top:sp.side;
      ctx.setTransform(1,0,0,1,cv.width/2,base-lift); ctx.scale(scale,scale*0.5); ctx.rotate(angle);
      ctx.drawImage(img,bx[0],bx[1],w,hh,bx[0]-mx,bx[1]-my,w,hh); } }
  ctx.globalCompositeOperation='source-over';
  var z=sprites[n-1].z;
  topz.textContent=(OFF!=null?'Elevation '+(z+OFF):'level '+z)+(STACK.gate&&z==STACK.gate?' (the gate)':'');
}
var dragging=false, lastX=0;
cv.addEventListener('pointerdown',function(e){dragging=true;lastX=e.clientX;cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove',function(e){ if(!dragging) return; angle+=(e.clientX-lastX)*0.01; lastX=e.clientX;
  rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); });
cv.addEventListener('pointerup',function(){dragging=false;});
rot.addEventListener('input',function(){angle=+rot.value*Math.PI/180; draw();});
top.addEventListener('input',draw); gap.addEventListener('input',draw);
[cave,holo,time].forEach(function(el){ el.addEventListener(el===time?'input':'change',function(){ build(); draw(); }); });
var seen=true; if('IntersectionObserver' in window) new IntersectionObserver(function(es){ seen=es[0].isIntersecting; }).observe(cv);
var playing=false, next=0;
play.addEventListener('click',function(){ playing=!playing; play.textContent=playing?'Pause':'Play';
  if(playing&&+time.value>=LAST){ time.value=0; build(); draw(); } next=0; });
(function tick(ts){
  if(!seen){ requestAnimationFrame(tick); return; }
  if(spin.checked){ angle+=(+speed.value)*0.001; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); }
  if(playing&&ts>=next){ next=ts+Math.max(40,Math.min(2200,60000/Math.max(1,LAST))/(+pace.value));
    if(+time.value<LAST){ time.value=+time.value+1; build(); draw(); } else { playing=false; play.textContent='Play'; } }
  requestAnimationFrame(tick); })(0);
build(); draw();
})();
'''


def inject(page, directory, fort_name=None):
    """Put the 3D preview on the charts page, after its header, with a menu link."""
    if 'id="fort3d"' in page:
        page = re.sub(r'<section id="fort3d".*?</section>', '', page, flags=re.S)
    html = section(directory, fort_name)
    if not html:
        return page
    page = page.replace('</style>', STYLE + '</style>', 1) if STYLE not in page else page
    page = page.replace('</header>', '</header>' + html, 1)
    if '#fort3d' not in page:
        page = re.sub(r'(<nav class="topnav">.*?)(</nav>)', r'\1<a href="#fort3d">The fort in 3D</a>\2', page, count=1, flags=re.S)
    return page
