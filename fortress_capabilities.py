"""Runtime capability descriptions shared by model prompts and status output."""
import json

VERSION = '0.100.130'
CAPABILITIES = (
    # Fixed rules: they always run and never wait for the model.
    {'id': 'underground_core', 'owner': 'rules', 'scope': 'core',
     'status': 'implemented', 'description': 'One level down: a workshop hall (six slots), the manager\'s office with wooden door, table and chair, an eight-bed dormitory and an underground farm plot. A flooded site is abandoned for another (three tries).'},
    {'id': 'aquifer_well', 'owner': 'rules', 'scope': 'well',
     'status': 'implemented', 'description': 'Find water by digging (tunnel) or a cistern, model chooses; two-season deadline then the other approach. Needs block, bucket, rope or chain and a mechanism.'},
    {'id': 'direct_jobs', 'owner': 'rules', 'scope': 'supply',
     'status': 'implemented', 'description': 'Survival items and furniture are queued straight into workshops (blocks, buckets, rope, mechanisms, beds, doors, tables, chairs, barrels, brewing, crafts), not through work orders.'},
    {'id': 'quarry_shaft', 'owner': 'rules', 'scope': 'quarry',
     'status': 'implemented', 'description': 'A stair shaft through the aquifer to stone. A level is dug only with a whole floor of wall material in hand; an in-game watcher digs and walls each wet floor at once.'},
    {'id': 'trade_depot', 'owner': 'rules', 'scope': 'trade',
     'status': 'experimental', 'description': 'Surface depot near the wagon, wooden crafts for trade, broker called and goods carried when a caravan comes; the trade screen is driven with haggling. First trade verified.'},
    {'id': 'defence', 'owner': 'rules', 'scope': 'defence',
     'status': 'experimental', 'description': 'A militia commander and one squad of about a fifth of the adults; kill orders against hostile creatures in sight, withdrawn when they are gone. Squad formed live; no fight seen yet.'},
    {'id': 'nobles', 'owner': 'rules', 'scope': 'administration',
     'status': 'implemented', 'description': 'Manager, broker, bookkeeper and chief medical dwarf appointed through DFHack data, no menus.'},
    {'id': 'starter_surface', 'owner': 'rules', 'scope': 'maintenance',
     'status': 'implemented', 'description': 'At most three checked trees and one carpenter workshop/fishery at embark.'},
    {'id': 'harvest', 'owner': 'rules', 'scope': 'food',
     'status': 'implemented', 'description': 'Gathering plants and autofarm on the underground plot.'},
    # Model-led areas: the model chooses between checked options.
    {'id': 'expansion_rooms', 'owner': 'ollama', 'scope': 'expansion',
     'status': 'experimental', 'description': 'Choose bounded same-level room additions from a persistent room graph.'},
    {'id': 'annual_chronicle', 'owner': 'ollama', 'scope': 'narrative',
     'status': 'implemented', 'description': 'Diary entries, a short chapter each season and a long chronicle each year, written in the background from recorded facts.'},
)
UNAVAILABLE = ('steel and other alloys', 'guildhalls, memorials and a waterfall', 'deep-city housing', 'smelting and forging',
               'trade-screen haggling (being built)', 'embark selection')


# Names the 22-phase evaluator asks for, and the registered services that supply
# them. A supplied capability only removes a "missing tool" block; each phase
# still needs its own observed evidence. Unreachable military services and
# anything not built are deliberately absent.
PROVIDES = {
    'underground_core': ('furniture_installation', 'zone_management', 'office_assignment', 'bedroom_construction',
                         'room_assignment', 'food_production', 'excavate_starter', 'stockpile_management'),
    'direct_jobs': ('brewing', 'stock_forecasting', 'order_furniture'),
    'harvest': ('seed_protection',),
}


def phase_capabilities():
    names = {c['id'] for c in CAPABILITIES}
    for capability, supplied in PROVIDES.items():
        if capability in names:
            names.update(supplied)
    return names


def describe(scope):
    return json.dumps({'controller_version': VERSION, 'current_decision_scope': scope,
        'capabilities': CAPABILITIES, 'unavailable': UNAVAILABLE,
        'rule': 'Only the current decision schema can request actions. Other scopes run separately. Status does not certify full city phases.'})
