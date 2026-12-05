"""Fixed bedroom furnishing tasks for a verified expansion room block."""
from fortress_expansion import canonical


def bedroom_tasks(node):
    """Return three corner furniture tasks and one full-room bedroom zone.

    All coordinates come from a host-generated, completed canonical expansion
    node. The room center remains clear for a three-wide access path.
    """
    if not isinstance(node, dict) or node.get('status') != 'complete':
        raise ValueError('Bedroom tasks require a completed expansion node')
    node_id = node.get('id')
    if not isinstance(node_id, str) or not node_id or len(node_id) > 200:
        raise ValueError('Expansion node ID must be a non-empty string up to 200 characters')
    block = canonical(node.get('block'))
    bounds = node.get('room_bounds')
    if not isinstance(bounds, dict) or bounds != block['room_bounds']:
        raise ValueError('Room bounds do not match canonical expansion geometry')

    x1, x2, y1, y2, z = (bounds[k] for k in ('x1', 'x2', 'y1', 'y2', 'z'))
    corners = ((x1, y1), (x2, y1), (x1, y2))
    tasks = []
    for kind, (x, y) in zip(('bed', 'chest', 'cabinet'), corners):
        tasks.append({'id': node_id + ':' + kind, 'action': 'place_furniture',
                      'kind': kind, 'x': x, 'y': y, 'z': z, 'width': 1, 'height': 1})
    tasks.append({'id': node_id + ':bedroom', 'action': 'create_zone', 'kind': 'bedroom',
                  'x': x1, 'y': y1, 'z': z,
                  'width': x2 - x1 + 1, 'height': y2 - y1 + 1})
    return tasks
