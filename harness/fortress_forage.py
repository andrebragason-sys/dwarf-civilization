"""Forage: food from what grows around the fort (0.100.114; Brassvessels, owner 2026-12-15: "continue ... until ollama
can quickly and easily play dwarf fortress like a human player").

Brassvessels had 22 dwarves and four meals. The food count said 142, because it counted 139 fallen hazel and willow
leaves, which nobody can eat; both farm plots were underground while every seed the fort held was a surface crop, so
nothing was ever planted; and thousands of bilberry bushes, onions, string beans and grapes stood in sight on the
ground above. What a player does, and this does, once a game day while the store is short:

  1. Gather: keep the nearest edible shrubs the dwarves can see and walk to marked for gathering (four a dwarf, at
     most 150 at once). Everybody gathers plants in the default work details.
  2. Farm the surface: when the fort's seeds are surface crops and the surface plots are fewer than a tile and a half
     a dwarf, lay out 5x4 plots on open, dry soil near the way in, and tell autofarm to keep those crops in store
     (autofarm plants each plot with what can grow there).
  3. Famine: below three meals a dwarf, the herd rule may take untrained dogs (keeping four) and the core asks for a
     butcher's shop (fortress_herd, fortress_core).
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'forage.lua').read_text(encoding='utf-8')
DAY = 1200
SHORT_PER_HEAD = 6       # Below this much edible food a dwarf, the dwarves gather.
FAMINE_PER_HEAD = 3      # Below this, the herd's dogs may go to the butcher.
GATHER_PER_HEAD, GATHER_MOST = 4, 150
TILES_PER_HEAD = 1.5
SURFACE_PLOTS_MOST = 60  # Surface farm tiles laid out at most.


def heads(snapshot):
    return max(snapshot.get('citizens') or 0, snapshot.get('dwellers') or 0, 1)


def famine(skills, citizens):
    """True while the counted edible store is under three meals a dwarf."""
    food = (skills.get('food') or {}).get('food')
    return food is not None and food < FAMINE_PER_HEAD * max(citizens or 0, 1)


def run(steward, snapshot, anchor, gather, farm_tiles, act, cook=False):
    from fortress_autonomy import lua_string
    from fortress_deep import CAVERN_SHUT  # 0.100.276: no gathering beyond the cavern seal while it is shut.
    # (0.100.459: a cavern whose hatch is locked cannot be walked to, so what lies there is never marked as in reach.)
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'anchor': anchor, 'gather': gather,
               'cavern_shut': bool(CAVERN_SHUT),
               'farm_tiles': farm_tiles, 'act': act, 'cook': cook}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'FORAGE_RESULT:' not in output:
        raise RuntimeError('No forage receipt')
    result = json.JSONDecoder().raw_decode(output.split('FORAGE_RESULT:', 1)[1].lstrip())[0]
    for k in ('seeds', 'surface_seeds', 'under_seeds', 'kinds'):
        if result.get(k) == []:
            result[k] = {}
    return result


def wants(food, citizens, surface_seeds, under_seeds, surface_tiles, under_tiles, boost=1):
    """(shrubs to keep marked, surface farm tiles to lay out) for this store. boost: a way round asked for more."""
    gather = min(GATHER_MOST * boost, GATHER_PER_HEAD * citizens * boost) if food < SHORT_PER_HEAD * citizens else 0
    farm = 0
    need = int(TILES_PER_HEAD * citizens + 0.999)
    # Underground plots only count while there are underground seeds to plant in them.
    usable = surface_tiles + (under_tiles if under_seeds else 0)
    if surface_seeds and usable < need and surface_tiles < SURFACE_PLOTS_MOST:
        farm = min(need - usable, SURFACE_PLOTS_MOST - surface_tiles)
    return gather, farm


def fresh(skills, citizens):
    """Bushes to keep marked for the kitchen though the larder is full (0.100.411): 624 dull meals counted as food enough, so
    nothing was gathered beside 262 bushes in sight, and the cook had two things to put in the pot."""
    last = (skills.get('bottleneck') or {}).get('cooks') or {}
    food = skills.get('food') or {}
    # 0.100.413: a chosen cook with an empty shelf learns nothing, and with nothing ordered no job is called off to say so.
    if not (food.get('fresh') or (food.get('chosen_cooks') and last)) or (last.get('raw') or 0) >= 30:
        return 0
    return max(8, min(24, (citizens or 0) // 2))


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('forage', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    start = ((skills.get('core') or {}).get('plan') or {}).get('start')
    if not start:
        return None
    citizens = heads(snapshot)
    food = (skills.get('food') or {}).get('food')
    if food is None:
        return None
    try:
        look = run(controller.steward, snapshot, start, 0, 0, False)
        gather, farm = wants(food, citizens, look.get('surface_seeds'), look.get('under_seeds'),
                             look.get('surface_tiles') or 0, look.get('under_tiles') or 0, memory.get('boost', 1))
        kitchen = 0 if gather else fresh(skills, citizens)
        result = look if not (gather or farm or kitchen) else run(controller.steward, snapshot, start, gather or kitchen, farm, True, cook=bool(kitchen))
    except Exception as exc:
        controller.loop.event('forage_failed', error=str(exc)[:300])
        return None
    messages = []
    memory.update(food=food, citizens=citizens, marked=result.get('marked_before', 0) + result.get('marked', 0),
                  edible_shrubs=result.get('edible_shrubs'), surface_tiles=look.get('surface_tiles'),
                  under_tiles=look.get('under_tiles'), surface_seeds=sorted(look.get('surface_seeds') or {}))
    if result.get('marked'):
        controller.loop.event('forage_gather', marked=result['marked'], kinds=result.get('kinds'), food=food,
                              citizens=citizens)
        messages.append('Food: %d bushes and plants marked for gathering (food %d for %d dwarves).' % (
            result['marked'], food, citizens))
    plots = result.get('plots_made') or []
    if plots:
        controller.loop.event('forage_surface_farm', plots=plots, seeds=look.get('surface_seeds'))
        messages.append('Food: %d farm plot%s laid out on the surface, for the surface seeds the fort holds.' % (
            len(plots), '' if len(plots) == 1 else 's'))
    elif farm and not plots and memory.get('no_plot_told') != now // (DAY * 28):
        memory['no_plot_told'] = now // (DAY * 28)
        controller.loop.event('forage_no_surface_plot', wanted=farm)
    # Surface crops to keep in store: autofarm plants them on the surface plots only.
    crops = sorted(look.get('surface_seeds') or {})
    keep = max(30, citizens * 2)
    said = memory.get('surface_crops') or {}
    if crops and (look.get('surface_tiles') or plots) and (said.get('crops') != crops or said.get('keep') != keep):
        try:
            controller.steward._run('lua', "dfhack.run_command_silent('enable','autofarm');"
                                    "dfhack.run_command_silent('autofarm','threshold','%d',%s)" % (
                                        keep, ','.join("'%s'" % c for c in crops)))
            memory['surface_crops'] = {'crops': crops, 'keep': keep}
            controller.loop.event('forage_surface_crops', crops=crops, keep=keep)
        except Exception as exc:
            controller.loop.event('forage_crops_failed', error=str(exc)[:200])
    controller.loop.save()
    return ' '.join(messages) or None
