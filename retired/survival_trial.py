"""Fail-closed evaluator for sustained food and drink survival evidence.

Each observation must be a sanitized, read-only record with this schema:
save, site, year, tick, citizen_ids, population_events, drink_stock,
edible_food_stock, needs, and assistant_gameplay_markers. ``needs`` is a list
of {unit_id, dire_hunger, dire_thirst}; population_events is a list of
{unit_id, type}, where type is birth, migrant_in, death, or migrant_out.
Stock increases establish observed replenishment, not its cause or a future
survival guarantee. This module does not control time or the game.
"""

YEAR_TICKS = 403200
SEASON_TICKS = YEAR_TICKS // 4
MAX_OBSERVATION_GAP = 1200
MIN_FULL_SEASON_TICKS = SEASON_TICKS * 2
_EVENT_TYPES = {'birth', 'migrant_in', 'death', 'migrant_out'}


def _int(value, minimum=0):
    return type(value) is int and value >= minimum


def _criteria():
    return {
        'input': {'status': 'unknown', 'details': []},
        'identity': {'status': 'unknown', 'details': []},
        'elapsed_seasons': {'status': 'unknown', 'details': []},
        'population': {'status': 'unknown', 'details': []},
        'needs': {'status': 'unknown', 'details': []},
        'drink_replenishment': {'status': 'unknown', 'details': []},
        'food_replenishment': {'status': 'unknown', 'details': []},
        'no_assistant_gameplay': {'status': 'unknown', 'details': []},
    }


def _result(criteria, distinct_ticks=0, seasons=0, population=None,
            elapsed_ticks=0, max_gap_ticks=None):
    statuses = [item['status'] for key, item in criteria.items() if key != 'input']
    complete = bool(statuses) and all(status == 'met' for status in statuses)
    return {
        'status': 'trial_evidence_complete' if complete else 'insufficient_or_failed_evidence',
        'trial_complete': complete,
        'criteria': criteria,
        'distinct_ticks': distinct_ticks,
        'season_boundaries_crossed': seasons,
        'elapsed_ticks': elapsed_ticks,
        'max_gap_ticks': max_gap_ticks,
        'population': population or {'births': [], 'migrants_in': []},
        'caveat': 'Stock increases show observed replenishment only; they do not prove its source or guarantee future survival.',
    }


def evaluate_trial(observations):
    """Evaluate a chronological list of survival observations.

    Missing or malformed evidence is reported as unknown and can never pass.
    A concrete baseline-citizen loss, dire need, identity change, or gameplay
    marker fails the corresponding criterion. Repeated paused observations
    are inspected for safety signals but do not count as elapsed evidence.
    """
    criteria = _criteria()
    if not isinstance(observations, list) or not observations:
        criteria['input'].update(status='unknown', details=['No observation list supplied'])
        return _result(criteria)

    required = ('save', 'site', 'year', 'tick', 'citizen_ids', 'population_events',
                'drink_stock', 'edible_food_stock', 'needs', 'assistant_gameplay_markers')
    missing = sorted({key for row in observations if isinstance(row, dict)
                      for key in required if key not in row})
    malformed_rows = [i for i, row in enumerate(observations) if not isinstance(row, dict)]
    if missing or malformed_rows:
        details = []
        if missing:
            details.append('Missing fields: ' + ', '.join(missing))
        if malformed_rows:
            details.append('Non-object observations at indexes: ' + ', '.join(map(str, malformed_rows)))
        criteria['input'].update(status='unknown', details=details)
        return _result(criteria)

    valid = True
    row_errors = []
    for index, row in enumerate(observations):
        ids = row.get('citizen_ids')
        events = row.get('population_events')
        needs = row.get('needs')
        markers = row.get('assistant_gameplay_markers')
        if not isinstance(row.get('save'), str) or not row['save']:
            row_errors.append(f'Observation {index}: invalid save identity')
        if not _int(row.get('site')):
            row_errors.append(f'Observation {index}: invalid site identity')
        if not _int(row.get('year')) or not _int(row.get('tick')) or row.get('tick', YEAR_TICKS) >= YEAR_TICKS:
            row_errors.append(f'Observation {index}: invalid game time')
        if not isinstance(ids, list) or any(not _int(unit_id) for unit_id in ids) or len(set(ids)) != len(ids):
            row_errors.append(f'Observation {index}: invalid or duplicate citizen IDs')
        if not isinstance(events, list) or not isinstance(needs, list) or not isinstance(markers, list):
            row_errors.append(f'Observation {index}: population events, needs, and markers must be lists')
        if not _int(row.get('drink_stock')) or not _int(row.get('edible_food_stock')):
            row_errors.append(f'Observation {index}: drink and verified edible-food counts must be nonnegative integers')
        if isinstance(events, list):
            seen_events = set()
            for event in events:
                if (not isinstance(event, dict) or not _int(event.get('unit_id')) or
                        event.get('type') not in _EVENT_TYPES or
                        (event.get('unit_id'), event.get('type')) in seen_events):
                    row_errors.append(f'Observation {index}: malformed or duplicate population event')
                    break
                seen_events.add((event['unit_id'], event['type']))
        if isinstance(needs, list):
            seen_needs = set()
            for need in needs:
                if (not isinstance(need, dict) or not _int(need.get('unit_id')) or
                        type(need.get('dire_hunger')) is not bool or
                        type(need.get('dire_thirst')) is not bool or
                        need.get('unit_id') in seen_needs):
                    row_errors.append(f'Observation {index}: malformed or duplicate per-citizen needs')
                    break
                seen_needs.add(need['unit_id'])
    if row_errors:
        criteria['input'].update(status='unknown', details=row_errors)
        return _result(criteria)
    criteria['input'].update(status='met', details=['All required observation fields are present and well-formed'])

    identities = {(row['save'], row['site']) for row in observations}
    if len(identities) == 1:
        criteria['identity'].update(status='met', details=['Save and site identity remained constant'])
    else:
        criteria['identity'].update(status='failed', details=['Save or site identity changed during the trial'])

    absolute = [row['year'] * YEAR_TICKS + row['tick'] for row in observations]
    elapsed_ticks = 0
    max_gap = None
    if any(absolute[i] < absolute[i - 1] for i in range(1, len(absolute))):
        criteria['elapsed_seasons'].update(status='failed', details=['Observation time moved backward'])
        distinct_ticks = len(set(absolute))
        crossed = 0
    else:
        distinct = sorted(set(absolute))
        distinct_ticks = len(distinct)
        crossed = max(0, distinct[-1] // SEASON_TICKS - distinct[0] // SEASON_TICKS) if distinct else 0
        elapsed_ticks = distinct[-1] - distinct[0] if distinct else 0
        gaps = [right-left for left, right in zip(distinct, distinct[1:])]
        max_gap = max(gaps, default=0)
        if (distinct_ticks >= 3 and elapsed_ticks >= MIN_FULL_SEASON_TICKS and
                max_gap <= MAX_OBSERVATION_GAP):
            criteria['elapsed_seasons'].update(status='met', details=[
                f'{distinct_ticks} distinct game times span {elapsed_ticks} ticks with maximum gap {max_gap}'])
        else:
            criteria['elapsed_seasons'].update(status='unknown', details=[
                f'Requires at least {MIN_FULL_SEASON_TICKS} elapsed ticks and gaps no longer than '
                f'{MAX_OBSERVATION_GAP}; observed {elapsed_ticks} elapsed ticks, {distinct_ticks} '
                f'distinct times, and maximum gap {max_gap}'])

    baseline = set(observations[0]['citizen_ids'])
    previously_seen = set(baseline)
    births, migrants = set(), set()
    pop_failed, pop_unknown = [], []
    need_failed, need_unknown = [], []
    markers = []
    for index, row in enumerate(observations):
        current = set(row['citizen_ids'])
        lost = previously_seen - current
        if lost:
            pop_failed.append(f'Observation {index}: previously observed citizens missing: {sorted(lost)}')
        events = {(event['unit_id'], event['type']) for event in row['population_events']}
        new_ids = current - previously_seen
        for unit_id in new_ids:
            categories = [kind for event_id, kind in events
                          if event_id == unit_id and kind in {'birth', 'migrant_in'}]
            if len(categories) != 1:
                pop_unknown.append(f'Observation {index}: new citizen {unit_id} lacks one distinct birth or migrant-in event')
            elif categories[0] == 'birth':
                births.add(unit_id)
            else:
                migrants.add(unit_id)
        for unit_id, kind in events:
            if kind in {'birth', 'migrant_in'} and unit_id not in current:
                pop_unknown.append(f'Observation {index}: {kind} event for {unit_id} is not in observed citizen IDs')
        previously_seen |= current

        needs_by_id = {need['unit_id']: need for need in row['needs']}
        if set(needs_by_id) != current:
            need_unknown.append(f'Observation {index}: per-citizen need evidence does not match current citizen IDs')
        for unit_id in current & set(needs_by_id):
            need = needs_by_id[unit_id]
            if need['dire_hunger'] or need['dire_thirst']:
                need_failed.append(f'Observation {index}: citizen {unit_id} has dire hunger or thirst')
        if row['assistant_gameplay_markers']:
            markers.append(f'Observation {index}: assistant gameplay markers present')

    if pop_failed:
        criteria['population'].update(status='failed', details=pop_failed)
    elif pop_unknown:
        criteria['population'].update(status='unknown', details=pop_unknown)
    elif not baseline:
        criteria['population'].update(status='unknown', details=['No baseline citizens were observed'])
    else:
        criteria['population'].update(status='met', details=[
            f'All {len(baseline)} baseline citizens remained; {len(births)} births and {len(migrants)} migrant arrivals were separately identified'])
    if need_failed:
        criteria['needs'].update(status='failed', details=need_failed)
    elif need_unknown:
        criteria['needs'].update(status='unknown', details=need_unknown)
    else:
        criteria['needs'].update(status='met', details=['No dire hunger or thirst observed for any current citizen'])
    if markers:
        criteria['no_assistant_gameplay'].update(status='failed', details=markers)
    else:
        criteria['no_assistant_gameplay'].update(status='met', details=['No assistant gameplay markers observed'])

    distinct_indexes = []
    last_time = None
    for i, stamp in enumerate(absolute):
        if stamp != last_time:
            distinct_indexes.append(i)
            last_time = stamp
    for key, field, label in (('drink_replenishment', 'drink_stock', 'drink'),
                              ('food_replenishment', 'edible_food_stock', 'edible food')):
        increases = []
        increase_seasons = set()
        for previous_index, current_index in zip(distinct_indexes, distinct_indexes[1:]):
            before = observations[previous_index][field]
            after = observations[current_index][field]
            previous_season = absolute[previous_index] // SEASON_TICKS
            current_season = absolute[current_index] // SEASON_TICKS
            if after > before and previous_season == current_season:
                increase_seasons.add(current_season)
                increases.append({'from_index': previous_index, 'to_index': current_index,
                                  'before': before, 'after': after, 'season': current_season})
        population_at_end = len(observations[-1]['citizen_ids'])
        reserve = 10 * population_at_end
        endstock = observations[-1][field]
        if len(increase_seasons) >= 2 and endstock >= reserve:
            criteria[key].update(status='met', details=[
                f'Observed {label} increases in {len(increase_seasons)} season buckets; '
                f'end stock {endstock} meets reserve {reserve}'],
                increases=increases, increase_seasons=sorted(increase_seasons),
                end_stock=endstock, minimum_end_reserve=reserve)
        elif endstock < reserve:
            criteria[key].update(status='failed', details=[
                f'End {label} stock {endstock} is below required reserve {reserve}'],
                increases=increases, increase_seasons=sorted(increase_seasons),
                end_stock=endstock, minimum_end_reserve=reserve)
        elif len(increase_seasons) < 2:
            criteria[key].update(status='unknown', details=[
                f'Requires stock increases in at least 2 distinct season buckets; observed {len(increase_seasons)}'],
                increases=increases, increase_seasons=sorted(increase_seasons),
                end_stock=endstock, minimum_end_reserve=reserve)

    return _result(criteria, distinct_ticks, crossed,
                   {'baseline_citizens': sorted(baseline), 'births': sorted(births), 'migrants_in': sorted(migrants)},
                   elapsed_ticks, max_gap)
