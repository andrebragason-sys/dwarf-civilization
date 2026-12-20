"""Food that grows with the fortress.

The farms are planted by DFHack's autofarm, which stops planting a crop once
the store holds its threshold. The threshold was fixed at 90 plump helmets,
set when the fort had seven dwarves: with forty-seven the store fell to two
meals a head while brewing went on eating the same plants. Three fixed rules:

  1. The threshold follows the dwarves: twelve plump helmets each (eight to
     eat in a year, the rest to brew), never under 90.
  2. Farm plots follow the dwarves: three tiles for every two dwarves; the
     rooms rule digs another plot under the shallow fort when there are fewer.
     (Measured in play: new planters bring in about one plant a tile every
     twenty-five days, so three tiles for four dwarves only breaks even.)
  3. Food comes before drink: while the store holds less than four meals a
     head, nothing is brewed unless drink falls under three a head (the well
     gives water; nothing replaces food).
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'food.lua').read_text(encoding='utf-8')
PLUMP_PER_DWARF = 12
MIN_PLUMP = 90
TILES_PER_DWARF = 1.5
MEALS_BEFORE_BREWING = 4   # Food per dwarf below which brewing waits.
ENOUGH = 500               # The owner's line: above it (and five a dwarf), farming is not the fort's focus.
ENOUGH_PER_DWARF = 5
SEASON = 403200 // 4
FALL = 0.8                 # A store a fifth smaller than a season ago is a falling store.
DRINK_FLOOR = 3            # Drinks per dwarf below which brewing goes on regardless.


def plump_target(citizens):
    return max(MIN_PLUMP, PLUMP_PER_DWARF * max(citizens, 1))


def food(steward, snapshot, plump, set_threshold):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'plump': plump, 'set': set_threshold}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'FOOD_RESULT:' not in output:
        raise RuntimeError('No food receipt')
    return json.JSONDecoder().raw_decode(output.split('FOOD_RESULT:', 1)[1].lstrip())[0]


def floor(citizens):
    return max(ENOUGH, ENOUGH_PER_DWARF * (citizens or 0))


def choose_mode(memory, stock, citizens, now):
    """'enough' (other work comes first) or 'farming' (the fort's focus), and why.

    Enough once the store is over the floor and not falling. Back to farming,
    for a whole season, when it drops under the floor or is a fifth smaller
    than a season ago. Returns (mode, reason) and keeps a short history."""
    history = [h for h in memory.get('history', []) if 0 <= now - h[0] <= SEASON + 2400]
    history.append([now, stock])
    memory['history'] = history[-40:]
    mode, line = memory.get('mode', 'farming'), floor(citizens)
    season_ago = [s for t, s in history if now - t >= SEASON * 3 // 4]
    falling = bool(season_ago) and stock < FALL * max(season_ago)
    if mode == 'enough':
        if stock < line:
            return 'farming', 'the store fell to %d, under %d' % (stock, line)
        if falling:
            return 'farming', 'the store fell from %d to %d this season' % (max(season_ago), stock)
        return 'enough', None
    if now < memory.get('farming_until', 0):
        return 'farming', None   # A season of farming, once begun, is finished.
    if stock >= line and not falling:
        return 'enough', 'the store holds %d, over %d' % (stock, line)
    return 'farming', None


def step(controller, snapshot):
    """Count the food and the farms; decide whether food is the fort's focus;
    keep autofarm's threshold to match. Called from the supply rule."""
    from fortress_rules import game_now
    memory = controller.a.setdefault('skills', {}).setdefault('food', {})
    citizens = max(snapshot.get('citizens') or 0, snapshot.get('dwellers') or 0)  # Residents eat too (0.100.95).
    counted = food(controller.steward, snapshot, None, False)
    stock = counted.get('food') or 0
    now = game_now(snapshot)
    before = memory.get('mode', 'farming')
    mode, reason = choose_mode(memory, stock, citizens, now)
    # The season's council chose food (0.75.0): the farms work this season whatever the store holds.
    from fortress_seasoncouncil import choice
    if choice(controller.a.get('skills', {}), 'focus') == 'food':
        mode, reason = 'farming', 'the season\'s council set the season to food'
    messages = []
    if mode != before:
        memory['mode'] = mode
        memory['since'] = now
        if mode == 'farming':
            memory['farming_until'] = now + SEASON
        controller.loop.event('food_focus', mode=mode, reason=reason, food=stock, citizens=citizens)
        messages.append(('Food: %s, enough for now; the farmers turn to other work and no new plots are dug.' if mode == 'enough'
                         else 'Food: %s; the fort turns back to farming for a season.') % reason)
    # Enough: plant only to keep the store where it is. Farming: twelve plump helmets a dwarf.
    target = max(MIN_PLUMP, stock) if mode == 'enough' else plump_target(citizens)
    state = counted
    if counted.get('threshold') != target:
        state = food(controller.steward, snapshot, target, True)
    memory.update(food=stock, farm_tiles=state.get('farm_tiles'), plots=state.get('plots'),
                  planted=state.get('planted'), threshold=state.get('threshold'), citizens=citizens, mode=mode)
    # The planting target moves with every count in quiet times: say it only when it moves far.
    said = memory.get('threshold_said') or 0
    if state.get('was') is not None and state.get('threshold') == target and abs(target - said) > max(60, said // 5):
        memory['threshold_said'] = target
        controller.loop.event('farm_threshold', was=state['was'], now=target, citizens=citizens)
        messages.append('Food: the farms are told to keep %d plump helmets in store (it was %d).' % (target, state['was']))
    # Other crops for other drinks (0.97.2): the farms grew plump helmets alone (every
    # plot, every season; autofarm's default is nought), and 99% of the drink was one
    # wine. Sweet pods, cave wheat and pig tails are kept too, so the stills have a choice.
    keep = variety_keep(citizens)
    if memory.get('variety_keep') != keep:
        try:
            controller.steward._run('lua', "dfhack.run_command_silent('autofarm','threshold','%d',%s)" % (
                keep, ','.join("'%s'" % c for c in VARIETY_CROPS)))
            memory['variety_keep'] = keep
            controller.loop.event('farm_variety', keep=keep, crops=list(VARIETY_CROPS))
            messages.append('Food: the farms also keep %d each of %s in store, for drinks of other kinds.' % (
                keep, 'sweet pods, cave wheat and pig tails'))
        except Exception as exc:
            controller.loop.event('farm_variety_failed', error=str(exc)[:200])
    return ' '.join(messages) or None


VARIETY_CROPS = ('POD_SWEET', 'GRASS_WHEAT_CAVE', 'GRASS_TAIL_PIG')  # Underground, and each brews its own drink.


def variety_keep(citizens):
    """How many of each other crop the farms keep: half a dwarf's worth each, thirty at least."""
    return max(30, (citizens or 0) // 2)


def brewing_waits(controller, drink, citizens):
    """True while food is too short to turn plants into drink."""
    memory = (controller.a.get('skills') or {}).get('food') or {}
    stock = memory.get('food')
    if stock is None or memory.get('mode') == 'enough' or memory.get('brew_anyway'):
        return False
    people = max(citizens, 1)
    return stock < MEALS_BEFORE_BREWING * people and drink >= DRINK_FLOOR * people


def farms_short(skills, citizens, growing_tiles=0):
    """True when the plots built and coming are fewer than the dwarves need."""
    tiles = (skills.get('food') or {}).get('farm_tiles')
    if tiles is None or (skills.get('food') or {}).get('mode') == 'enough':
        return False
    return tiles + growing_tiles < TILES_PER_DWARF * citizens
