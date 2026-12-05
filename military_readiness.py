"""Conservative, read-only readiness evaluation for an iron-axe militia."""

_EQUIPMENT_MINIMUMS = {
    'armor': 1,
    'helm': 1,
    'pants': 1,
    'gloves': 2,
    'shoes': 2,
    'shield': 1,
    'battle_axe': 1,
}


def _is_int(value):
    return type(value) is int


def _require_int(value, field, minimum=0):
    if not _is_int(value) or value < minimum:
        raise ValueError(f'{field} must be an integer >= {minimum}')


def _validate_observation(observation):
    expected = {'citizens', 'drink', 'squads', 'protected_ids'}
    if not isinstance(observation, dict) or set(observation) != expected:
        raise ValueError('observation must contain citizens, drink, squads, and protected_ids')
    _require_int(observation['citizens'], 'citizens')
    _require_int(observation['drink'], 'drink')
    if not isinstance(observation['squads'], list):
        raise ValueError('squads must be a list')
    if not isinstance(observation['protected_ids'], list):
        raise ValueError('protected_ids must be a list')
    for unit_id in observation['protected_ids']:
        _require_int(unit_id, 'protected unit ID')
    if len(set(observation['protected_ids'])) != len(observation['protected_ids']):
        raise ValueError('protected_ids must be unique')

    seen_squads = set()
    seen_members = set()
    for squad in observation['squads']:
        if not isinstance(squad, dict) or set(squad) != {
                'id', 'members', 'training_months', 'barracks_verified'}:
            raise ValueError('each squad must contain id, members, training_months, barracks_verified')
        _require_int(squad['id'], 'squad ID')
        if squad['id'] in seen_squads:
            raise ValueError('squad IDs must be unique')
        seen_squads.add(squad['id'])
        if not isinstance(squad['members'], list):
            raise ValueError('squad members must be a list')
        if not isinstance(squad['training_months'], list):
            raise ValueError('training_months must be a list')
        if type(squad['barracks_verified']) is not bool:
            raise ValueError('barracks_verified must be bool')
        for month in squad['training_months']:
            _require_int(month, 'training month')
            if not 0 <= month <= 11:
                raise ValueError('training months must be from 0 to 11')
        if len(set(squad['training_months'])) != len(squad['training_months']):
            raise ValueError('training months must be unique')
        for member in squad['members']:
            if not isinstance(member, dict) or set(member) != {'unit_id', 'equipped'}:
                raise ValueError('each member must contain unit_id and equipped')
            _require_int(member['unit_id'], 'unit ID')
            if member['unit_id'] in seen_members:
                raise ValueError('unit IDs must be unique across squads')
            seen_members.add(member['unit_id'])
            equipped = member['equipped']
            if not isinstance(equipped, dict) or set(equipped) != set(_EQUIPMENT_MINIMUMS):
                raise ValueError('equipped must contain exactly the observed equipment counts')
            for item, count in equipped.items():
                _require_int(count, f'equipped.{item}')


def evaluate(observation):
    """Evaluate observed militia readiness; this function never plans actions.

    Equipment counts are interpreted only as worn/held equipment recorded on
    each member. Loose inventory is not represented and cannot satisfy a need.
    An empty training schedule is unknown and therefore incomplete. A complete
    schedule has at least one training month and at least one rest month.
    """
    _validate_observation(observation)
    protected = set(observation['protected_ids'])
    reports = []
    all_members_equipped = True
    any_protected_conflict = False
    all_schedules_complete = True
    all_barracks_verified = True
    all_squads_nonempty = bool(observation['squads'])

    for squad in observation['squads']:
        members = []
        if not squad['members']:
            all_squads_nonempty = False
        for member in squad['members']:
            equipment = member['equipped']
            missing = [item for item, minimum in _EQUIPMENT_MINIMUMS.items()
                       if equipment[item] < minimum]
            protected_conflict = member['unit_id'] in protected
            members.append({
                'unit_id': member['unit_id'],
                'missing_equipment': missing,
                'protected_role_conflict': protected_conflict,
                'equipped_ready': not missing,
            })
            all_members_equipped &= not missing
            any_protected_conflict |= protected_conflict
        months = set(squad['training_months'])
        schedule_complete = bool(months) and len(months) < 12
        all_schedules_complete &= schedule_complete
        all_barracks_verified &= squad['barracks_verified']
        reports.append({
            'id': squad['id'],
            'members': members,
            'schedule_complete': schedule_complete,
            'barracks_verified': squad['barracks_verified'],
        })

    drink_sufficient = observation['drink'] >= 2 * observation['citizens']
    blockers = []
    if not reports or not all_squads_nonempty:
        blockers.append('no_nonempty_squads')
    if not all_members_equipped:
        blockers.append('equipment_missing')
    if any_protected_conflict:
        blockers.append('protected_role_conflict')
    if not all_schedules_complete:
        blockers.append('schedule_incomplete')
    if not all_barracks_verified:
        blockers.append('barracks_unverified')
    if not drink_sufficient:
        blockers.append('drink_below_two_per_citizen')
    return {
        'ready': not blockers,
        'drink_sufficient': drink_sufficient,
        'squads': reports,
        'blockers': blockers,
    }
