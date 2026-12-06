"""Runtime capability descriptions shared by model prompts and status output."""
import json

VERSION = '0.21.0'
CAPABILITIES = (
    {'id': 'initial_iron_uniform', 'owner': 'ollama', 'scope': 'uniforms',
     'status': 'experimental', 'description': 'Configure a previously empty occupied militia position with a fixed exact iron armor, shield and battle-axe profile. Preserve custom profiles; require enough allocated/free gear for the whole observed militia, civilian/drink reserves and an idle led squad. Durable intent and independent configuration verification; detached native construction tested, live configuration and pickup unverified. Does not yet commission an equip-ready routine, adapt existing uniforms or certify wearing.'},
    {'id': 'iron_kit_production', 'owner': 'ollama', 'scope': 'iron_equipment',
     'status': 'experimental', 'description': 'Select one fixed iron kit work order for an observed militia deficit. Count usable native uniform/ownership/holder allocations per soldier without double-counting worn items; preserve civilian claims. Conflicting or unavailable military allocations block production. Requires an existing reachable forge, manager, conservative iron/fuel reserves and healthy drinks. One outstanding operation, durable intent and independent order/output reconciliation including immediately allocated output; allocation is not proof of wearing. Forge construction, smelting, fuel production and uniform assignment remain missing; native production and output acceptance unverified.'},
    {'id': 'barracks_construction', 'owner': 'ollama', 'scope': 'barracks',
     'status': 'experimental', 'description': 'Reserve a shallow room for a populated led squad lacking a training assignment; create an empty barracks training floor and assign training use through the native military API. Recheck safe floor, access, zone coverage and reciprocal squad/room flags. Preserve other uses and active orders. Tests and synthetic model choices pass; live construction, assignment and training use unverified. Storage furnishings and permanent military districts remain missing.'},
    {'id': 'staggered_training', 'owner': 'ollama', 'scope': 'training',
     'status': 'experimental', 'description': 'Choose a checked native six-month training/six-month rest preset with minimum two soldiers, only for an equipped led squad with usable assigned barracks and civilian/drink reserves. Reconcile configuration separately from activity; monitor multiple configured squads and stand down on reserve/workforce/barracks failure. Preserve manual schedule changes. Native schedule writes and actual training rotation remain unverified. Barracks geometry/access is not proof of use.'},
    {'id': 'militia_commander', 'owner': 'ollama', 'scope': 'command',
     'status': 'experimental', 'description': 'Choose an unprotected visible candidate for the first vacant Militia Commander role through native menus, after deep-city start and workforce/drink gates. Read-only chooser verified. Appointment intent is reconciled independently; role holder alone is not verified squad leadership. Requires role assignment, linked squad and position-zero roster to agree. Live appointment/creation linkage remains unverified; additional captains and standalone squad creation remain missing.'},
    {'id': 'militia_recruitment', 'owner': 'ollama', 'scope': 'military',
     'status': 'experimental', 'description': 'Observe iron gear worn/held, protected workers and squad schedules. Once the deep-city planner records its actual start, select an ordinary member for an existing led off-duty fort squad. Requires drink reserves, fresh roster and at least three quarters of adults/citizens outside squads. Independent membership reconciliation; first-commander appointment is a separate experimental service; no standalone squad creation, uniforms, training edits or combat commands yet. Synthetic model trial passed; live recruitment unverified. Barracks use is not certified.'},
    {'id': 'administrator_offices', 'owner': 'ollama', 'scope': 'offices',
     'status': 'experimental', 'description': 'Reserve one shallow office per distinct Manager/Bookkeeper lacking ownership, furnish a chair and table, create an office zone and assign its recorded administrator. Preserves existing offices/owners, rechecks role changes and independently verifies ownership. Synthetic model trial and safety-rejection inspection pass; successful native office use, value requirements and other nobles remain unverified.'},
    {'id': 'expansion_bedrooms', 'owner': 'ollama', 'scope': 'bedrooms',
     'status': 'experimental', 'description': 'Furnish completed shallow expansion rooms with a bed, chest and cabinet, then zone and assign an unhoused citizen. Rechecks geometry, paths, furniture and ownership; preserves existing owners and reconciles uncertain assignments. Model chooses from observed IDs under a neutral tie-break. Synthetic tests pass; successful native furnishing and assignment remain unverified. Not permanent deep-city housing.'},
    {'id': 'incremental_excavation', 'owner': 'ollama', 'scope': 'expansion',
     'status': 'experimental', 'description': 'Choose bounded same-level room additions from a persistent parent-room graph. Three-wide corridors precede rooms; all portals and excavated cells require paths to the recorded entrance. Limited to starter depth and 60-tile envelope. Geometry tests and read-only safety rejection checks pass; live designation/completion not yet verified. New planning requires beds and drink reserves.'},
    {'id': 'custom_workdetails', 'owner': 'ollama', 'scope': 'workdetails',
     'status': 'implemented_narrow', 'description': 'Ollama selects one or two observed adults for a reviewed food-supply custom detail when drinks are low. Live creation and assignment verified. Missing-citizen replacement preserves surviving members and manual edits; synthetic model trial passed, live replacement untested. Guarded interface also supports a furniture template. No arbitrary labor catalog, tool-detail control or verified job execution yet.'},
    {'id': 'administrator_appointments', 'owner': 'ollama', 'scope': 'administration',
     'status': 'implemented_narrow', 'description': 'Replace vacant Manager and Bookkeeper posts through guarded native menus. Both live appointments verified. Preserves existing holders, reconciles uncertain results, and keeps the game paused during selection. Separate experimental service handles shallow offices. Other noble appointments remain missing.'},
    {'id': 'starter_farming', 'owner': 'ollama', 'scope': 'farming',
     'status': 'experimental', 'description': 'Choose one checked ten-tile shallow soil annex, construct a 3x3 farm and configure plump-helmet production when it is the only plot. Harvest acceptance remains unverified; no general farming or deep expansion.'},
    {'id': 'drink_recovery', 'owner': 'ollama', 'scope': 'survival',
     'status': 'experimental', 'description': 'Checked still construction, shrub gathering, seedwatch and bounded barrel/bucket/brewing orders. Read-only nearby water, ice, bucket and well diagnostics; no certified winter water supply or full food-chain planner.'},
    {'id': 'order_furniture', 'owner': 'ollama', 'scope': 'production',
     'status': 'implemented', 'description': 'Bounded bed/chest/cabinet/table/chair orders with prerequisites, stock verification and duplicate protection.'},
    {'id': 'furnish_starter', 'owner': 'ollama', 'scope': 'facilities',
     'status': 'experimental', 'description': 'Choose checked furniture installations, dormitory/dining zones and food stockpile tasks in the excavated starter shelter. Capacity eight beds; not permanent assigned bedrooms.'},
    {'id': 'excavate_starter', 'owner': 'ollama', 'scope': 'excavation',
     'status': 'implemented_narrow', 'description': 'Select a screened one-level 55-tile starter layout. Stairs precede a passage and 5x5 room. One live completion verified; not general mining or aquifer crossing.'},
    {'id': 'starter_surface', 'owner': 'controller', 'scope': 'maintenance',
     'status': 'implemented', 'description': 'At most three checked trees and one carpenter workshop/fishery per goal; fixed policy, not model-selected.'},
    {'id': 'labor_management', 'owner': 'controller', 'scope': 'maintenance',
     'status': 'implemented', 'description': 'Enable installed modern labormanager. Separate Ollama service handles reviewed custom work-detail templates; no arbitrary labor catalog or automatic workforce rebalancing yet.'},
    {'id': 'play_monitor', 'owner': 'controller', 'scope': 'maintenance',
     'status': 'implemented', 'description': 'Advance time only above the emergency reachable-drink floor; dismiss recognized screens and yield to administrator menu operations. Not universal UI control or a verified water fallback.'},
    {'id': 'annual_chronicle', 'owner': 'ollama', 'scope': 'narrative',
     'status': 'experimental', 'description': 'Narrate sampled evidence after a year change; maximum 1000 words. Real rollover acceptance remains unverified.'},
)
UNAVAILABLE = ('general excavation', 'permanent deep-city housing and household planning', 'other noble appointments and noble room-value planning',
               'sustainable farming and full food-chain management', 'standalone squad creation, additional captains, adapting existing uniforms, equip-ready commissioning and combat commands', 'aquifer/water engineering', 'general game UI interaction')


# Names the 22-phase evaluator asks for, and the registered services that supply
# them. A supplied capability only removes a "missing tool" block; each phase
# still needs its own observed evidence. Unreachable military services and
# anything not built are deliberately absent.
PROVIDES = {
    'furnish_starter': ('furniture_installation', 'zone_management', 'stockpile_management'),
    'drink_recovery': ('brewing', 'seed_protection', 'stock_forecasting'),
    'starter_farming': ('food_production',),
    'administrator_offices': ('office_assignment',),
    'expansion_bedrooms': ('bedroom_construction', 'room_assignment'),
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
