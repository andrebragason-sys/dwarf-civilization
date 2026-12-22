"""What each layout provides, what its work needs near it, and the travel score of a floor grid (0.100.354; owner
2026-12-21 22:52: "short travel distances between things that make sense are ideal (like workshops and storage for their
materials should be in the next layout in any direction or accessible below or above through a staircase").

Step 1 and the score of step 3 in claude/floor-grid-plan.md. A placement maps (z, i, j) - a floor and a cell of its grid -
to a layout key. A need is met at no cost inside the same cell, for one step in the next cell in any direction or the same
cell one floor up or down (its stair), and for more steps further off; a need met nowhere costs MISSING.
"""

# What each layout gives the fort (the rooms planner fills them so).
PROVIDES = {
    # main-fortress levels
    'A': {'homes', 'meals', 'hall', 'stores'}, 'B': {'homes'}, 'C': {'hall', 'meals', 'homes'},
    'orderly': {'homes', 'workshops', 'stores'}, 'sociable': {'meals', 'hall', 'homes'}, 'private': {'homes', 'fine_homes'},
    'proud': {'hall', 'fine_homes'}, 'martial': {'barracks', 'training', 'arms_store'},
    'craftsman': {'workshops', 'stores'}, 'nature': {'farms', 'hall'}, 'compact': {'homes'}, 'compact_rows': {'homes'},
    # deep floors
    'forum': {'hall', 'meals'}, 'gallery': {'hall'}, 'crossing': {'hall', 'meals'}, 'parade': {'barracks', 'training'},
    'guildrow': {'workshops'}, 'vaults': {'stores', 'arms_store'}, 'terraces': {'homes'},
    'manor': {'fine_homes'}, 'manor_dining': {'fine_homes'}, 'court': {'fine_homes', 'hall'}, 'cloister': {'homes', 'hall'},
    'grand_tavern': {'meals', 'kitchens', 'breweries', 'food_store', 'drink_store', 'water'},
    # 0.100.360: the floor centre cores (fortress_cores): the great stair, three offices, bedrooms
    'core_square_cross': {'homes', 'offices'}, 'core_round_cross': {'homes', 'offices'},
    'core_diamond_cross': {'homes', 'offices'}, 'core_diamond_diagonal': {'homes', 'offices'},
    'core_round_star': {'homes', 'offices'},
}
# 'stores' holds every kind (food, drink, stone, wood, bars, fuel, gems, cloth, leather, goods, furniture).
STORE_KINDS = {'food_store', 'drink_store', 'stone_store', 'wood_store', 'bars_store', 'fuel_store', 'gem_store',
               'cloth_store', 'leather_store', 'goods_store', 'furniture_store', 'arms_store'}

# What a thing needs near it, and how much a step away weighs.
NEEDS = {
    'workshops': {'stone_store': 3, 'wood_store': 3, 'bars_store': 2, 'fuel_store': 2, 'gem_store': 1, 'cloth_store': 1,
                  'leather_store': 1, 'goods_store': 2, 'furniture_store': 2},
    'kitchens': {'food_store': 3, 'farms': 1},
    'breweries': {'food_store': 2, 'drink_store': 3, 'farms': 1},
    'meals': {'kitchens': 2, 'breweries': 2, 'drink_store': 2, 'homes': 1},
    'barracks': {'arms_store': 3, 'training': 2, 'homes': 1},
    'homes': {'meals': 1, 'water': 1},
    'fine_homes': {'meals': 1},
    'hall': {'homes': 1},
}
MISSING = 10


def provides(key):
    """What a layout gives, with 'stores' standing for every kind of store."""
    got = set(PROVIDES.get(key, ()))
    if 'stores' in got:
        got |= STORE_KINDS
    return got


def distance(a, b):
    """Steps between two cells (z, i, j): across the grid, plus floors; the same cell one floor away is one step."""
    return abs(a[1] - b[1]) + abs(a[2] - b[2]) + abs(a[0] - b[0])


def score(placement):
    """(total, [(cell, need, steps, weight)]): every need of every cell, met at the nearest cell that provides it."""
    have = {cell: provides(key) for cell, key in placement.items()}
    total, parts = 0, []
    for cell, key in placement.items():
        wanted = {}
        for thing in have[cell]:
            for need, weight in NEEDS.get(thing, {}).items():
                wanted[need] = max(wanted.get(need, 0), weight)
        for need, weight in sorted(wanted.items()):
            steps = min((distance(cell, other) for other, got in have.items() if need in got), default=MISSING)
            total += weight * steps
            parts.append((cell, need, steps, weight))
    return total, parts


def place(keys, rows, cols, floors=1, fixed=None):
    """0.100.355 (floor grid step 3): put `keys` (layout keys, repeats allowed) into a grid of floors x rows x cols cells
    to keep the travel score low: greedy first (the layouts with the most needs first, each where it adds least), then
    swapping pairs of cells while any swap lowers the score. `fixed` ({cell: key}) is kept as it is (cells already laid).
    Returns (placement, score)."""
    fixed = dict(fixed or {})
    cells = [(z, i, j) for z in range(floors) for i in range(rows) for j in range(cols) if (z, i, j) not in fixed]
    if len(keys) > len(cells):
        raise ValueError('%d layouts for %d free cells' % (len(keys), len(cells)))
    order = sorted(keys, key=lambda k: -sum(len(NEEDS.get(t, {})) for t in provides(k)))
    centre = ((rows - 1) / 2, (cols - 1) / 2)
    plan = dict(fixed)
    free = list(cells)
    for key in order:
        best = min(free, key=lambda c: (score({**plan, c: key})[0], abs(c[1] - centre[0]) + abs(c[2] - centre[1]), c))
        plan[best] = key
        free.remove(best)
    current = score(plan)[0]
    movable = [c for c in plan if c not in fixed] + free
    improved = True
    while improved:
        improved = False
        for a in range(len(movable)):
            for b in range(a + 1, len(movable)):
                ca, cb = movable[a], movable[b]
                trial = dict(plan)
                ka, kb = trial.pop(ca, None), trial.pop(cb, None)
                if ka is None and kb is None:
                    continue
                if kb is not None:
                    trial[ca] = kb
                if ka is not None:
                    trial[cb] = ka
                s = score(trial)[0]
                if s < current:
                    plan, current, improved = trial, s, True
    return plan, current
