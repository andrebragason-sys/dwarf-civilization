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
Your choice normally stands for the rest of the season, so choose what matters most.
current_goal is the next rung the settlement must reach. Lessons come from earlier
fortresses that suffered deaths; follow them unless the observations clearly make one
irrelevant. season_plan is what the overseer resolved for this season and fortress_charter is
this fortress's own ambition: favour them when survival allows. book_of_grudges is what the
fallen fortresses taught. Use only the supplied observations. Return focus and reason.
An area whose need is already met needs no attention: met_needs lists them, by rule
(farming when food and drink per dwarf are plentiful and the farm is built). A charter
goal marked met is kept, not chased: favour what is still unmet.'''


FOOD_KEYS = ('FOOD', 'MEAT', 'FISH', 'PLANT', 'PLANT_GROWTH')
PLENTY_FOOD, PLENTY_DRINK = 8, 10  # Per dwarf: beyond this, more farming is no priority.


def food_facts(snapshot):
    supplies = snapshot.get('supplies') or {}
    citizens = max(1, snapshot.get('citizens') or 0)
    food = sum(supplies.get(k, 0) or 0 for k in FOOD_KEYS)
    drink = supplies.get('DRINK', 0) or 0
    return {'food_total': food, 'food_per_dwarf': round(food / citizens, 1), 'drink_per_dwarf': round(drink / citizens, 1)}


def met_needs(controller, snapshot, names):
    """Offered areas whose need is met by rule, with the reason (0.96.1)."""
    facts, met = food_facts(snapshot), {}
    if 'farming' in names:
        try:
            from fortress_priorities import checks
            farm = bool(checks(controller, snapshot).get('farm'))
        except Exception:
            farm = False
        if farm and facts['food_per_dwarf'] >= PLENTY_FOOD and facts['drink_per_dwarf'] >= PLENTY_DRINK:
            met['farming'] = 'the farm is built; %s food and %s drinks a dwarf' % (facts['food_per_dwarf'], facts['drink_per_dwarf'])
    return met


def summary(controller, snapshot, names):
    a = controller.a
    survival = a.get('survival', {}).get('observation', {})
    from fortress_ladder import goal_text
    from fortress_story import MAJOR, season
    story = controller.tell_story
    facts = {'year': snapshot.get('year'), 'tick_of_year': snapshot.get('tick'),
            'season': season(snapshot.get('tick', 0)),
            'current_goal': goal_text(a.get('ladder', {})),
            'lessons_from_fallen_fortresses': controller.lessons.recent(8) if story else [],
            'recent_major_events': [b['text'] for b in controller.saga.data['beats'] if b['kind'] in MAJOR][-5:] if story else [],
            'citizens': snapshot.get('citizens'), 'supplies': snapshot.get('supplies', {}),
            # Food in every form, per dwarf (0.96.1: "FOOD" alone is prepared food, 151 of
            # some 1,440, and the model chose farming again and again).
            **food_facts(snapshot),
            'reachable_drink': survival.get('drink'),
            'drink_target': a.get('skills', {}).get('supply', {}).get('target'),
            'underground_well': a.get('skills', {}).get('well', {}).get('status'),
            'well_waiting_for': a.get('skills', {}).get('well', {}).get('needs'),
            'well_approach': a.get('skills', {}).get('well', {}).get('approach'),
            'thirst_emergency': a.get('skills', {}).get('well', {}).get('emergency'),
            'work_orders_stuck': a.get('skills', {}).get('supply', {}).get('orders_stuck'),
            'brewable_plants': a.get('skills', {}).get('harvest', {}).get('plants'),
            'brewable_plant_target': a.get('skills', {}).get('harvest', {}).get('target'),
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
            'recently_idle': a.get('planner', {}).get('idle', []),
            'met_needs': met_needs(controller, snapshot, names)}
    if story:
        try:  # The charter, the season's plan and the book of grudges.
            from fortress_lore import planning_facts
            facts.update(planning_facts(controller, snapshot))
        except Exception:
            pass
    return facts


def choose_focus(controller, snapshot, names):
    met = met_needs(controller, snapshot, names)
    options = [n for n in names if n not in met] or list(names)  # A met need is not offered (0.96.1).
    options = options + ['wait']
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
