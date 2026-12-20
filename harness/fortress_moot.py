"""The Moot: the fortress's standing council of its own dwarves (0.100.44).

Owner, 2026-12-10 08:36: "Let's make these processes use actual dwarves from the fort, whoever
is in roles that make sense, or has the highest skill in the relevant area and is doing work in
that profession. And use their character traits and feelings. Each should have a short statement
based on that, which is then taken into consideration for the top 3 priorities of the next
season. Don't put just unhappy ones on the mood council but use the dwarves of the main council,
we should have a better term for this council so it doesn't get mixed up with other things."

So the council of the season and the council on the moods are one body, the Moot. Its seats:

  leader    the dwarves and their mood     expedition leader, mayor, baron, count or duke
  militia   safety and the squads          militia commander or captain of the guard; else the
                                           most skilled soldier in a squad
  steward   stocks, work and trade         manager, bookkeeper or broker; else the best organiser
  healer    the sick and the injured       chief medical dwarf; else the best doctor at work
  mason     digging and building           the best miner, mason or engraver at that work
  larder    food and drink                 the best brewer, cook or grower at that work
  smith     the forges and what they make  the best smith or furnace operator at that work

A post wins; a vacant post goes to the most skilled dwarf doing that work (their labour is
enabled, their profession is that work, or for the militia, they are in a squad). No dwarf
holds two seats. A seat nobody fits stays empty. What each member is told about themselves is
what the game shows on their sheet: their post or profession, best skills, strongest facets,
values, needs left unmet, feelings of the last month, how stressed they are and what they are
doing. Each speaks once from that, then the Moot names the season's three priorities (from a
fixed list), which the season's plan, the season's choices and the moods' remedies weigh.
"""
import json
import re

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'moot.lua').read_text(encoding='utf-8')
NAME = 'the Moot'
RECENT = 28 * 1200  # Feelings of the last month.

SEATS = [
    {'key': 'leader', 'speaks_for': 'the dwarves and their mood',
     'positions': ['EXPEDITION_LEADER', 'MAYOR', 'BARON', 'COUNT', 'DUKE']},
    {'key': 'militia', 'speaks_for': 'safety and the squads',
     'positions': ['MILITIA_COMMANDER', 'CAPTAIN_OF_THE_GUARD', 'MILITIA_CAPTAIN'],
     'skills': ['AXE', 'SWORD', 'MACE', 'HAMMER', 'SPEAR', 'CROSSBOW', 'SHIELD', 'WRESTLING'], 'squad': True},
    {'key': 'steward', 'speaks_for': 'stocks, work and trade',
     'positions': ['MANAGER', 'BOOKKEEPER', 'BROKER'],
     'skills': ['ORGANIZATION', 'RECORD_KEEPING', 'APPRAISAL']},
    {'key': 'healer', 'speaks_for': 'the sick and the injured',
     'positions': ['CHIEF_MEDICAL_DWARF'],
     'skills': ['DIAGNOSE', 'SURGERY', 'SET_BONE', 'SUTURE', 'DRESS_WOUNDS'],
     'labors': ['DIAGNOSE', 'SURGERY', 'BONE_SETTING', 'SUTURING', 'DRESSING_WOUNDS']},
    {'key': 'mason', 'speaks_for': 'digging and building', 'title': 'master of stone',
     'skills': ['MINING', 'MASONRY', 'ENGRAVE_STONE'], 'labors': ['MINE', 'MASON', 'ENGRAVER'],
     'professions': ['MINER', 'MASON', 'ENGRAVER', 'STONEWORKER']},
    {'key': 'larder', 'speaks_for': 'food and drink', 'title': 'master of the larder',
     'skills': ['BREWING', 'COOK', 'PLANT'], 'labors': ['BREWER', 'COOK', 'PLANT'],
     'professions': ['BREWER', 'COOK', 'PLANTER', 'FARMER']},
    {'key': 'smith', 'speaks_for': 'the forges and what they make', 'title': 'master smith',
     'skills': ['FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'SMELT', 'METALCRAFT'],
     'labors': ['FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'SMELT', 'METAL_CRAFT'],
     'professions': ['WEAPONSMITH', 'ARMORER', 'BLACKSMITH', 'METALSMITH', 'FURNACE_OPERATOR', 'METALCRAFTER']},
]
SPEAKS_FOR = {s['key']: s['speaks_for'] for s in SEATS}

PRIORITIES = {
    'food': 'food and finer meals',
    'drink': 'drink, and more kinds of it',
    'safety': 'arms, training and defences',
    'health': 'the sick and the injured, the hospital and its supplies',
    'moods': 'the dwarves\' contentment: rooms, crafts to own, company',
    'digging': 'digging deeper, ores and the sealed shaft',
    'homes': 'rooms and bedrooms for everyone',
    'industry': 'workshops and production: clothes, goods, the chains not yet running',
    'trade': 'goods to trade and the caravans',
    'splendour': 'great works, engraving and fine things',
    'faith': 'temples and the gods',
    'learning': 'libraries, scholars and books',
}

# How a facet shows in speech, (when high, when low): the member's manner, from their own sheet.
MANNER = {
    'ANGER_PROPENSITY': ('speaks sharply', 'speaks calmly'), 'ANXIETY_PROPENSITY': ('worries aloud', 'is unworried'),
    'ASSERTIVENESS': ('is forceful', 'defers to others'), 'BRAVERY': ('is bold', 'urges caution'),
    'CHEER_PROPENSITY': ('is hopeful', 'is gloomy'), 'CONFIDENCE': ('is sure of themself', 'is hesitant'),
    'DISCORD': ('is contrary', 'seeks agreement'), 'FRIENDLINESS': ('is warm', 'is curt'),
    'GREED': ('counts every cost', 'cares nothing for wealth'), 'HATE_PROPENSITY': ('bears grudges', 'forgives easily'),
    'HUMOR': ('jokes', 'is dry and serious'), 'IMAGINATION': ('is full of ideas', 'keeps to the plain and practical'),
    'IMMODESTY': ('boasts', 'is modest'), 'VANITY': ('speaks of their own deeds', 'never speaks of themself'),
    'ALTRUISM': ('thinks of others first', 'thinks of themself first'), 'POLITENESS': ('is courteous', 'is rude'),
    'PERSEVERANCE': ('is stubborn', 'gives up easily'), 'TOLERANT': ('is patient with others', 'is impatient with others'),
    'ART_INCLINED': ('speaks of beauty', 'has no eye for beauty'), 'STRESS_VULNERABILITY': ('is easily rattled', 'is unshaken'),
    'LOVE_PROPENSITY': ('is affectionate', 'is cold'), 'EXCITEMENT_SEEKING': ('craves excitement', 'wants quiet'),
    'TRUST': ('is trusting', 'is suspicious'), 'CAUTION': ('is careful', 'is rash'), 'ORDERLINESS': ('wants order', 'is untidy'),
    'THOUGHTLESSNESS': ('speaks without thinking', 'weighs every word'), 'GRATITUDE': ('is grateful', 'is ungrateful'),
}

# DF's skill levels, as the game names them on a dwarf's sheet.
LEVELS = ['dabbling', 'novice', 'adequate', 'competent', 'skilled', 'proficient', 'talented', 'adept',
          'expert', 'professional', 'accomplished', 'great', 'master', 'high master', 'grand master', 'legendary']


def words(token):
    """'STRESS_VULNERABILITY' or 'AteSameFood' as plain words."""
    token = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(token)).replace('_', ' ')
    return token.lower().strip()


def facet(value):
    if value <= 9:
        return 'extremely low'
    if value <= 24:
        return 'very low'
    if value <= 39:
        return 'low'
    if value >= 91:
        return 'extremely high'
    if value >= 76:
        return 'very high'
    return 'high'


def value_words(name, strength):
    thing = words(name)
    if strength >= 41:
        return 'holds %s above all' % thing
    if strength >= 26:
        return 'values %s strongly' % thing
    if strength > 0:
        return 'values %s' % thing
    if strength <= -41:
        return 'scorns %s' % thing
    if strength <= -26:
        return 'cares little for %s' % thing
    return 'is unmoved by %s' % thing


def stress_words(stress):
    if stress >= 90000:
        return 'miserable'
    if stress >= 50000:
        return 'unhappy'
    if stress <= -25000:
        return 'content'
    return 'getting by'


def member(raw):
    """One seated dwarf, in words, as the model is told about them."""
    seat = raw.get('seat')
    title = raw.get('title') or next((s.get('title') for s in SEATS if s['key'] == seat), None)
    return {'seat': seat, 'name': raw.get('name'), 'post': title or str(raw.get('profession') or '').lower(),
            'profession': raw.get('profession'), 'speaks_for': SPEAKS_FOR.get(seat),
            'seated_by': 'holds the post' if raw.get('by') == 'post' else 'most skilled at this work',
            'age': raw.get('age'), 'soldier': bool(raw.get('soldier')),
            'best_skills': ['%s (%s)' % (words(s['name']), LEVELS[max(0, min(15, int(s.get('rating', 0))))])
                            for s in raw.get('skills') or [] if s.get('name')],
            'character': ['%s %s' % (facet(f['value']), words(f['name'])) for f in raw.get('facets') or [] if f.get('name')],
            'manner': ', '.join(MANNER[f['name']][0 if f['value'] > 50 else 1] for f in raw.get('facets') or []
                                if f.get('name') in MANNER)[:120] or None,
            'values': [value_words(v['name'], v['strength']) for v in raw.get('values') or [] if v.get('name')],
            'needs_unmet': [words(n) for n in raw.get('unmet') or [] if n][:4],
            'feelings_lately': ['%s: %s' % (words(f['emotion']), words(f['thought']))
                                for f in raw.get('felt') or [] if f.get('emotion') and f.get('thought')],
            'stress': stress_words(raw.get('stress') or 0),
            'doing_now': raw.get('doing')}


UNSEATED = ('vampire', 'agent', 'outlaw', 'necromancer', 'werebeast')


def unmasked(directory):
    """Units the fort itself has found out (revelations.json 'revealed': a confession, an accusation, the
    game dropping a false name): a confessed vampire does not sit in the Moot (owner, 2026-12-10 11:20: the
    mayor, Doren Konosdaros, confessed to being Tobul Zanosid Musöd, a vampire, and still led it)."""
    import json
    from pathlib import Path
    try:
        revealed = json.loads((Path(directory) / 'revelations.json').read_text(encoding='utf-8')).get('revealed') or {}
    except (OSError, ValueError, AttributeError):
        return []
    return sorted(int(k) for k, v in revealed.items() if str(k).lstrip('-').isdigit() and (v or {}).get('role') in UNSEATED)


def read(steward, snapshot, exclude=()):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'recent': RECENT, 'exclude': list(exclude),
               'seats': [{k: v for k, v in s.items() if k in ('key', 'positions', 'skills', 'labors', 'professions', 'squad')}
                         for s in SEATS]}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MOOT_RESULT:' not in output:
        raise RuntimeError('No moot receipt')
    result = json.JSONDecoder().raw_decode(output.split('MOOT_RESULT:', 1)[1].lstrip())[0]
    seated = result.get('seated') or []
    if isinstance(seated, dict):
        seated = []
    for raw in seated:
        for key in ('skills', 'facets', 'values', 'unmet', 'felt'):
            if raw.get(key) == {}:
                raw[key] = []
    return {'members': [member(r) for r in seated], 'vacant': result.get('vacant') or [],
            'unknown': sorted((result.get('unknown') or {}).keys()) if isinstance(result.get('unknown'), dict) else []}


def seat(controller, snapshot):
    """Seat the Moot from the fort as it is now. Records who sits; returns the members (may be empty)."""
    memory = controller.a.setdefault('skills', {}).setdefault('moot', {})
    try:
        found = read(controller.steward, snapshot, unmasked(controller.loop.directory))
    except Exception as exc:
        controller.loop.event('moot_seating_failed', error=str(exc)[:300])
        return memory.get('members') or []
    before = {m['seat']: m['name'] for m in memory.get('members') or []}
    now = {m['seat']: m['name'] for m in found['members']}
    if now != before:
        controller.loop.event('moot_seated', members=now, vacant=found['vacant'])
    memory.update(members=found['members'], vacant=found['vacant'], at=[snapshot.get('year'), snapshot.get('tick')])
    if found['unknown']:
        memory['unknown_names'] = found['unknown']
    return found['members']


def speeches_schema(members):
    speech = {'type': 'string'}
    return {'type': 'object', 'additionalProperties': False, 'required': [m['seat'] for m in members],
            'properties': {m['seat']: speech for m in members}}


def sheet(m, brief=False):
    """A member in one line of plain words (0.100.261): the same facts as member(), without the JSON keys repeated
    for every dwarf and the fields that only repeat others (about a third fewer words to read). brief: name, post
    and values only, for a member who votes but does not speak."""
    head = '[%s] %s, %s' % (m.get('seat'), m.get('name'), m.get('post'))
    if brief:
        return head + ('. Values: ' + '; '.join(m['values']) if m.get('values') else '') + '.'
    parts = [head + ', age %s%s; speaks for %s' % (m.get('age'), ', a soldier' if m.get('soldier') else '', m.get('speaks_for'))]
    for label, key in (('Best at', 'best_skills'), ('Character', 'character'), ('Values', 'values'),
                       ('Needs unmet', 'needs_unmet'), ('Lately felt', 'feelings_lately')):
        if m.get(key):
            parts.append('%s: %s' % (label, '; '.join(m[key])))
    for label, key in (('Manner', 'manner'), ('Stress', 'stress'), ('Doing now', 'doing_now')):
        if m.get(key):
            parts.append('%s: %s' % (label, m[key]))
    return '. '.join(parts) + '.'


def speakers(members, count=3, key=0):
    """Who speaks at a hearing where every member votes but only a few give a speech (0.100.261, owner 2026-12-19:
    on this laptop the model writes ~4-5 words a second, and seven speeches cost ~100 s a trial). The leader always
    speaks; the others take turns by key (the case), so a different pair is heard at each trial."""
    if len(members) <= count:
        return list(members)
    lead = [m for m in members if m.get('seat') == 'leader'][:1]
    rest = [m for m in members if m not in lead]
    start = int(key or 0) % len(rest)
    turn = (rest[start:] + rest[:start])[:count - len(lead)]
    chosen = lead + turn
    return [m for m in members if m in chosen]  # In seat order.


def priorities_schema():
    return {'type': 'array', 'minItems': 3, 'maxItems': 3, 'items': {'type': 'string', 'enum': sorted(PRIORITIES)}}


def two_sentences(text):
    """A speech is at most two sentences: a small model runs on and on (0.100.44 trial)."""
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    return ' '.join(parts[:2])


def clean_speeches(members, said, clean=lambda s: s):
    """Each member's words, or None if any member said nothing (small models sometimes return only names)."""
    if not isinstance(said, dict):
        return None
    out = {}
    for m in members:
        text = clean(str(said.get(m['seat']) or '')).strip()
        text = re.sub(r'^\s*I speak for[^.!?]*[.!?]\s*', '', text)  # The model opens so, told not to or not.
        name = str(m.get('name') or '')
        if name and text.lower().startswith(name.lower()):  # 'Doren Konosdaros: I weigh...' (summer 266).
            text = text[len(name):].lstrip(' :,-')
        text = two_sentences(text)
        if len(text.split()) < 5:
            return None
        out[m['seat']] = text[:400]
    return out


def clean_priorities(chosen):
    out = []
    for p in chosen or []:
        if p in PRIORITIES and p not in out:
            out.append(p)
    return out[:3] if len(out) >= 3 else None


def minutes(members, speeches):
    """Who said what, for the records and the stories."""
    return [{'seat': m['seat'], 'name': m['name'], 'post': m['post'], 'said': speeches.get(m['seat'])}
            for m in members if speeches.get(m['seat'])]


def voices(plan, labels=None):
    """[(who, said)] for the pages: the Moot's members by name and post, or the old officers by role."""
    if plan and plan.get('moot'):
        return [('%s, %s' % (m['name'], m['post']), m['said']) for m in plan['moot'] if m.get('said')]
    labels = labels or {}
    return [(labels.get(role, role.replace('_', ' ').capitalize()), text)
            for role, text in ((plan or {}).get('council') or {}).items() if text]


def told(plan):
    """What later councils are told of this season's Moot: who said what, and its three priorities."""
    if not plan or not plan.get('moot'):
        return {}
    return {'the_moot_said': ['%s (%s): %s' % (m['name'], m['post'], m['said']) for m in plan['moot']],
            'the_moots_priorities': [{'priority': p, 'means': PRIORITIES[p]} for p in plan.get('priorities') or []
                                     if p in PRIORITIES]}


SPEAKING = '''Each member of the Moot is a real dwarf of this fortress; members gives what the game shows of each:
their post, what they speak for, their best skills, their character and manner, their values, their needs left unmet,
their feelings of late, how they are, and what they are doing now. Each member speaks once: one or two
short sentences, 25 words at most in all, in the first person, never beginning "I speak for", saying what the
fortress should do this season about what they speak for,
backed by the facts supplied. Their manner, character and values show in how they say it: a greedy dwarf counts the
cost, a fearful one urges caution, a hot-tempered one speaks sharply, a cheerful one hopefully, one who holds
tranquility dear wants peace, one who values craftsmanship speaks for good work. A member may add one of their
own unmet needs or feelings if it bears on their point, but the speech is about the fortress, never a list of
their needs. Members may disagree. Say what each member says, never only their name. Claim nothing about a
member that is not in their facts, and invent no events, numbers or rules of the world.'''
