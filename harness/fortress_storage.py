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
EVERY = 1200
# The kinds an overflow storeroom is made for (stockpile settings flag -> quickfort code). Stone has room enough in the
# quarry's piles; corpses and refuse have the refuse pit and the graves.
KINDS = {'furniture': 'u', 'finished_goods': 'g', 'food': 'f', 'cloth': 'h', 'leather': 'l', 'bars_blocks': 'b',
         'wood': 'w', 'weapons': 'p', 'armor': 'd', 'ammo': 'z', 'gems': 'e', 'sheet': 'S'}
AT_ONCE = 2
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
    tight_now = [k for k in KINDS if tight(k, memory['kinds'].get(k))]
    told = memory.get('told')
    memory['told'] = tight_now
    controller.loop.save()
    if tight_now and tight_now != told:
        controller.loop.event('storage_full', kinds=tight_now, piles=result.get('piles'))
        return 'Stores: no room for %s; overflow storerooms will be dug.' % ', '.join(k.replace('_', ' ') for k in tight_now)
    return None
