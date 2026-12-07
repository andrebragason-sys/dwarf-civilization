"""Fixed, one-order-at-a-time iron kit deficit choices for militia squads."""

_SPECS = (
    ('armor', 1, 'MakeArmor', 'ITEM_ARMOR_BREASTPLATE'),
    ('helm', 1, 'MakeHelm', 'ITEM_HELM_HELM'),
    ('pants', 1, 'MakePants', 'ITEM_PANTS_GREAVES'),
    ('gloves', 2, 'MakeGloves', 'ITEM_GLOVES_GAUNTLETS'),
    ('shoes', 2, 'MakeShoes', 'ITEM_SHOES_BOOTS'),
    ('shield', 1, 'MakeShield', 'ITEM_SHIELD_SHIELD'),
    ('battle_axe', 1, 'MakeWeapon', 'ITEM_WEAPON_AXE_BATTLE'),
)
_SLOTS = {slot for slot, _, _, _ in _SPECS}


def _int(value, field):
    if type(value) is not int or value < 0:
        raise ValueError(f'{field} must be a non-negative integer')


def _validate(observation):
    if not isinstance(observation, dict):
        raise ValueError('observation must be a mapping')
    for field in ('squads', 'stock', 'pending', 'orders'):
        if field not in observation:
            raise ValueError(f'observation missing {field}')
    if not isinstance(observation['squads'], list):
        raise ValueError('squads must be a list')
    member_ids = set()
    equipment_by_id = {}
    for squad in observation['squads']:
        if not isinstance(squad, dict) or not isinstance(squad.get('members'), list):
            raise ValueError('each squad must contain a members list')
        for member in squad['members']:
            if not isinstance(member, dict) or 'unit_id' not in member or 'equipped' not in member:
                raise ValueError('each member must contain unit_id and equipped')
            _int(member['unit_id'], 'unit_id')
            if member['unit_id'] in member_ids:
                raise ValueError('member unit IDs must be unique across squads')
            member_ids.add(member['unit_id'])
            equipped = member['equipped']
            if not isinstance(equipped, dict) or set(equipped) != _SLOTS:
                raise ValueError('equipped must contain exactly the seven kit slots')
            for slot, count in equipped.items():
                _int(count, f'equipped.{slot}')
            items = member.get('equipment_items', [])
            if not isinstance(items, list):
                raise ValueError('equipment_items must be a list')
            for item in items:
                if not isinstance(item, dict) or 'id' not in item or 'slot' not in item:
                    raise ValueError('each equipment item must contain id and slot')
                _int(item['id'], 'equipment item ID')
                if item['slot'] not in _SLOTS:
                    raise ValueError('equipment item has an unknown slot')
                owner = (member['unit_id'], item['slot'])
                if item['id'] in equipment_by_id and equipment_by_id[item['id']] != owner:
                    raise ValueError('equipment item ID is assigned to multiple members or slots')
                equipment_by_id[item['id']] = owner

    for field in ('stock', 'pending'):
        value = observation[field]
        if not isinstance(value, dict) or set(value) != _SLOTS:
            raise ValueError(f'{field} must contain exactly the seven kit slots')
    for slot, count in observation['stock'].items():
        _int(count, f'stock.{slot}')
    for slot, count in observation['pending'].items():
        _int(count, f'pending.{slot}')
    stock_ids_seen = set()
    if 'stock_ids' in observation:
        if not isinstance(observation['stock_ids'], dict) or not set(observation['stock_ids']) <= _SLOTS:
            raise ValueError('stock_ids must map known kit slots to item ID lists')
        for slot, ids in observation['stock_ids'].items():
            if not isinstance(ids, list):
                raise ValueError(f'stock_ids.{slot} must be a list')
            for item_id in ids:
                _int(item_id, f'stock_ids.{slot} item ID')
                if item_id in stock_ids_seen:
                    raise ValueError('stock item IDs must be unique')
                stock_ids_seen.add(item_id)

    allocated = observation.get('allocated_items', [])
    if not isinstance(allocated, list):
        raise ValueError('allocated_items must be a list')
    allocated_ids = set()
    for item in allocated:
        if not isinstance(item, dict) or not {'id', 'slot', 'unit_id'} <= set(item):
            raise ValueError('each allocated item must contain id, slot, and unit_id')
        _int(item['id'], 'allocated item ID')
        _int(item['unit_id'], 'allocated unit ID')
        if item['slot'] not in _SLOTS:
            raise ValueError('allocated item has an unknown slot')
        if item['unit_id'] not in member_ids:
            raise ValueError('allocated item unit_id is not in an observed squad')
        if item['id'] in allocated_ids:
            raise ValueError('allocated item IDs must be unique')
        allocated_ids.add(item['id'])
        evidence_owner = equipment_by_id.get(item['id'])
        if evidence_owner is not None and evidence_owner != (item['unit_id'], item['slot']):
            raise ValueError('allocated item conflicts with member equipment evidence')
    if allocated_ids & stock_ids_seen:
        raise ValueError('an item cannot be both allocated and available stock')
    if equipment_by_id.keys() & stock_ids_seen:
        raise ValueError('an item cannot be both equipped and available stock')

    if not isinstance(observation['orders'], list):
        raise ValueError('orders must be a list')
    order_ids = set()
    for order in observation['orders']:
        if not isinstance(order, dict) or not {'id', 'slot', 'amount_left', 'amount_total'} <= set(order):
            raise ValueError('each pending order must contain id, slot, amount_left, amount_total')
        _int(order['id'], 'order ID')
        if order['id'] in order_ids:
            raise ValueError('pending order IDs must be unique')
        order_ids.add(order['id'])
        if order['slot'] not in _SLOTS:
            raise ValueError('pending order has an unknown equipment slot')
        _int(order['amount_left'], 'order amount_left')
        _int(order['amount_total'], 'order amount_total')
        if order['amount_left'] > order['amount_total']:
            raise ValueError('order amount_left cannot exceed amount_total')


def _pending_kit_order(observation):
    if any(observation['pending'][slot] > 0 for slot in _SLOTS):
        return True
    # DFHack/DF can represent an infinite work order with amount_total == 0.
    # Its amount_left can also be zero, so do not mistake it for completion.
    return any(order['amount_total'] == 0 or order['amount_left'] > 0
               for order in observation['orders'])


def choices(observation):
    """Return fixed one-item work-order choices for observed kit deficits.

    One outstanding kit order suppresses every additional kit order until the
    observer confirms its completion or cancellation. Member worn/held counts
    and finished stock are separate evidence; stock is never counted as worn.
    """
    _validate(observation)
    if _pending_kit_order(observation):
        return []
    members = [member for squad in observation['squads'] for member in squad['members']]
    allocated_by_member = {}
    for item in observation.get('allocated_items', []):
        allocated_by_member.setdefault((item['unit_id'], item['slot']), set()).add(item['id'])
    evidence_by_member = {}
    for member in members:
        for item in member.get('equipment_items', []):
            evidence_by_member.setdefault((member['unit_id'], item['slot']), set()).add(item['id'])
    choices = []
    for slot, per_member, job, item_subtype in _SPECS:
        needed = per_member * len(members)
        # Cap each member independently; surplus gear on one dwarf cannot
        # satisfy another dwarf's equipment requirement. Inventory IDs include
        # owned/assigned equipment, including worn items; union them to avoid
        # counting the same item twice. The observed count is a fallback when
        # detailed item evidence is incomplete.
        observed = 0
        for member in members:
            unit_id = member['unit_id']
            identified = allocated_by_member.get((unit_id, slot), set()) | evidence_by_member.get((unit_id, slot), set())
            count = max(member['equipped'][slot], len(identified))
            observed += min(per_member, count)
        deficit = max(0, needed - observed - observation['stock'][slot])
        if deficit:
            choices.append({'slot': slot})
    return choices


def fixed_order(slot):
    """Return a fixed workorder payload for a known equipment slot."""
    if not isinstance(slot, str):
        raise ValueError('Unknown iron equipment slot')
    for key, _, job, item_subtype in _SPECS:
        if key == slot:
            return {'job': job, 'item_subtype': item_subtype,
                    'amount_total': 1, 'material': 'INORGANIC:IRON'}
    raise ValueError('Unknown iron equipment slot')


def next_order(observation):
    """Return the first deterministic order choice or None when no deficit exists."""
    options = choices(observation)
    return options[0] if options else None
