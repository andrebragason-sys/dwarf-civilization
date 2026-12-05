"""Pure eligibility policy for configuring militia uniforms."""

_KIT = {
    'armor': 1,
    'helm': 1,
    'pants': 1,
    'gloves': 2,
    'shoes': 2,
    'shield': 1,
    'battle_axe': 1,
}
_SLOTS = set(_KIT)


def _int(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f'{field} must be an integer >= {minimum}')


def _validate(military, uniforms, iron):
    if not isinstance(military, dict):
        raise ValueError('military observation must be a mapping')
    for field in ('citizens', 'adults', 'drink', 'protected_ids', 'squads'):
        if field not in military:
            raise ValueError(f'military observation missing {field}')
    for field in ('citizens', 'adults', 'drink'):
        _int(military[field], field)
    if not isinstance(military['protected_ids'], list) or not isinstance(military['squads'], list):
        raise ValueError('protected_ids and squads must be lists')
    protected = set()
    for unit_id in military['protected_ids']:
        _int(unit_id, 'protected unit ID')
        if unit_id in protected:
            raise ValueError('protected unit IDs must be unique')
        protected.add(unit_id)

    members = {}
    squad_ids = set()
    for squad in military['squads']:
        required = {'id', 'leader_present', 'direct_orders', 'schedule_known',
                    'training_months', 'membership_unresolved', 'members'}
        if not isinstance(squad, dict) or not required <= set(squad):
            raise ValueError('squad observation is incomplete')
        _int(squad['id'], 'squad ID')
        if squad['id'] in squad_ids:
            raise ValueError('squad IDs must be unique')
        squad_ids.add(squad['id'])
        for flag in ('leader_present', 'schedule_known', 'membership_unresolved'):
            if type(squad[flag]) is not bool:
                raise ValueError(f'{flag} must be bool')
        _int(squad['direct_orders'], 'direct_orders')
        if not isinstance(squad['training_months'], list) or not isinstance(squad['members'], list):
            raise ValueError('training_months and members must be lists')
        for month in squad['training_months']:
            _int(month, 'training month')
            if month > 11:
                raise ValueError('training month must be 0 through 11')
        positions = set()
        for member in squad['members']:
            if not isinstance(member, dict) or not {'unit_id', 'position'} <= set(member):
                raise ValueError('each squad member requires unit_id and position')
            _int(member['unit_id'], 'member unit_id')
            _int(member['position'], 'member position')
            if member['position'] in positions:
                raise ValueError('member positions must be unique within a squad')
            positions.add(member['position'])
            if member['unit_id'] in members:
                raise ValueError('member unit IDs must be unique across squads')
            members[member['unit_id']] = (squad, member)

    if not isinstance(uniforms, dict) or type(uniforms.get('supported')) is not bool:
        raise ValueError('uniforms observation requires a bool supported flag')
    if not isinstance(uniforms.get('positions'), list):
        raise ValueError('uniform positions must be a list')
    uniform_positions = {}
    for position in uniforms['positions']:
        if not isinstance(position, dict) or not {
                'squad_id', 'position', 'unit_id', 'empty', 'configured'} <= set(position):
            raise ValueError('uniform position observation is incomplete')
        _int(position['squad_id'], 'uniform squad_id')
        _int(position['position'], 'uniform position')
        if type(position['empty']) is not bool or type(position['configured']) is not bool:
            raise ValueError('uniform empty/configured fields must be bool')
        _int(position['unit_id'], 'uniform unit_id', minimum=-1)
        key = (position['squad_id'], position['position'])
        if key in uniform_positions:
            raise ValueError('uniform squad positions must be unique')
        uniform_positions[key] = position

    if not isinstance(iron, dict):
        raise ValueError('iron observation must be a mapping')
    if type(iron.get('supported')) is not bool or type(iron.get('inventory_ambiguous')) is not bool:
        raise ValueError('iron supported/inventory_ambiguous fields must be bool')
    stock = iron.get('stock')
    if not isinstance(stock, dict) or set(stock) != _SLOTS:
        raise ValueError('iron stock must contain exactly the seven kit slots')
    for slot, count in stock.items():
        _int(count, f'iron stock.{slot}')
    if not isinstance(iron.get('allocated_items'), list):
        raise ValueError('iron allocated_items must be a list')
    allocated = {}
    for item in iron['allocated_items']:
        if not isinstance(item, dict) or not {'id', 'slot', 'unit_id'} <= set(item):
            raise ValueError('allocated item requires id, slot, and unit_id')
        _int(item['id'], 'allocated item ID')
        _int(item['unit_id'], 'allocated unit ID')
        if item['slot'] not in _SLOTS:
            raise ValueError('allocated item has an unknown slot')
        if item['unit_id'] not in members:
            raise ValueError('allocated item unit_id is not in an observed squad')
        if item['id'] in allocated:
            raise ValueError('allocated item IDs must be unique')
        allocated[item['id']] = (item['unit_id'], item['slot'])
    stock_ids = iron.get('stock_ids', {})
    if not isinstance(stock_ids, dict) or not set(stock_ids) <= _SLOTS:
        raise ValueError('stock_ids must map known slots to item ID lists')
    seen_stock = set()
    for slot, ids in stock_ids.items():
        if not isinstance(ids, list):
            raise ValueError('stock_ids values must be lists')
        for item_id in ids:
            _int(item_id, 'stock item ID')
            if item_id in seen_stock:
                raise ValueError('stock item IDs must be unique')
            seen_stock.add(item_id)
    if seen_stock & set(allocated):
        raise ValueError('an item cannot be both allocated and stock')
    return members, protected, uniform_positions, allocated


def choices(military, uniforms, iron):
    """Return deterministic eligible member slots with enough full-kit stock.

    This is only a configuration eligibility policy. It does not infer that
    equipment is worn, start training, or certify a barracks or readiness.
    """
    members, protected, uniform_positions, allocated = _validate(military, uniforms, iron)
    population = min(military['adults'], military['citizens'])
    if (uniforms['supported'] is not True or iron.get('supported') is not True
            or iron.get('inventory_ambiguous') is not False):
        return []
    if military['drink'] < max(30, military['citizens'] * 10):
        return []
    if any(squad['membership_unresolved'] for squad in military['squads']):
        return []
    total_members = sum(len(squad['members']) for squad in military['squads'])
    if total_members > population // 4:
        return []

    allocated_by_member = {}
    for item_id, (unit_id, slot) in allocated.items():
        allocated_by_member.setdefault(unit_id, {key: 0 for key in _SLOTS})[slot] += 1

    # Only offer any uniform if the complete observed militia can be covered.
    # Otherwise choices for early members could promise the same loose stock
    # again on later calls while other soldiers remain under-equipped.
    for slot, per_member in _KIT.items():
        covered = sum(min(per_member, allocated_by_member.get(member['unit_id'], {}).get(slot, 0))
                      for squad in military['squads'] for member in squad['members'])
        deficit = max(0, per_member * total_members - covered)
        if deficit > iron['stock'][slot]:
            return []

    result = []
    for squad in sorted(military['squads'], key=lambda s: s['id']):
        if (not squad['leader_present'] or squad['direct_orders'] != 0
                or squad['schedule_known'] is not True or squad['training_months']
                or squad['membership_unresolved']):
            continue
        for member in sorted(squad['members'], key=lambda m: m['position']):
            unit_id = member['unit_id']
            position = member['position']
            if unit_id in protected:
                continue
            row = uniform_positions.get((squad['id'], position))
            # `empty` means the uniform profile has no equipment specs. The
            # row can still belong to an occupied squad position and unit.
            if (not row or not row['empty'] or row['unit_id'] != unit_id or row['configured']):
                continue
            counts = allocated_by_member.get(unit_id, {slot: 0 for slot in _SLOTS})
            result.append({'id': f"{squad['id']}:{position}:{unit_id}",
                           'squad_id': squad['id'], 'position': position,
                           'unit_id': unit_id})
    return result
