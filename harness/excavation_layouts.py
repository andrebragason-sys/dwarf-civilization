"""Pure, bounded geometry for incremental same-level excavation blocks.

Coordinates are generated from an already verified access rectangle. Model
output must never provide block coordinates directly.
"""

_DIRECTIONS = ('north', 'east', 'south', 'west')
_MAX_COORD = 9999


def _integer(value):
    return type(value) is int


def _validate_access(access):
    if not isinstance(access, dict) or set(access) != {'x1', 'y1', 'x2', 'y2', 'z'}:
        raise ValueError('access must contain exactly x1, y1, x2, y2, z')
    if any(not _integer(access[k]) or not 0 <= access[k] <= _MAX_COORD
           for k in ('x1', 'y1', 'x2', 'y2', 'z')):
        raise ValueError('access coordinates must be integers from 0 to 9999')
    width = access['x2'] - access['x1'] + 1
    height = access['y2'] - access['y1'] + 1
    if access['x2'] < access['x1'] or access['y2'] < access['y1']:
        raise ValueError('access bounds are reversed')
    if not (5 <= width <= 31 and width % 2 == 1 and
            5 <= height <= 31 and height % 2 == 1):
        raise ValueError('access width and height must be odd values from 5 to 31')
    return width, height


def _point(x, y, z):
    if not (0 <= x <= _MAX_COORD and 0 <= y <= _MAX_COORD and 0 <= z <= _MAX_COORD):
        raise ValueError('generated block exceeds coordinate bounds')
    return {'x': x, 'y': y, 'z': z}


def _odd_range(value, lower, upper, name):
    if not _integer(value) or not lower <= value <= upper or value % 2 != 1:
        raise ValueError(f'{name} must be an odd integer from {lower} to {upper}')


def build_block(access, direction, length=4, room_width=5, room_depth=5):
    """Build a cardinal three-wide corridor and attached rectangular room.

    ``access`` is an inclusive same-level rectangle already known to be safe
    and connected. Portal tiles lie on its boundary; corridor and room tiles
    lie outside it. ``targets`` contains only newly excavated corridor+room
    cells, in deterministic order.
    """
    width, height = _validate_access(access)
    if direction not in _DIRECTIONS:
        raise ValueError('direction must be north, east, south, or west')
    if not _integer(length) or not 3 <= length <= 12:
        raise ValueError('length must be an integer from 3 to 12')
    _odd_range(room_width, 5, 15, 'room_width')
    _odd_range(room_depth, 5, 15, 'room_depth')

    cx = (access['x1'] + access['x2']) // 2
    cy = (access['y1'] + access['y2']) // 2
    z = access['z']
    portal, corridor, room = [], [], []

    if direction in ('north', 'south'):
        portal_y = access['y1'] if direction == 'north' else access['y2']
        portal = [_point(x, portal_y, z) for x in range(cx - 1, cx + 2)]
        sign = -1 if direction == 'north' else 1
        for step in range(1, length + 1):
            y = portal_y + sign * step
            corridor.extend(_point(x, y, z) for x in range(cx - 1, cx + 2))
        if sign < 0:
            # The north room's near edge is immediately beyond the final corridor row.
            room_y2 = portal_y - length - 1
            room_y1 = room_y2 - room_depth + 1
        else:
            # The south room's near edge is immediately beyond the final corridor row.
            room_y1 = portal_y + length + 1
            room_y2 = room_y1 + room_depth - 1
        rx1, rx2 = cx - room_width // 2, cx + room_width // 2
        room_bounds = {'x1': rx1, 'y1': room_y1, 'x2': rx2, 'y2': room_y2, 'z': z}
        room = [_point(x, y, z) for y in range(room_y1, room_y2 + 1)
                for x in range(rx1, rx2 + 1)]
    else:
        portal_x = access['x2'] if direction == 'east' else access['x1']
        portal = [_point(portal_x, y, z) for y in range(cy - 1, cy + 2)]
        sign = 1 if direction == 'east' else -1
        for step in range(1, length + 1):
            x = portal_x + sign * step
            corridor.extend(_point(x, y, z) for y in range(cy - 1, cy + 2))
        if sign > 0:
            room_x1 = portal_x + length + 1
            room_x2 = room_x1 + room_depth - 1
        else:
            room_x2 = portal_x - length - 1
            room_x1 = room_x2 - room_depth + 1
        ry1, ry2 = cy - room_width // 2, cy + room_width // 2
        room_bounds = {'x1': room_x1, 'y1': ry1, 'x2': room_x2, 'y2': ry2, 'z': z}
        room = [_point(x, y, z) for x in range(room_x1, room_x2 + 1)
                for y in range(ry1, ry2 + 1)]

    access_cells = {(x, y, z) for x in range(access['x1'], access['x2'] + 1)
                    for y in range(access['y1'], access['y2'] + 1)}
    target_cells = [(q['x'], q['y'], q['z']) for q in corridor + room]
    if len(target_cells) > 240:
        raise ValueError('block exceeds 240 target tiles')
    if len(set(target_cells)) != len(target_cells):
        raise ValueError('corridor and room overlap or contain duplicate coordinates')
    if any((q['x'], q['y'], q['z']) in access_cells for q in corridor + room):
        raise ValueError('new targets overlap the access rectangle')
    if any((q['x'], q['y'], q['z']) not in access_cells for q in portal):
        raise ValueError('portal must lie within access rectangle')
    return {
        'access': dict(access), 'direction': direction, 'length': length,
        'room_width': room_width, 'room_depth': room_depth,
        'corridor_width': 3, 'portal': portal, 'corridor': corridor,
        'room': room, 'targets': corridor + room,
        'room_bounds': room_bounds,
    }


def candidates(access):
    """Return default cardinal expansions whose generated tiles stay in bounds."""
    _validate_access(access)
    results = []
    for direction in _DIRECTIONS:
        try:
            block = build_block(access, direction)
        except ValueError as exc:
            if 'coordinate bounds' not in str(exc):
                raise
            continue
        results.append({'id': direction, **block})
    return results
