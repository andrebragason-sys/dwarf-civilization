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
    {'key': 'goblet', 'recipe': 'goblet', 'items': ['GOBLET'], 'need': 10, 'per_dwarf': 1.0, 'priority': 4, 'when': 'hard_stone'},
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
    # Everything else the fort can make, twenty of each (0.100.192; owner 2026-12-17 08:13: "make sure we produce at
    # least 20 of every type of thing that can be produced (so we have that in stock), for things amounts are not set
    # specifically to keep amounts of"). The FLOOR below lifts every stock above to twenty as well.
    {'key': 'splint', 'recipe': 'splint', 'items': ['SPLINT'], 'need': 0, 'priority': 7},
    {'key': 'crutch', 'recipe': 'crutch', 'items': ['CRUTCH'], 'need': 0, 'priority': 7},
    # 0.100.215: a traction bench for every hospital that waits for one (fortress_medical sets the demand from traction.lua).
    {'key': 'traction_bench', 'recipe': 'traction_bench', 'items': ['TRACTION_BENCH'], 'need': 0, 'priority': 3},
    {'key': 'cage', 'recipe': 'cage', 'items': ['CAGE'], 'need': 0, 'priority': 7},
    {'key': 'jug', 'recipe': 'jug', 'items': ['TOOL:ITEM_TOOL_JUG'], 'need': 0, 'priority': 7},
    {'key': 'minecart', 'recipe': 'minecart', 'items': ['TOOL:ITEM_TOOL_MINECART'], 'need': 0, 'priority': 8},
    {'key': 'large_pot', 'recipe': 'large_pot', 'items': ['TOOL:ITEM_TOOL_LARGE_POT'], 'need': 0, 'priority': 7, 'when': 'hard_stone'},
    {'key': 'nest_box', 'recipe': 'nest_box', 'items': ['TOOL:ITEM_TOOL_NEST_BOX'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    # 0.100.363: stone hives for beekeeping (the clay-hive work orders never became jobs; stone hives are the craftsdwarf's).
    {'key': 'hive', 'recipe': 'hive', 'items': ['TOOL:ITEM_TOOL_HIVE'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    # 0.100.335: toys by direct job (the toy work orders never became jobs); twenty kept by the floor.
    {'key': 'toy', 'recipe': 'toy', 'items': ['TOY'], 'need': 0, 'priority': 8},
    {'key': 'scroll_rollers', 'recipe': 'scroll_rollers', 'items': ['TOOL:ITEM_TOOL_SCROLL_ROLLERS'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'altar', 'recipe': 'altar', 'items': ['TOOL:ITEM_TOOL_ALTAR'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'pedestal', 'recipe': 'pedestal', 'items': ['TOOL:ITEM_TOOL_PEDESTAL'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'floodgate', 'recipe': 'floodgate', 'items': ['FLOODGATE'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'grate', 'recipe': 'grate', 'items': ['GRATE'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'millstone', 'recipe': 'millstone', 'items': ['MILLSTONE'], 'need': 0, 'priority': 8, 'when': 'hard_stone'},
    {'key': 'rope', 'recipe': 'rope', 'items': ['CHAIN@plant', 'CHAIN@silk', 'CHAIN@yarn'], 'need': 0, 'priority': 7, 'when': 'cloth'},
    {'key': 'bag', 'recipe': 'bag', 'items': ['BOX@plant', 'BOX@silk', 'BOX@yarn'], 'need': 0, 'priority': 7, 'when': 'cloth'},
    {'key': 'backpack', 'recipe': 'backpack', 'items': ['BACKPACK'], 'need': 0, 'priority': 7, 'when': 'leather'},
    {'key': 'quiver', 'recipe': 'quiver', 'items': ['QUIVER'], 'need': 0, 'priority': 7, 'when': 'leather'},
    # A base of ten of every kind of material a strange mood can demand (owner, same message: "keep 10 plant and silk
    # cloth on hand ... attempt to have at least base amount of 10 of every type of resource"). Those the fort can make
    # are made; the rest (recipe None) are counted and reported short, for trade and the hunters.
    {'key': 'silk_cloth', 'recipe': 'weave_silk', 'items': ['CLOTH@silk'], 'need': 10, 'priority': 3, 'when': 'silk_thread', 'resource': True},
    {'key': 'plant_cloth', 'recipe': 'weave_plant', 'items': ['CLOTH@plant'], 'need': 10, 'priority': 3, 'when': 'plant_thread', 'resource': True},
    {'key': 'plant_thread', 'recipe': 'process_thread', 'items': ['THREAD@plant'], 'need': 10, 'priority': 3, 'when': 'thread_plants', 'resource': True},
    # 0.100.278: plaster powder for the hospital's casts (production chains: 'Plaster for casts (gypsum)'), burnt from
    # gypsum boulders at the kiln into empty cloth bags.
    {'key': 'plaster', 'recipe': 'plaster', 'items': ['POWDER_MISC@plaster'], 'need': 5, 'priority': 4, 'when': 'gypsum'},
    {'key': 'yarn_cloth', 'recipe': None, 'items': ['CLOTH@yarn'], 'need': 10, 'priority': 9, 'resource': True},
    {'key': 'leather', 'recipe': None, 'items': ['SKIN_TANNED'], 'need': 10, 'priority': 9, 'resource': True},
    {'key': 'rough_gems', 'recipe': None, 'items': ['ROUGH'], 'need': 10, 'priority': 9, 'resource': True},
    {'key': 'cut_gems', 'recipe': None, 'items': ['SMALLGEM'], 'need': 10, 'priority': 9, 'resource': True},
    {'key': 'metal_bars', 'recipe': None, 'items': ['BAR@metal'], 'need': 10, 'priority': 9, 'resource': True},
    {'key': 'logs', 'recipe': None, 'items': ['WOOD'], 'need': 10, 'priority': 9, 'resource': True},
    # Counted for the base checks above (what the next step is made from), never made here.
    {'key': 'silk_thread', 'recipe': None, 'items': ['THREAD@silk'], 'need': 0, 'priority': 9, 'count_only': True},
    {'key': 'thread_plants', 'recipe': None, 'items': ['PLANT@thread'], 'need': 0, 'priority': 9, 'count_only': True},
    {'key': 'any_cloth', 'recipe': None, 'items': ['CLOTH'], 'need': 0, 'priority': 9, 'count_only': True},
    {'key': 'gypsum_boulders', 'recipe': None, 'items': ['BOULDER@gypsum'], 'need': 0, 'priority': 9, 'count_only': True},
    {'key': 'empty_bags', 'recipe': None, 'items': ['EMPTY:BOX@plant', 'EMPTY:BOX@silk', 'EMPTY:BOX@yarn'], 'need': 0,
     'priority': 9, 'count_only': True},
)
FLOOR = 20  # Twenty of every made thing whose amount nobody set...
NO_FLOOR = ('wheelbarrow', 'barrel', 'bin', 'flask', 'goblet', 'chain', 'traction_bench', 'plaster')  # ...except what the owner set (wheelbarrows, barrels,
# bins, waterskins, goblets) and iron chains (iron goes to the squads' kit first).
FLOOR_STEP = 5  # A stock raised only by the floor is queued five at a time, so twenty kinds do not flood the workshops.
STONE_MADE = ('door', 'chest', 'cabinet', 'coffin', 'crafts', 'table', 'chair', 'hatch')  # Made of stone at the stoneworker's once the fort has hard stone.
STALL = 2400  # Two game days with jobs queued and nothing made.
SHOPS = {'mechanism': 'mechanic', 'crafts': 'craftsdwarf', 'goblet': 'craftsdwarf', 'statue': 'mason', 'slab': 'mason', 'iron_chain': 'forge',
         'weaponrack': 'mason', 'armorstand': 'mason', 'quern': 'mason', 'bookcase': 'mason',
         'stone_crafts': 'craftsdwarf', 'flask': 'leatherworks', 'stone_door': 'mason', 'stone_chest': 'mason', 'stone_cabinet': 'mason', 'stone_coffin': 'mason',
         'stone_table': 'mason', 'stone_chair': 'mason', 'stone_hatch': 'mason', 'floodgate': 'mason', 'grate': 'mason',
         'millstone': 'mason', 'altar': 'mason', 'pedestal': 'mason', 'large_pot': 'stonecrafter', 'nest_box': 'stonecrafter', 'hive': 'stonecrafter',
         'scroll_rollers': 'stonecrafter', 'rope': 'clothier', 'bag': 'clothier', 'backpack': 'leatherworks',
         'quiver': 'leatherworks', 'weave_silk': 'loom', 'weave_plant': 'loom', 'process_thread': 'farmer', 'plaster': 'kiln'}  # Everything else is the carpenter's.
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


def floor_need(stock, need):
    """0.100.192: at least FLOOR of every made stock, unless the owner set the amount or it is a material."""
    if stock.get('resource') or stock.get('count_only') or not stock.get('recipe') or stock['key'] in NO_FLOOR:
        return need, False
    return (FLOOR, True) if need < FLOOR else (need, False)


def conditions(controller, state):
    skills = controller.a.get('skills', {})
    return {
        'hard_stone': state.get('hard_boulders', 0) > 0,
        'depot': bool(((skills.get('trade') or {}).get('depot') or {}).get('built')),
        # 0.100.192: what the next step is made of (free counts from supply.lua).
        'cloth': ((state.get('free') or {}).get('any_cloth') or 0) >= 3 if isinstance(state.get('free'), dict) else False,
        'leather': _free(state, 'leather') >= 2,
        'silk_thread': _free(state, 'silk_thread') >= 1,
        'plant_thread': _free(state, 'plant_thread') >= 1,
        'thread_plants': _free(state, 'thread_plants') >= 1,
        'gypsum': _free(state, 'gypsum_boulders') >= 1 and _free(state, 'empty_bags') >= 1,  # 0.100.278
    }


def _free(state, key):
    free = state.get('free')
    return (free.get(key) or 0) if isinstance(free, dict) else 0


def demand_for(memory, key, now):
    """0.100.215: extra items asked for by other rules (the hospital's benches, what cancelled jobs said they lacked),
    each {'n': count, 'until': game tick}; past its time a demand lapses."""
    entry = (memory.get('demand') or {}).get(key)
    if not isinstance(entry, dict):
        return 0
    until = entry.get('until')
    if until is not None and now is not None and now > until:
        return 0
    return max(0, int(entry.get('n') or 0))


def ask(controller, key, n, until, now=None, replace=False):
    """Raise the demand for a stock until a game tick; `replace` sets it outright (a count measured afresh)."""
    demand = controller.a.setdefault('skills', {}).setdefault('stocks', {}).setdefault('demand', {})
    old = demand.get(key) or {}
    live = not replace and old and (now is None or (old.get('until') or 0) >= now)
    demand[key] = {'n': max(n, old.get('n') or 0) if live else n,
                   'until': max(until, old.get('until') or 0) if live else until}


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
    lacking = []  # 0.100.192: materials under their base of ten that the fort cannot make.
    for stock in sorted(STOCKS, key=lambda s: s['priority']):
        if stock.get('count_only'):
            continue
        if not stock.get('recipe'):
            if stock.get('need') and free.get(stock['key'], 0) < stock['need']:
                lacking.append(stock['key'])
            continue
        if stock.get('when') and not met.get(stock['when']):
            if stock.get('resource') and free.get(stock['key'], 0) < stock['need']:
                lacking.append(stock['key'])
            continue
        if stock['key'] in STONE_MADE and met.get('hard_stone'):
            # Stone where there is stone: the stoneworkers make these, the carpenter keeps to beds.
            stock = dict(stock, recipe='stone_' + stock['key'])
        from fortress_variety import stock_scale  # The fort's character leans some stocks up or down.
        scale = plan.get(stock['key'], 1.0) * stock_scale(controller.a.get('skills', {}), stock['key'])
        if stock['key'] == 'crafts':  # A charter of trade or content asks for more (0.96.0).
            from fortress_charter import factor
            scale *= factor(controller, 'crafts')
            scale *= ((controller.a.get('skills') or {}).get('trade') or {}).get('wares', 1.0)   # fortress_bottleneck's lever
        need = wanted(stock, state.get('citizens', 0), scale) + rooms.get(stock['key'], 0) + demand_for(memory, stock['key'], now)
        own = need
        need, floored = floor_need(stock, need)
        if stock['key'] == 'statue':  # Statues the temples wait for (fortress_faith, 0.100.28).
            need += int(((controller.a.get('skills', {}).get('faith') or {}).get('statues_waiting')) or 0)
        have = free.get(stock['key'], 0)
        if stock['key'] == 'goblet':   # 0.100.415: cups carried to the depot for sale serve nobody at table.
            kept = (((((controller.a.get('skills') or {}).get('trade') or {}).get('last') or {}).get('cups')) or {}).get('kept')
            have = have if kept is None else min(have, kept)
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
        count = math.ceil(need * 1.5) - have
        if floored:  # Raised to the floor: five at a time, or the stock's own refill if that is more.
            count = max(math.ceil(own * 1.5) - have, min(FLOOR_STEP, FLOOR - have))
        want[stock['recipe']] = max(want.get(stock['recipe'], 0), count)
    memory.update(short=short, free=free, low_wood=logs is not None and logs < MIN_LOGS, lacking=lacking)
    return want, stalled
