"""The fort's character: the variety system, part 1 (profile only).

Approved by the owner on 2026-12-07 (proposal doc "Variety system proposal:
a fort with its own character"): leaders count about two thirds, the land and
the fort's history one third; seven leanings (Splendour, Arms, Learning,
Company, Ways, Depth, Faith), favourites and a motif, and the fort's gods.
The character shifts at once for what is built from then on; what is already
built keeps the character it was built under (each profile is kept with the
tick it began, in `fortCharacter.json`).

This part only computes, records and reports the profile. It changes nothing
in the fort yet; later parts read `skills.character.profile`.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'character.lua').read_text(encoding='utf-8')
DAY = 1200
LEADER_WEIGHT = {'MAYOR': 0.35, 'EXPEDITION_LEADER': 0.35, 'BARON': 0.35, 'BARONESS': 0.35, 'COUNT': 0.35,
                 'COUNTESS': 0.35, 'DUKE': 0.35, 'DUCHESS': 0.35, 'MANAGER': 0.15, 'MILITIA_COMMANDER': 0.10}
LEADERS, LAND, HISTORY = 0.60, 0.25, 0.15
SPREAD = 1.6  # Personalities cluster near the middle: widen them so a fort's leanings show.
# Each leaning from personality facets (0-100, 50 neutral) and values (-50..50);
# a minus sign reads the term the other way round.
LEANINGS = {
    'splendour': {'facets': ['ART_INCLINED', 'VANITY'], 'values': ['ARTWORK', 'CRAFTSMANSHIP']},
    'arms': {'facets': ['BRAVERY', 'VIOLENT'], 'values': ['MARTIAL_PROWESS', '-PEACE']},
    'learning': {'facets': ['CURIOUS', 'ABSTRACT_INCLINED'], 'values': ['KNOWLEDGE', 'ELOQUENCE']},
    'company': {'facets': ['GREGARIOUSNESS', 'FRIENDLINESS'], 'values': ['FRIENDSHIP', 'MERRIMENT']},
    'ways': {'facets': ['-IMAGINATION', 'CLOSEMINDED'], 'values': ['TRADITION', 'LAW']},
    'depth': {'facets': ['EXCITEMENT_SEEKING', '-ANXIETY_PROPENSITY'], 'values': ['PERSEVERANCE']},
    'faith': {'facets': [], 'values': ['-INDEPENDENCE', 'HARMONY']},
}
POLES = {'splendour': ('thrift', 'splendour'), 'arms': ('peaceful', 'martial'), 'learning': ('practical', 'scholarly'),
         'company': ('private', 'communal'), 'ways': ('inventive', 'traditional'), 'depth': ('builder', 'delver'),
         'faith': ('worldly', 'devout')}


def read(steward, snapshot):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site']}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CHARACTER_RESULT:' not in output:
        raise RuntimeError('No character receipt')
    result = json.JSONDecoder().raw_decode(output.split('CHARACTER_RESULT:', 1)[1].lstrip())[0]
    for key in ('leaders', 'gods'):
        if result.get(key) == {}:
            result[key] = []
    for person in result.get('leaders') or []:
        for key in ('likes', 'gods'):
            if person.get(key) == {}:
                person[key] = []
        for key in ('traits', 'values'):
            if person.get(key) == []:
                person[key] = {}
    return result


def clamp(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def term(person, name, kind):
    sign = -1 if name.startswith('-') else 1
    name = name.lstrip('-')
    if kind == 'facets':
        v = (person.get('traits') or {}).get(name)
        return None if v is None else sign * (v - 50) / 50.0
    v = (person.get('values') or {}).get(name)
    return None if v is None else sign * clamp(v / 50.0)


def leader_part(leaders, leaning):
    """The leaders' pull on a leaning, -1..1, weighted by office."""
    spec = LEANINGS[leaning]
    total = weight = 0.0
    for person in leaders:
        w = LEADER_WEIGHT.get(person.get('code'), 0.0)
        terms = [term(person, n, k) for k in ('facets', 'values') for n in spec[k]]
        if leaning == 'faith':
            gods = person.get('gods') or []
            strongest = max((g.get('strength', 0) for g in gods), default=0)
            terms.append(clamp(strongest / 50.0 - 1.0))  # 0 none .. 100 fervent: -1 .. 1.
        terms = [t for t in terms if t is not None]
        if w and terms:
            total += w * sum(terms) / len(terms)
            weight += w
    return total / weight if weight else 0.0


def land_part(skills, raw, leaning):
    """The land as the fort knows it, -1..1."""
    metal = ((skills.get('supply') or {}).get('metal') or {})
    ores = len([k for k, v in (metal.get('ores') or {}).items() if v])
    city = skills.get('city') or {}
    rooms = ((skills.get('rooms') or {}).get('rooms') or {})
    cavern = any((r or {}).get('status') == 'breached' for r in rooms.values())
    trees = (raw.get('land') or {}).get('trees', 0)
    if leaning == 'splendour':
        return clamp(ores / 4.0 - 0.5)
    if leaning == 'depth':
        return clamp((0.6 if cavern else 0.0) + ores / 10.0 - (0.2 if trees > 2000 else 0.0))
    if leaning == 'company':
        return clamp(trees / 3000.0 - 0.3)  # Wood for tables and benches.
    if leaning == 'arms':
        return 0.2 if ores else -0.2  # Iron in the hills, or none.
    if leaning == 'learning':
        return 0.0
    if leaning == 'ways':
        return 0.0
    if leaning == 'faith':
        return 0.2 if city.get('above_cavern') else 0.0  # The deep gods' caverns below.
    return 0.0


def history_part(skills, raw, leaning, deaths):
    """What has happened, -1..1."""
    killed, drained = deaths.get('killed', 0), deaths.get('drained', 0)
    citizens = max(raw.get('citizens') or 1, 1)
    worship = sum(g.get('worshippers', 0) for g in raw.get('gods') or [])
    if leaning == 'arms':
        return clamp(killed / 5.0 - 0.3)
    if leaning == 'faith':
        return clamp(worship / citizens - 0.5 + (drained + killed) / 20.0)
    if leaning == 'ways':
        return clamp((drained + killed) / 20.0)  # Loss draws a hold to its old ways.
    if leaning == 'company':
        return clamp(-drained / 10.0)  # Fear of the night keeps dwarves apart.
    return 0.0


def favourites(leaders, gods):
    """The things the leaders love, mayor first; the fort's gods."""
    order = sorted(leaders, key=lambda p: -LEADER_WEIGHT.get(p.get('code'), 0))
    fav = {}
    for person in order:
        for like in person.get('likes') or []:
            kind = like.get('kind')
            if kind in ('stone', 'metal', 'wood', 'gem') and kind not in fav:
                fav[kind] = like.get('name')
                fav[kind + '_token'] = like.get('token')  # For the workshops: 'INORGANIC:SANDSTONE'.
            if kind in ('creature', 'plant') and 'motif' not in fav:
                fav['motif'] = like.get('name')
    chief = None
    mayor = next((p for p in order if LEADER_WEIGHT.get(p.get('code'), 0) >= 0.35), None)
    by_id = {g['id']: g for g in gods}
    if mayor and mayor.get('gods'):
        best = max(mayor['gods'], key=lambda g: g.get('strength', 0))
        chief = by_id.get(best.get('id'))
    if not chief and gods:
        chief = gods[0]
    fav['chief_god'] = chief and {'name': chief.get('name'), 'spheres': chief.get('spheres')}
    fav['gods'] = [{'name': g.get('name'), 'spheres': g.get('spheres'), 'worshippers': g.get('worshippers')}
                   for g in gods[:3]]
    return fav


def profile(skills, raw, deaths):
    leaders = raw.get('leaders') or []
    leanings = {}
    for leaning in LEANINGS:
        score = LEADERS * leader_part(leaders, leaning) + LAND * land_part(skills, raw, leaning) + \
            HISTORY * history_part(skills, raw, leaning, deaths)
        drift = ((skills.get('seasoncouncil') or {}).get('drift') or {}).get(leaning, 0)  # The councils' drift (0.75.0).
        leanings[leaning] = max(0, min(100, int(round(50 + 50 * clamp(SPREAD * score))) + int(drift)))
    return {'leanings': leanings, 'favourites': favourites(leaders, raw.get('gods') or []),
            'leaders': sorted('%s: %s' % (p.get('code'), (p.get('name') or '').split(',')[0]) for p in leaders)}


def describe(prof):
    strong = sorted(prof['leanings'].items(), key=lambda kv: -abs(kv[1] - 50))[:3]
    words = ['%s %d' % (POLES[k][1] if v >= 50 else POLES[k][0], v) for k, v in strong]
    fav = prof['favourites']
    likes = ', '.join('%s %s' % (k, fav[k]) for k in ('stone', 'metal', 'wood', 'gem', 'motif') if fav.get(k))
    god = fav.get('chief_god') or {}
    text = 'Character: %s.' % ', '.join(words)
    if likes:
        text += ' Favourites: %s.' % likes
    if god.get('name'):
        text += ' Chief god: %s (%s).' % (god['name'].split(' ')[0], ', '.join(s.lower() for s in god.get('spheres') or []))
    return text


def deaths_of(controller):
    """Deaths so far, from the saga's beats (killed, drained of blood)."""
    try:
        saga = json.loads((controller.loop.directory / 'saga.json').read_text(encoding='utf-8'))
    except Exception:
        return {}
    out = {'killed': 0, 'drained': 0}
    for b in saga.get('beats') or []:
        if b.get('kind') == 'death':
            text = b.get('text') or ''
            if 'drain blood' in text:
                out['drained'] += 1
            elif 'killed by' in text:
                out['killed'] += 1
    return out


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('character', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    try:
        raw = read(controller.steward, snapshot)
    except Exception as exc:
        controller.loop.event('character_failed', error=str(exc))
        return None
    prof = profile(skills, raw, deaths_of(controller))
    old = memory.get('profile')
    moved = old is None or old.get('leaders') != prof['leaders'] or any(
        abs(prof['leanings'][k] - (old.get('leanings') or {}).get(k, 50)) >= 10 for k in prof['leanings'])
    message = None
    if moved:
        # A new character for what is built from now on; the old ones stay on record.
        history = (memory.get('history') or [])[-19:] + [dict(prof, since=now, year=snapshot.get('year'))]
        memory.update(profile=prof, history=history)
        record = {'fort': snapshot.get('save'), 'current': dict(prof, since=now), 'history': history,
                  'gods': raw.get('gods'), 'leaders': raw.get('leaders')}
        try:
            (controller.loop.directory / 'fortCharacter.json').write_text(
                json.dumps(record, indent=2, ensure_ascii=False), encoding='utf-8')
        except OSError as exc:
            controller.loop.event('character_write_failed', error=str(exc))
        controller.loop.event('character', leanings=prof['leanings'], favourites=prof['favourites'],
                              leaders=prof['leaders'], first=old is None)
        message = describe(prof)
    controller.loop.save()
    return message
