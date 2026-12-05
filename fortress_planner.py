"""One model call that decides which discretionary work goes first, or to wait.

Safety services (labor, administrators, survival, work details) always run before
this choice. Every selected service still screens its own actions.
"""
import json

from fortress_ai import clean

PROMPT = '''You set priorities for a Dwarf Fortress settlement. Food, drink and safety
checks have already run. Choose which ONE offered area should get attention first,
or "wait" if starting new work now would be unwise, for example while supplies are
short, citizens are dying, or earlier work has not progressed. Queued work is not
completed work. An area listed in recently_idle had nothing to do when last chosen.
Use only the supplied observations. Return focus and reason.'''


def summary(controller, snapshot, names):
    a = controller.a
    survival = a.get('survival', {}).get('observation', {})
    return {'year': snapshot.get('year'), 'tick_of_year': snapshot.get('tick'),
            'citizens': snapshot.get('citizens'), 'supplies': snapshot.get('supplies', {}),
            'reachable_drink': survival.get('drink'),
            'minimum_drink_reserve': survival.get('minimum_drink_reserve'),
            'survival_blockers': survival.get('blockers', []),
            'wood': snapshot.get('inventory', {}).get('WOOD', 0),
            'workshops': snapshot.get('workshops', {}),
            'outstanding_orders': len(snapshot.get('orders', [])),
            'excavation_status': a.get('excavation', {}).get('status', 'not started'),
            'farm_action': a.get('farm_annex', {}).get('action'),
            'recent_reports': [r.get('text') for r in snapshot.get('reports', [])[-12:]],
            'offered': list(names),
            'recent_choices': a.get('planner', {}).get('history', [])[-6:],
            'recently_idle': a.get('planner', {}).get('idle', [])}


def choose_focus(controller, snapshot, names):
    options = list(names) + ['wait']
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['focus', 'reason'],
              'properties': {'focus': {'type': 'string', 'enum': options},
                             'reason': {'type': 'string'}}}
    response = controller.steward.client().chat(
        model=controller.steward.model, think=False, format=schema,
        options={'temperature': 0, 'num_predict': 200, 'num_ctx': 8192},
        messages=[{'role': 'system', 'content': PROMPT},
                  {'role': 'user', 'content': json.dumps(summary(controller, snapshot, names))}])
    decision = json.loads(response.message.content)
    if (not isinstance(decision, dict) or set(decision) != {'focus', 'reason'}
            or decision['focus'] not in options or not isinstance(decision['reason'], str)):
        raise ValueError('Invalid priority decision')
    decision['reason'] = clean(decision['reason'])[:500]
    return decision
