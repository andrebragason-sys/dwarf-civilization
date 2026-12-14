"""The owner's layout rules (2026-12-10 22:08-22:12, on the layout page): checks for planned levels.

  Rule 1  every room is walled and entered only by doors: no room tile touches a street tile
          except through a door.
  Rule 2  corridors are streets of their own: a room never shares a tile line with one (the same
          check as rule 1, seen from the street).
  Rule 3  one tile of rock between neighbouring rooms: no tile of one room touches a tile of another,
          except through a door.

The check works on the harness's room records ({'tiles': [{x, y, z}], 'cells': [...], 'furniture':
[{x, y, z, type}]}); a record whose name holds 'streets' or that is marked 'street' is a corridor.
It is used first to report what the present plans break (0.100.73), then to refuse new plans that do.
"""

STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _tiles(room):
    out = [t for t in room.get('tiles') or [] if isinstance(t, dict)]
    for cell in room.get('cells') or []:
        out += [t for t in cell.get('tiles') or [] if isinstance(t, dict)]
    return out


def _doors(room):
    found = [f for f in room.get('furniture') or [] if f.get('type') in ('Door', 'Hatch')]
    for cell in room.get('cells') or []:
        found += [f for f in cell.get('furniture') or [] if f.get('type') in ('Door', 'Hatch')]
    return {(d['x'], d['y'], d['z']) for d in found if all(k in d for k in 'xyz')}


def is_street(name, room):
    return 'streets' in name or bool(room.get('street'))


def breaches(rooms):
    """[{'rule', 'room', 'other', 'at'}] for every place the plan breaks rules 1-3 (one per pair of rooms)."""
    owner, doors = {}, set()
    for name, room in rooms.items():
        doors |= _doors(room)
        for t in _tiles(room):
            owner.setdefault((t['x'], t['y'], t['z']), name)
    seen, out = set(), []
    for (x, y, z), name in owner.items():
        if (x, y, z) in doors:
            continue
        for dx, dy in STEPS:
            other = owner.get((x + dx, y + dy, z))
            if not other or other == name or (x + dx, y + dy, z) in doors:
                continue
            a, b = is_street(name, rooms[name]), is_street(other, rooms[other])
            if a and b:
                continue
            pair = tuple(sorted((name, other)))
            if pair in seen:
                continue
            seen.add(pair)
            room, street = (other, name) if a else (name, other)
            rule = 3 if not (a or b) else 1
            out.append({'rule': rule, 'room': room if rule == 1 else pair[0], 'other': street if rule == 1 else pair[1],
                        'at': {'x': x, 'y': y, 'z': z}})
    return out


def summary(found):
    """A line for the log: how many rooms open onto a street, and how many touch another room."""
    open_ = sorted({b['room'] for b in found if b['rule'] == 1})
    touch = sorted({b['room'] for b in found if b['rule'] == 3} | {b['other'] for b in found if b['rule'] == 3})
    return '%d rooms open straight onto a street (rules 1-2), %d touch another room (rule 3)' % (len(open_), len(touch))


def strict(rooms):
    """The strict reading of rules 1-3 (0.100.97): a tile dug for one room alone is that room's inside; a tile
    dug for several records, or for a streets or mine record, is corridor. Returns (rooms open to a corridor
    without a door, pairs of rooms touching). `breaches` above counts a room's own access corridor as its
    inside and so reports false rule-3 breaches for records that carry their way in."""
    count, owner, doors = {}, {}, set()
    for n, r in rooms.items():
        doors |= _doors(r)
        for t in {(t['x'], t['y'], t['z']) for t in _tiles(r)}:
            count[t] = count.get(t, 0) + 1
            owner[t] = n

    def street(t):
        n = owner.get(t, '')
        return count.get(t, 0) > 1 or 'streets' in n or is_street(n, rooms.get(n) or {}) or bool((rooms.get(n) or {}).get('mine'))
    opened, touching = set(), set()
    for t, n in owner.items():
        if t in doors or street(t):
            continue
        for dx, dy in STEPS:
            q = (t[0] + dx, t[1] + dy, t[2])
            if q not in owner or q in doors:
                continue
            if street(q):
                opened.add(n)
            elif owner[q] != n:
                touching.add(tuple(sorted((n, owner[q]))))
    return sorted(opened), sorted(touching)
