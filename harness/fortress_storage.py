"""Room in the stores (0.100.344). Once a game day lua/storage.lua counts every stockpile's tiles by the kinds it takes.
A kind the fort makes that has no pile, or whose piles are all but full, gets an overflow storeroom (fortress_rooms:
'ostore_<kind>', a 9x10 room beside a mine level's gallery, zoned a stockpile of that kind), at most two dug at a time.

Brassvessels, 283: 152 of 162 dwarves idle and not one store job in the fort, while its food, furniture, finished goods,
leather, wood and bar piles were full to the last tile and cloth, weapons and ammunition had no pile at all; the fourth
storeroom had been laid as a custom pile that takes nothing (fortress_city.STORES, 'c').
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'storage.lua').read_text(encoding='utf-8')
SHARE = (ROOT / 'lua' / 'share_pile.lua').read_text(encoding='utf-8')
# The small goods kept in bins, which can share one pile (0.100.442), and DFHack's name for each kind's settings.
SHARERS = {'weapons': 'cat_weapons', 'armor': 'cat_armor', 'ammo': 'cat_ammo', 'gems': 'cat_gems', 'cloth': 'cat_cloth', 'leather': 'cat_leather',
           'sheet': 'cat_sheets', 'finished_goods': 'cat_finished_goods'}
SHARE_FREE = 20
EVERY = 1200
# The kinds an overflow storeroom is made for (stockpile settings flag -> quickfort code). Stone has room enough in the
# quarry's piles; corpses and refuse have the refuse pit and the graves.
KINDS = {'furniture': 'u', 'finished_goods': 'g', 'food': 'f', 'cloth': 'h', 'leather': 'l', 'bars_blocks': 'b',
         'wood': 'w', 'weapons': 'p', 'armor': 'd', 'ammo': 'z', 'gems': 'e', 'sheet': 'S'}
AT_ONCE = 2
LOOSE = 12          # Goods of a kind lying about before a storeroom is dug for it.
MOST = 10           # Storerooms of the main fortress for one kind (they are five by five).
LOST = ('flooded', 'breached', 'skipped')


def tight(kind, entry):
    """A kind with no pile, or with fewer free tiles than max(4, a tenth of its tiles)."""
    if not entry or not entry.get('tiles'):
        return True
    return (entry.get('free') or 0) < max(4, entry['tiles'] // 10)


def kind_of(entry):
    """'furniture2' -> 'furniture': a second (third...) storeroom for a kind carries a number."""
    return entry.rstrip('0123456789')


def rooms_to_plan(skills, records):
    """0.100.345: the overflow storerooms to lay out: every one planned before, and a further one for each tight kind whose
    storerooms are all dug and still full (Brassvessels' furniture room of 81 tiles filled the hour it was zoned)."""
    memory = skills.setdefault('storage', {})
    planned = memory.setdefault('rooms', [])
    kinds = memory.get('kinds')
    out = list(planned)
    if kinds is None:
        return out
    for kind in KINDS:
        if not tight(kind, kinds.get(kind)):
            continue
        mine = [e for e in planned if kind_of(e) == kind]
        if mine and any((records.get('ostore_' + e) or {}).get('status') not in LOST + ('done',) for e in mine):
            continue   # one of its rooms is still being dug: wait for it (a flooded one does not count, 0.100.347)
        entry = kind if not mine else '%s%d' % (kind, len(mine) + 1)
        out.append(entry)
    return out


def wanted(skills):
    """The kinds that should get an overflow storeroom now, in KINDS order (the ones already planned first)."""
    memory = skills.get('storage') or {}
    kinds = memory.get('kinds')
    if kinds is None:
        return list(memory.get('rooms') or [])
    out = list(memory.get('rooms') or [])
    for kind in KINDS:
        if kind not in out and tight(kind, kinds.get(kind)):
            out.append(kind)
    return out


def quarter_store(skills):
    """0.100.425: the next storeroom of the main fortress, or None. The overflow storerooms hang on the mine's galleries; at
    Hallcages the mine met a cavern on its first level, every kind was called full day after day, and not one was ever dug: 53
    dwarves' food in nine tiles, 1,800 blocks and bars, 690 pieces of furniture and 580 of food lying about, and half the fort
    idle for want of anything to carry. What lies about most comes first, food before all of it."""
    from copy import deepcopy
    from fortress_quarter import STORES
    from fortress_rooms import overflow_slot
    rooms, memory = skills.get('rooms') or {}, skills.get('storage') or {}
    records, kinds, loose = rooms.get('rooms') or {}, memory.get('kinds'), memory.get('loose') or {}
    if kinds is None or not rooms.get('quarter_mode') or (records.get('deep_hall') or {}).get('status') != 'done':
        return None
    if overflow_slot(deepcopy({'overflow_slots': rooms.get('overflow_slots') or {}}), records, 'a storeroom', deepest=7):
        return None
    given = rooms.get('store_rooms') or {}
    state = lambda name: (records.get(name) or {}).get('status')
    waiting = [n for n in given if state(n) not in LOST + ('done',)]
    name = next((n for n in STORES if n not in given), None)
    if name is None or len(waiting) >= AT_ONCE or any(n in (rooms.get('unplaced') or []) for n in waiting):
        return None
    able = [k for k in KINDS if tight(k, kinds.get(k)) and (loose.get(k) or 0) >= LOOSE
            and k not in [given[n] for n in waiting] and sum(1 for n, g in given.items() if g == k and state(n) not in LOST) < MOST]
    if not able:
        return None
    return name, max(able, key=lambda k: (k == 'food', loose[k] / (1 + sum(1 for g in given.values() if g == k))))


def pileless(memory):
    """0.100.442: the small goods that lie about and have no stockpile at all."""
    kinds, loose = memory.get('kinds') or {}, memory.get('loose') or {}
    return sorted(k for k in SHARERS if not (kinds.get(k) or {}).get('tiles') and (loose.get(k) or 0) >= LOOSE)


def share_piles(controller, snapshot, memory):
    """Kinds with no pile go into the roomiest pile of small goods, if one stands half empty. Returns the kinds given a place."""
    from fortress_autonomy import lua_string
    lone = pileless(memory)
    if not lone:
        return []
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'kinds': {k: SHARERS[k] for k in lone}, 'may': sorted(SHARERS), 'least': SHARE_FREE}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SHARE)
        result = json.JSONDecoder().raw_decode(output.split('SHARE_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('storage_failed', error=str(exc)[:300])
        return []
    shared = result.get('shared') or {}
    if not shared:
        return []
    controller.loop.event('piles_shared', kinds=sorted(shared), pile=next(iter(shared.values())), free=result.get('free'))
    return sorted(shared)


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('storage', {})
    if idle(controller) or not due(memory, game_now(snapshot), EVERY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site']}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n'
                                         + SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('STORAGE_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('storage_failed', error=str(exc)[:300])
        return None
    memory['kinds'] = result.get('kinds') or {}
    memory['loose'], memory['rotting'] = result.get('loose') or {}, result.get('rotting') or 0
    said = []
    shared = share_piles(controller, snapshot, memory)
    for kind in shared:                 # no storeroom is dug for what has just been given a place
        memory['loose'].pop(kind, None)
    for _ in range(AT_ONCE):
        new = quarter_store(controller.a['skills'])
        if not new:
            break
        controller.a['skills']['rooms'].setdefault('store_rooms', {})[new[0]] = new[1]
        controller.loop.event('storeroom_planned', room=new[0], goods=new[1], lying_about=memory['loose'].get(new[1]), rotting=memory['rotting'])
        said.append('%s (%d lie about)' % (new[1].replace('_', ' '), memory['loose'].get(new[1]) or 0))
    tight_now = [k for k in KINDS if tight(k, memory['kinds'].get(k))]
    told = memory.get('told')
    memory['told'] = tight_now
    controller.loop.save()
    if shared:
        return 'Stores: %s will share a roomy storeroom.' % ', '.join(k.replace('_', ' ') for k in shared)
    if said:
        return 'Stores: a storeroom will be dug for %s.' % ' and one for '.join(said)
    if tight_now and tight_now != told:
        controller.loop.event('storage_full', kinds=tight_now, piles=result.get('piles'))
        return 'Stores: no room for %s; overflow storerooms will be dug.' % ', '.join(k.replace('_', ' ') for k in tight_now)
    return None
