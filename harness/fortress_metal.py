"""Metal and gems by rule: fuel, smelting, an iron kit for the squad, cut gems.

The chain, as the game has it: logs burn to charcoal at a wood furnace; an ore
boulder and one charcoal make four bars at a smelter; a forge (which needs an
anvil to be built) turns bars and one charcoal into each piece. A full kit is a
battle axe, shield, helm, mail shirt, breastplate, greaves, gauntlets and high
boots: twelve bars and eight charcoal a dwarf. Rough gems are cut at a
jeweller's. Jobs go straight into the furnaces and workshops (direct_jobs.lua),
which also reports what there is to work with.
"""
KIT = [('iron_battle_axe', 1), ('iron_shield', 1), ('iron_helm', 1), ('iron_mail_shirt', 2),
       ('iron_breastplate', 3), ('iron_greaves', 2), ('iron_gauntlets', 1), ('iron_high_boots', 1)]
IRON_ORES = ('MAGNETITE', 'HEMATITE', 'LIMONITE')
WHOLE_IRON, WHOLE_STEEL = 120, 40   # 0.100.448: bars kept once every soldier has his kit: the ore is smelted on, and steel made of it
IRON_BARS_KEPT = 20   # Iron bars kept in store for anvils, picks and new kit (0.100.243).
MIN_LOGS = 20  # Keep wood for furniture and walls.
# Alloys (0.100.248): (job name, the alloy's bars, the bars it is made from). Brassvessels held 1522 copper,
# 76 tin and 24 zinc bars, and no bronze or brass.
ALLOYS = (('bronze', 'BRONZE', ('COPPER', 'TIN')), ('brass', 'BRASS', ('COPPER', 'ZINC')))
ALLOY_KEPT = 20   # The owner's floor: twenty of everything the fort can make.
ALLOY_SPARE = 5   # Bars of each part left for other work.


def members(controller):
    return ((controller.a.get('skills', {}).get('defence') or {}).get('squad') or {}).get('members', 0)


PAIRS = ('iron_gauntlets', 'iron_high_boots')  # One forging makes a pair: two items a dwarf.
RESERVE = 10  # The owner's rule: ten spare pieces of each kind in store, beyond what the squads wear.
ROUGH_KEPT = 10  # Rough gems never cut: strange moods ask for them (0.100.150).


def kit_missing(metal, squad, worn=None, reserve=RESERVE):
    """(piece, bars a forging, forgings still needed) for every piece the squad lacks.

    With `worn` (the defence rule's count of members lacking each piece and the
    free pieces lying about), only what no member wears and nobody can pick up
    is forged; otherwise every iron piece in the fort counts."""
    if isinstance(worn, dict) and isinstance(worn.get('kit_lacking'), dict):
        lacking, free = worn['kit_lacking'], worn.get('kit_free') if isinstance(worn.get('kit_free'), dict) else {}
        # 0.100.129: the members' count is taken once a season; pieces forged since then are counted from the fort's stock,
        # which is fresh every round. Brassvessels forged 82 shields and 70 helms for forty soldiers on a count hours old.
        stock = metal.get('kit') if isinstance(metal.get('kit'), dict) else {}
        missing = []
        for name, bars in KIT:
            each = 2 if name in PAIRS else 1
            short_items = lacking.get(name, 0) * each + max(RESERVE, reserve) - free.get(name, 0)
            if name in stock:
                short_items = min(short_items, squad * each + max(RESERVE, reserve) - stock.get(name, 0))
            forgings = -(-short_items // each)
            if forgings > 0:
                missing.append((name, bars, forgings))
        return missing
    kit = metal.get('kit') if isinstance(metal.get('kit'), dict) else {}
    missing = []
    for name, bars in KIT:
        each = 2 if name in PAIRS else 1
        short = squad * each - kit.get(name, 0)
        if short > 0:
            missing.append((name, bars, -(-short // each)))
    return missing


def steel_missing(metal, squad):
    """0.100.448: (piece, bars a forging, forgings) in steel for a squad whose iron kit is whole. At Hallcages three smelters and
    three forges stood idle beside 106 boulders of iron ore, flux, coke and 23 bars of steel, because all thirty wore iron."""
    have = metal.get('kit_steel')
    if not isinstance(have, dict) or not squad:
        return []
    out = []
    for name, bars in KIT:
        each = 2 if name in PAIRS else 1
        short = squad * each - have.get(name, 0)
        if short > 0:
            out.append((name, bars, -(-short // each)))
    return out


def kit_complete(controller):
    """Enough made to order the iron uniform: a weapon for every member (0.100.129). Pieces still to come are worn as
    they are made, as in the game; waiting for every piece kept Brassvessels' forty soldiers in their clothes while
    seventy helms and eighty shields lay in store."""
    metal = (controller.a.get('skills', {}).get('supply') or {}).get('metal') or {}
    squad = members(controller)
    kit = metal.get('kit') if isinstance(metal.get('kit'), dict) else {}
    return squad > 0 and kit.get('iron_battle_axe', 0) >= squad


def miners_wanted(citizens):
    """One miner for every twelve dwarves, never under three: the digging
    (farms, bedrooms, new levels) has to keep pace with the dwarves."""
    return max(3, (citizens or 0) // 12)


COKE_ENOUGH = 200    # Bars of fuel in store beyond which coal is left as it is.


def wants(controller, state):
    """Jobs for the furnaces, forge and jeweller, from what direct_jobs last reported."""
    skills = controller.a.get('skills', {})
    if not ((skills.get('rooms') or {}).get('rooms') or {}).get('deep_hall'):
        return {}  # Metal starts with the stone quarter.
    metal = (skills.get('supply') or {}).get('metal')
    if not isinstance(metal, dict):
        return {'charcoal': 0}  # Ask once with nothing queued, to learn what there is.
    want = {}
    ores = metal.get('ores') if isinstance(metal.get('ores'), dict) else {}
    fuel, bars = metal.get('fuel', 0), metal.get('iron_bars', 0)
    # Forgings already waiting in the forge count as made, or the kit is made twice over.
    queued = (controller.a.get('skills', {}).get('supply') or {}).get('jobs') or {}
    defence = controller.a.get('skills', {}).get('defence') or {}
    worn = defence.get('kit') or defence.get('last')
    from fortress_variety import reserve  # Ten spare pieces at least; a martial fort keeps up to fifteen.
    bronze_name = lambda n: 'bronze' + n[4:] if n.startswith('iron_') else None
    steel_name = lambda n: 'steel' + n[4:] if n.startswith('iron_') else None   # 0.100.311
    waiting = lambda n: queued.get(n, 0) + queued.get(bronze_name(n), 0) + queued.get(steel_name(n), 0)
    missing = [(name, cost, count - waiting(name))
               for name, cost, count in kit_missing(metal, members(controller), worn, reserve(controller.a.get('skills', {})))
               if count - waiting(name) > 0]
    # An anvil for each forge waiting for one, first of all: a forge without its anvil is never built (0.100.138).
    anvils = (metal.get('forges_waiting') or 0) - (metal.get('anvils_free') or 0) - queued.get('iron_anvil', 0)
    if anvils > 0:
        missing.insert(0, ('iron_anvil', 1, anvils))
    # A pick for each miner the fort should have, before the heavy armour.
    if metal.get('picks') is not None:
        # Or for every dwarf who holds the mining labour (0.95.1: seventeen did and
        # twelve picks existed, so five 'miners' could not dig), twenty at most.
        crew = max(miners_wanted(state.get('citizens')), min(20, metal.get('miners') or 0),
                   (metal.get('miners') or 0) + (skills.get('metal') or {}).get('picks_extra', 0) if (skills.get('metal') or {}).get('picks_extra') else 0)
        picks = crew - metal['picks'] - queued.get('iron_pick', 0)
        if picks > 0:
            missing.insert(0, ('iron_pick', 1, picks))
    bars_needed = sum(b * n for _, b, n in missing)
    iron_ore = sum(ores.get(o, 0) for o in IRON_ORES)
    work_ahead = (1 if ores else 0) + (1 if missing else 0)
    # Fuel first: nothing else in the chain moves without it.
    boost = (skills.get('metal') or {}).get('charcoal_boost', 0)  # A way round asked for more (0.100.122).
    if work_ahead and fuel < 10 + 2 * len(missing) + boost and (state.get('logs') or 0) > MIN_LOGS:
        want['charcoal'] = (10 if (state.get('logs') or 0) > 50 else 5) + boost  # Spread over the wood furnaces.
    # Every smelting and forging burns one charcoal: never queue more than there is fuel for.
    budget = fuel
    # 0.100.446: coal first of all: a bar of fuel burnt gives nine back, or five from lignite.
    if fuel < COKE_ENOUGH:
        for name in ('coke_bituminous', 'coke_lignite'):
            n = min(3 - queued.get(name, 0), metal.get(name.replace('coke', 'coal')) or 0, budget)
            if n > 0:
                want[name] = n
                budget -= n
    # 0.100.122: forge first with the bars on hand, smelt with the fuel left. Brassvessels held 105 iron bars and 40
    # soldiers without armour while every charcoal went to smelting more ore.
    spend = bars
    # 0.100.378: steel before iron. Two iron bars and two flux stones come back as two steel bars, so nothing is lost by it,
    # but the kit took every iron bar first and in all Brassvessels' years no steel was made. While flux lies in reach and
    # soldiers want kit, two iron bars and the fuel are set by for the smelter.
    steel_first = None
    if (metal.get('flux') or 0) >= 1 and spend >= 2 and budget >= 6 and any(n.startswith('iron_') for n, _, _ in missing):
        have = metal.get('bars') if isinstance(metal.get('bars'), dict) else {}
        steel_first = 'steel' if have.get('PIG_IRON', 0) >= 1 else 'pig_iron'
        if not queued.get(steel_first, 0):
            want[steel_first] = 1
        spend -= 2
        budget -= 1
    for name, cost, count in missing:  # In order: axe and shield before the heavy plate.
        afford = min(count, 3, spend // cost, budget)  # Up to three a cycle: there are three forges.
        if afford > 0:
            want[name] = afford
            spend -= cost * afford
            budget -= afford
    # 0.100.311: steel first, the best the forge can make, while steel bars are in store: the kit is forged in steel
    # before iron is spent on it.
    bars_of = metal.get('bars') if isinstance(metal.get('bars'), dict) else {}
    steel = bars_of.get('STEEL', 0)
    for name, cost, count in missing:
        if not name.startswith('iron_') or name in ('iron_anvil', 'iron_pick'):
            continue
        afford = min(count, 3, steel // cost, budget)
        if afford > 0:
            want['steel' + name[4:]] = afford
            steel -= cost * afford
            budget -= afford
            if want.get(name):   # The iron set for the same pieces is spent elsewhere.
                want[name] = max(0, want[name] - afford) or want.pop(name)
    # 0.100.270: what the iron cannot cover is forged in bronze (Brassvessels: 0 iron bars, 23 bronze, soldiers short).
    bars_of = metal.get('bars') if isinstance(metal.get('bars'), dict) else {}
    bronze = bars_of.get('BRONZE', 0) - ALLOY_SPARE
    for name, cost, count in missing:
        if not name.startswith('iron_') or name in ('iron_anvil', 'iron_pick'):
            continue
        left = count - want.get(name, 0)
        afford = min(left, 3, max(0, bronze) // cost, budget)
        if afford > 0:
            want[bronze_name(name)] = afford
            bronze -= cost * afford
            budget -= afford
    # 0.100.448: a whole kit in iron is followed by one in steel, a kind at a time, so a squad changes all together.
    better = [] if missing else steel_missing(metal, members(controller))
    steel -= sum(cost * queued.get(steel_name(n), 0) for n, cost in KIT)      # 0.100.451: bars already asked for by the forges
    # 0.100.456: an iron axe for each volunteer who has none to drill with, so the steel is left to the soldiers.
    drill = ((defence.get('last') or {}).get('volunteers') or {}).get('iron_short') or 0
    if not missing and drill > 0 and bars_of.get('IRON', bars) > IRON_BARS_KEPT + 3 and budget >= 4:
        want['iron_battle_axe'] = min(6, drill)
        budget -= want['iron_battle_axe']
    if better:
        name, cost, count = better[0]
        afford = min(count - queued.get(steel_name(name), 0), 3, steel // cost, max(0, budget - 4))
        if afford > 0:
            want[steel_name(name)] = afford + queued.get(steel_name(name), 0)
            budget -= afford
        iron = bars_of.get('IRON', bars) - IRON_BARS_KEPT      # what anvils and picks need stays
        if (metal.get('flux') or 0) >= 1 and steel < WHOLE_STEEL and iron >= 2 and budget >= 4:
            pig = bars_of.get('PIG_IRON', 0)
            if pig:
                want['steel'] = min(3, pig, iron)
            if pig < 3:
                want['pig_iron'] = min(3, iron // 2)
            budget -= want.get('steel', 0) + want.get('pig_iron', 0)
    # Iron while the kit needs bars, and always until IRON_BARS_KEPT are in store (0.100.243: with the kit counted
    # complete, Brassvessels smelted native silver beside two magnetite boulders and held 0 iron bars, 1518 copper).
    for ore in IRON_ORES:  # Other ores one at a time, for trade.
        if ores.get(ore) and (spend < bars_needed or bars < (IRON_BARS_KEPT if missing else WHOLE_IRON)) and budget >= 1:
            want['smelt_' + ore] = min(2, budget)
            budget -= want['smelt_' + ore]
    if (not missing and bars >= IRON_BARS_KEPT) or not iron_ore:
        for ore in sorted(ores):
            if ore not in IRON_ORES and budget >= 4:
                want['smelt_' + ore] = 1
                budget -= 1
    # 0.100.248: bronze and brass from the bars there are to spare, kept at ALLOY_KEPT, with fuel left over.
    bars_of = metal.get('bars') if isinstance(metal.get('bars'), dict) else {}
    for name, out, parts in ALLOYS:
        kept = ALLOY_KEPT + (min(60, bars_needed) if name == 'bronze' and missing and bars < bars_needed else 0)
        if budget >= 4 and bars_of.get(out, 0) < kept and all(bars_of.get(p, 0) >= ALLOY_SPARE for p in parts):
            want['alloy_' + name] = 1
            budget -= 1
    # 0.100.311 (production chain 'steel'): pig iron, then steel, from spare iron bars and flux stone, kept at
    # ALLOY_KEPT steel bars, with fuel left over and iron kept for what the kit still needs.
    iron_spare = bars_of.get('IRON', bars) - min(bars_needed, 30) - ALLOY_SPARE
    if not steel_first and not better and budget >= 4 and (metal.get('flux') or 0) >= 1 and bars_of.get('STEEL', 0) < ALLOY_KEPT and iron_spare >= 2:
        if bars_of.get('PIG_IRON', 0) >= 1:
            want['steel'] = 1
        else:
            want['pig_iron'] = 1
        budget -= 1
    # 0.100.150: a few rough gems are kept uncut. The jewellers had cut every one, and a possessed child's strange
    # mood at Brassvessels demanded a rough gem the fort no longer had.
    if (metal.get('rough_gems') or 0) > ROUGH_KEPT and not ((controller.a.get('skills') or {}).get('strangemood') or {}).get('wants_gems'):
        want['cut_gems'] = min(3, metal['rough_gems'] - ROUGH_KEPT)
    return want
