"""The stock table: what the fortress keeps in store, made by direct workshop jobs.

One table instead of scattered "make N if fewer than M" rules (the method
df-ai has used for years). For every stock:
  need       free items wanted at least (plus per_dwarf for each citizen);
  refill     when below need, queue enough to reach 150% of it, so a stock
             is not re-queued for every small change;
  when       a condition: the stock only matters once it is true;
  priority   lower first: survival before comfort before trade.
Jobs go straight into workshop queues (direct_jobs.lua); work orders proved
unreliable. A stock whose jobs sit for two game days without any new item is
reported as stalled, with the likely cause.

The season's plan (fortress_ladder_plan) may scale `need` within fixed bounds.
"""
import math

CRAFT_TYPES = ['FIGURINE', 'AMULET', 'SCEPTER', 'CROWN', 'RING', 'EARRING', 'BRACELET', 'TOTEM', 'TOY',
               'INSTRUMENT']  # Goblets are their own stock now: they are for drinking.
STOCKS = (
    # Survival and the well.
    {'key': 'bucket', 'recipe': 'bucket', 'items': ['BUCKET'], 'need': 2, 'priority': 1},
    {'key': 'mechanism', 'recipe': 'mechanism', 'items': ['TRAPPARTS'], 'need': 2, 'priority': 1, 'when': 'hard_stone'},
    # 0.100.179 (owner 2026-12-17: "we should be making sure we are making barrels and bins, so there are always plenty
    # available"): empty ones are counted, and ten more than the fort's share are kept ready.
    {'key': 'barrel', 'recipe': 'barrel', 'items': ['EMPTY:BARREL'], 'need': 10, 'per_dwarf': 0.1, 'priority': 2},
    # "we should be making sure there are always 10 wheelbarrows available, made from whatever we have".
    {'key': 'wheelbarrow', 'recipe': 'wheelbarrow', 'items': ['TOOL:ITEM_TOOL_WHEELBARROW'], 'need': 10, 'priority': 2},
    {'key': 'blocks', 'recipe': 'wood_block', 'items': ['BLOCKS'], 'need': 4, 'priority': 2},
    # Living.
    {'key': 'bed', 'recipe': 'bed', 'items': ['BED'], 'need': 2, 'priority': 3},
    # A waterskin for every second dwarf (0.100.0, the owner's wish), of leather.
    {'key': 'flask', 'recipe': 'flask', 'items': ['FLASK'], 'need': 2, 'per_dwarf': 0.5, 'priority': 3},
    {'key': 'door', 'recipe': 'door', 'items': ['DOOR'], 'need': 2, 'priority': 3},
    {'key': 'table', 'recipe': 'table', 'items': ['TABLE'], 'need': 2, 'priority': 4},
    {'key': 'chair', 'recipe': 'chair', 'items': ['CHAIR'], 'need': 2, 'priority': 4},
    {'key': 'bin', 'recipe': 'bin', 'items': ['EMPTY:BIN'], 'need': 10, 'per_dwarf': 0.05, 'priority': 3},
    {'key': 'chest', 'recipe': 'chest', 'items': ['BOX'], 'need': 1, 'priority': 6},
    {'key': 'cabinet', 'recipe': 'cabinet', 'items': ['CABINET'], 'need': 1, 'priority': 6},
    # A cup to drink from: drinking without one is a bad thought (121 dwarves had it in year 260).
    {'key': 'goblet', 'recipe': 'goblet', 'items': ['GOBLET'], 'need': 10, 'per_dwarf': 0.5, 'priority': 4, 'when': 'hard_stone'},
    # Made only when a planned room waits for them (see fortress_rooms.furniture_needed).
    {'key': 'hatch', 'recipe': 'hatch', 'items': ['HATCH_COVER'], 'need': 0, 'priority': 2},
    {'key': 'coffin', 'recipe': 'coffin', 'items': ['COFFIN'], 'need': 0, 'priority': 5},
    {'key': 'quern', 'recipe': 'quern', 'items': ['QUERN'], 'need': 0, 'priority': 6, 'when': 'hard_stone'},
    # Great works (0.69.0): statues of the favourite stone, memorial slabs, racks and stands.
    {'key': 'statue', 'recipe': 'statue', 'items': ['STATUE'], 'need': 0, 'priority': 6, 'when': 'hard_stone'},
    {'key': 'slab', 'recipe': 'slab', 'items': ['SLAB'], 'need': 0, 'priority': 6, 'when': 'hard_stone'},
    {'key': 'weaponrack', 'recipe': 'weaponrack', 'items': ['WEAPONRACK'], 'need': 0, 'priority': 6, 'when': 'hard_stone'},
    {'key': 'armorstand', 'recipe': 'armorstand', 'items': ['ARMORSTAND'], 'need': 0, 'priority': 6, 'when': 'hard_stone'},
    # The jail's restraints (0.70.0): iron chains from the forge.
    {'key': 'chain', 'recipe': 'iron_chain', 'items': ['CHAIN'], 'need': 0, 'priority': 5},
    # The libraries' bookcases (0.77.0), of stone, made when a library waits for them.
    {'key': 'bookcase', 'recipe': 'bookcase', 'items': ['TOOL:ITEM_TOOL_BOOKCASE'], 'need': 0, 'priority': 5, 'when': 'hard_stone'},
    # Trade.
    # Trinkets (0.91.0): 81 dwarves could not satisfy their need to acquire an object,
    # which the game fulfils when they carry trinkets to stores; and 59 wanted to craft.
    # Crafts are kept for every dwarf, not only for the caravans: four for every ten.
    {'key': 'crafts', 'recipe': 'crafts', 'items': CRAFT_TYPES, 'need': 15, 'per_dwarf': 0.4, 'priority': 5, 'when': 'depot'},
)
STONE_MADE = ('door', 'chest', 'cabinet', 'coffin', 'crafts')  # Made of stone at the stoneworker's once the fort has hard stone.
STALL = 2400  # Two game days with jobs queued and nothing made.
SHOPS = {'mechanism': 'mechanic', 'crafts': 'craftsdwarf', 'goblet': 'craftsdwarf', 'statue': 'mason', 'slab': 'mason', 'iron_chain': 'forge',
         'weaponrack': 'mason', 'armorstand': 'mason', 'quern': 'mason', 'bookcase': 'mason',
         'stone_crafts': 'craftsdwarf', 'flask': 'leatherworks', 'stone_door': 'mason', 'stone_chest': 'mason', 'stone_cabinet': 'mason', 'stone_coffin': 'mason'}  # Everything else is the carpenter's.
MIN_LOGS = 5  # Keep a few logs back for walls and the depot.


CRAFTS_CAP = 400  # Trinkets in store at most, however many dwarves want one.


def acquiring(controller, citizens):
    """True while one dwarf in five or more cannot satisfy the need to acquire an object."""
    needs = ((controller.a.get('skills', {}).get('moods') or {}).get('last') or {}).get('needs') or []
    count = dict((n[0], n[1]) for n in needs if isinstance(n, (list, tuple)) and len(n) == 2).get('AcquireObject', 0)
    return citizens > 0 and count * 5 >= citizens


def count_spec():
    """What supply.lua should count: stock name -> item types."""
    return {s['key']: s['items'] for s in STOCKS}


def conditions(controller, state):
    skills = controller.a.get('skills', {})
    return {
        'hard_stone': state.get('hard_boulders', 0) > 0,
        'depot': bool(((skills.get('trade') or {}).get('depot') or {}).get('built')),
    }


def wanted(stock, citizens, scale=1.0):
    return max(0, math.ceil((stock['need'] + stock.get('per_dwarf', 0) * citizens) * scale))


def wants(controller, state, now):
    """Jobs to queue from the stock table, and messages about stalled stocks."""
    memory = controller.a.setdefault('skills', {}).setdefault('stocks', {})
    track = memory.setdefault('track', {})
    plan = memory.get('scale') or {}
    free = state.get('free')
    if free == []:
        free = {}  # An empty Lua table arrives as a list.
    if not isinstance(free, dict):
        return {}, []  # No counts, no guesses.
    jobs = (controller.a.get('skills', {}).get('supply', {}).get('jobs') or {})
    met = conditions(controller, state)
    from fortress_rooms import furniture_needed
    rooms = furniture_needed(controller)  # Furniture the planned rooms still wait for.
    want, stalled, short = {}, [], []
    made = memory.setdefault('made', {})  # Workshop -> when it last turned out a new item.
    logs = state.get('logs')
    for stock in sorted(STOCKS, key=lambda s: s['priority']):
        if stock.get('when') and not met.get(stock['when']):
            continue
        if stock['key'] in STONE_MADE and met.get('hard_stone'):
            # Stone where there is stone: the stoneworkers make these, the carpenter keeps to beds.
            stock = dict(stock, recipe='stone_' + stock['key'])
        from fortress_variety import stock_scale  # The fort's character leans some stocks up or down.
        scale = plan.get(stock['key'], 1.0) * stock_scale(controller.a.get('skills', {}), stock['key'])
        if stock['key'] == 'crafts':  # A charter of trade or content asks for more (0.96.0).
            from fortress_charter import factor
            scale *= factor(controller, 'crafts')
        need = wanted(stock, state.get('citizens', 0), scale) + rooms.get(stock['key'], 0)
        if stock['key'] == 'statue':  # Statues the temples wait for (fortress_faith, 0.100.28).
            need += int(((controller.a.get('skills', {}).get('faith') or {}).get('statues_waiting')) or 0)
        have = free.get(stock['key'], 0)
        if stock['key'] == 'crafts' and acquiring(controller, state.get('citizens', 0)) and have < CRAFTS_CAP:
            # Trinkets keep coming while many dwarves cannot acquire one (0.92.0): the game
            # fulfils the need when a dwarf carries a new trinket to the stores, so a full
            # store satisfies nobody. Six more are always in hand, up to the cap.
            need = max(need, have + 6)
        record = track.setdefault(stock['key'], {})
        if have >= need:
            track[stock['key']] = {}
            continue
        short.append(stock['key'])
        # Stalled: jobs waiting and no new item for two days, while the workshop
        # that makes it produced nothing else either (a busy carpenter is not stuck).
        shop = SHOPS.get(stock['recipe'], 'carpenter')
        if have > record.get('have', have):
            made[shop] = now
        if jobs.get(stock['recipe']) and have <= record.get('have', have):
            record.setdefault('since', now)
            quiet = now - made.get(shop, record['since'])
            if now - record['since'] >= STALL and quiet >= STALL and not record.get('reported'):
                record['reported'] = True
                stalled.append(stock['key'])
        else:
            record.pop('since', None)
            record.pop('reported', None)
        record['have'] = have
        if logs is not None and logs < MIN_LOGS and SHOPS.get(stock['recipe'], 'carpenter') in ('carpenter', 'craftsdwarf'):
            continue  # No wood to spare: report, do not queue.
        want[stock['recipe']] = max(want.get(stock['recipe'], 0), math.ceil(need * 1.5) - have)
    memory.update(short=short, free=free, low_wood=logs is not None and logs < MIN_LOGS)
    return want, stalled
