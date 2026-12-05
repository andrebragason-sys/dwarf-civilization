"""Fixed barracks-zone task for a verified expansion room block."""

from fortress_expansion import canonical


def barracks_task(node):
    """Return one full-room barracks zone for a canonical completed node."""
    if not isinstance(node, dict) or node.get('status') != 'complete':
        raise ValueError('Barracks task requires a completed expansion node')
    if node.get('purpose') != 'barracks':
        raise ValueError('Barracks task requires a barracks purpose')
    node_id = node.get('id')
    if not isinstance(node_id, str) or not node_id or len(node_id) > 200:
        raise ValueError('Expansion node ID must be a non-empty string up to 200 characters')
    squad_id = node.get('squad_id')
    if type(squad_id) is not int or squad_id < 0:
        raise ValueError('squad_id must be a non-negative integer')
    block = canonical(node.get('block'))
    bounds = node.get('room_bounds')
    if not isinstance(bounds, dict) or bounds != block['room_bounds']:
        raise ValueError('Room bounds do not match canonical expansion geometry')

    return {'id': node_id + ':barracks', 'action': 'create_zone', 'kind': 'barracks',
            'x': bounds['x1'], 'y': bounds['y1'], 'z': bounds['z'],
            'width': bounds['x2'] - bounds['x1'] + 1,
            'height': bounds['y2'] - bounds['y1'] + 1}
