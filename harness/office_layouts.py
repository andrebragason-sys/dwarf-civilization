"""Fixed office furnishing tasks for a verified expansion room block."""

from fortress_expansion import canonical


def office_tasks(node):
    """Return a chair, table, and office zone for a canonical completed room.

    Furniture is placed in distinct room corners so the centered three-wide
    access path remains clear. The intended citizen ID is carried on the zone.
    """
    if not isinstance(node, dict) or node.get('status') != 'complete':
        raise ValueError('Office tasks require a completed expansion node')
    if node.get('purpose') != 'office':
        raise ValueError('Office tasks require an office purpose')
    node_id = node.get('id')
    if not isinstance(node_id, str) or not node_id or len(node_id) > 200:
        raise ValueError('Expansion node ID must be a non-empty string up to 200 characters')
    office_for = node.get('office_for')
    if type(office_for) is not int or office_for < 0:
        raise ValueError('office_for must be a non-negative integer citizen ID')
    block = canonical(node.get('block'))
    bounds = node.get('room_bounds')
    if not isinstance(bounds, dict) or bounds != block['room_bounds']:
        raise ValueError('Room bounds do not match canonical expansion geometry')

    x1, x2, y1, y2, z = (bounds[k] for k in ('x1', 'x2', 'y1', 'y2', 'z'))
    tasks = [
        {'id': node_id + ':chair', 'action': 'place_furniture', 'kind': 'chair',
         'x': x1, 'y': y1, 'z': z, 'width': 1, 'height': 1},
        {'id': node_id + ':table', 'action': 'place_furniture', 'kind': 'table',
         'x': x2, 'y': y1, 'z': z, 'width': 1, 'height': 1},
        {'id': node_id + ':office', 'action': 'create_zone', 'kind': 'office',
         'x': x1, 'y': y1, 'z': z, 'width': x2 - x1 + 1,
         'height': y2 - y1 + 1, 'office_for': office_for},
    ]
    return tasks
