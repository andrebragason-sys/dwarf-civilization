"""Pure, evidence-based evaluator for the 22 fortress milestones.

Evidence keys are independent observation predicates. Narrative descriptions,
item totals, attempted actions, and assistant activity are intentionally absent.
"""

from __future__ import annotations


_ROWS = [
    ("survey", "Survey the embark and reserve future districts", (), ("terrain_survey", "district_planning"),
     ("survey.terrain_verified", "survey.entrance_verified", "survey.districts_reserved")),
    ("starter", "Establish compact shallow shelter", ("survey",),
     ("excavate_starter", "order_furniture", "starter_surface", "furniture_installation",
      "zone_management", "stockpile_management"),
     ("starter.shelter_in_use", "starter.bed_installed", "starter.chest_installed",
      "starter.cabinet_installed", "starter.supplies_inside", "starter.workshops_reachable")),
    ("entrance", "Create a controllable entrance and retreat route", ("starter",),
     ("barrier_control", "civilian_burrows", "route_verification"),
     ("entrance.barrier_control_verified", "entrance.retreat_drill_passed", "entrance.no_bypass_verified")),
    ("food", "Stabilize food, brewing and seeds", ("starter",),
     ("food_production", "brewing", "seed_protection", "stock_forecasting"),
     ("food.food_replenishes", "food.drink_replenishes", "food.seed_supply_sustainable",
      "food.reserves_exceed_consumption")),
    ("workshops", "Establish manufacturing, management and trade", ("starter",),
     ("workshop_construction", "administrator_appointments", "office_assignment", "trade_control"),
     ("workshops.production_operational", "workshops.manager_and_bookkeeper_active",
      "workshops.offices_assigned", "workshops.trade_cycle_completed")),
    ("care", "Provide initial healthcare and comfort", ("starter",),
     ("hospital_management", "water_access", "burial", "worship"),
     ("care.hospital_supplied", "care.medical_staff_active", "care.safe_water_accessible",
      "care.worship_available", "care.burial_arrangements_ready")),
    ("migrants", "Prepare capacity for migrants and early threats", ("food", "workshops", "care"),
     ("migration_management", "housing_assignment", "threat_response", "order_furniture"),
     ("migrants.capacity_buffer_verified", "migrants.reserves_scaled_to_population",
      "migrants.essential_labor_protected", "migrants.initial_defense_ready")),
    ("deep_survey", "Survey permanent city geology", ("migrants",),
     ("deep_terrain_survey", "district_planning"),
     ("deep_survey.dry_site_verified", "deep_survey.corridors_reserved",
      "deep_survey.utilities_planned", "deep_survey.exploration_isolated")),
    ("aquifer", "Seal and verify the aquifer crossing", ("deep_survey",),
     ("aquifer_engineering", "water_sensing", "hazardous_plan_review"),
     ()),
    ("city_core", "Build broad circulation and defensive core", ("deep_survey", "aquifer"),
     ("deep_excavation", "architectural_verification", "defensive_isolation"),
     ("city_core.public_corridors_three_wide", "city_core.landings_verified",
      "city_core.architecture_review_passed", "city_core.isolation_points_verified")),
    ("militia", "Form and equip rotating militia squads", ("migrants", "workshops"),
     ("military_control", "equipment_verification", "labor_protection"),
     ("militia.squads_active", "militia.iron_armor_equipped", "militia.iron_axes_and_shields_equipped",
      "militia.training_rotation_observed", "militia.civilian_supply_functioning")),
    ("well", "Commission protected internal water", ("aquifer", "city_core"),
     ("well_engineering", "water_sensing", "water_shutoff"),
     ("well.supply_isolated", "well.filling_test_passed", "well.pressure_test_passed",
      "well.shutdown_test_passed", "well.maintenance_verified")),
    ("neighborhood", "Complete the first permanent neighborhood", ("city_core", "well"),
     ("bedroom_construction", "furniture_installation", "room_assignment"),
     ("neighborhood.module_complete", "neighborhood.occupied_rooms_assigned",
      "neighborhood.every_bedroom_has_bed", "neighborhood.every_bedroom_has_chest",
      "neighborhood.every_bedroom_has_cabinet")),
    ("production", "Migrate production and storage gradually", ("neighborhood",),
     ("industry_construction", "production_management", "stockpile_management"),
     ("production.replacements_operational_before_retirement", "production.clothing_supply_sufficient",
      "production.metalworking_operational", "production.medical_supply_sufficient")),
    ("dining", "Create the grand dining hall", ("neighborhood", "production"),
     ("civic_construction", "zone_management", "furniture_installation"),
     ("dining.furnished", "dining.correctly_zoned", "dining.observed_in_use",
      "dining.expansion_space_reserved")),
    ("mist", "Commission civic waterfall and mist promenade", ("well", "dining"),
     ("waterfall_engineering", "water_containment", "water_shutdown"),
     ("mist.reaches_protected_walkway", "mist.water_contained", "mist.shutdown_test_passed",
      "mist.performance_test_passed")),
    ("culture", "Develop tavern, temples and guild avenue", ("dining", "neighborhood"),
     ("civic_construction", "room_assignment"),
     ("culture.tavern_used_and_serviced", "culture.temples_used_and_serviced")),
    ("library", "Build scholarly quarter and library", ("culture",),
     ("library_construction", "writing_supply", "room_assignment"),
     ("library.usable_books_and_writing_materials", "library.scholars_or_scribes_active",
      "library.activity_observed")),
    ("institutions", "Complete hospital, administration and memorial districts", ("care", "culture"),
     ("institution_management", "administrator_appointments", "room_assignment"),
     ("institutions.hospital_operational", "institutions.administration_operational",
      "institutions.burial_and_memorials_operational", "institutions.obligations_and_justice_serviced")),
    ("defense", "Test layered city defenses", ("entrance", "militia", "city_core"),
     ("military_control", "civilian_burrows", "barrier_control", "lockdown_drill"),
     ("defense.squads_equipped", "defense.fallback_positions_verified",
      "defense.civilian_lockdown_drill_passed", "defense.supplies_behind_inner_defenses")),
    ("expansion", "Expand districts and repurpose the shallow fort", ("production", "institutions", "defense"),
     ("district_expansion", "demand_forecasting", "starter_repurposing"),
     ("expansion.modules_match_measured_demand", "expansion.shallow_fort_repurposed_usefully",
      "expansion.hazardous_projects_reviewed")),
    ("stable_city", "Demonstrate sustained city operation", ("expansion", "mist", "library"),
     ("long_run_monitoring", "recovery_testing", "annual_chronicle"),
     ("stable_city.seasonal_supplies_and_welfare_verified", "stable_city.maintenance_and_recovery_verified",
      "stable_city.defensive_readiness_verified", "stable_city.full_year_unattended_run_passed",
      "stable_city.annual_chronicle_evidence_checked")),
]

PHASES = [
    {"id": phase_id, "title": title, "prerequisites": list(prerequisites),
     "capabilities": list(capabilities), "evidence": list(evidence)}
    for phase_id, title, prerequisites, capabilities, evidence in _ROWS
]

# Applicability branches are explicit independent observations. For aquifers,
# either no crossing is present, or a present crossing is sealed and checked.
PHASES[8]["evidence_any"] = [[
    ["aquifer.not_present_verified"],
    ["aquifer.crossing_sealed", "aquifer.overhead_sources_checked",
     "aquifer.occupied_routes_observed_dry"],
]]
# Culture is complete when its public venues are operating and the guildhall
# is either required and compliant, or independently verified as not required.
PHASES[16]["evidence_any"] = [[
    ["culture.guildhall_eight_relevant_professionals", "culture.guildhall_requirements_met"],
    ["guildhall.not_required_verified"],
]]


def evaluate_phases(evidence: dict[str, bool], capabilities: set[str]) -> list[dict]:
    """Return current phase states, derived only from supplied predicate booleans.

    A true predicate means an independent observer verified that specific fact.
    Missing keys and false values are both missing evidence. The evaluator is
    stateless: callers may remove evidence and a prior verified phase reopens.
    """
    if not isinstance(evidence, dict):
        raise TypeError("evidence must be a dict of predicate names to booleans")
    if not isinstance(capabilities, (set, frozenset)):
        raise TypeError("capabilities must be a set of capability names")

    results = []
    by_id = {}
    for phase in PHASES:
        applicable_no_aquifer = phase["id"] == "aquifer" and evidence.get("aquifer.not_present_verified") is True
        required_capabilities = phase["capabilities"]
        if applicable_no_aquifer:
            required_capabilities = ()
        if phase["id"] == "culture" and evidence.get("guildhall.not_required_verified") is not True:
            required_capabilities = (*required_capabilities, "guild_requirements")
        missing_capabilities = [name for name in required_capabilities if name not in capabilities]
        missing_evidence = [name for name in phase["evidence"] if evidence.get(name) is not True]
        alternatives_met = True
        alternative_missing = []
        for group in phase.get("evidence_any", []):
            if not any(all(evidence.get(name) is True for name in option) for option in group):
                alternatives_met = False
                # Report the shortest unsatisfied alternative as actionable evidence.
                alternative_missing.extend(min(
                    ([name for name in option if evidence.get(name) is not True] for option in group),
                    key=len,
                ))
        if alternative_missing:
            missing_evidence.extend(alternative_missing)
        prerequisites = list(phase["prerequisites"])
        if missing_capabilities:
            status = "blocked_capability"
        elif any(by_id[dependency]["status"] != "verified" for dependency in prerequisites):
            status = "blocked_prerequisite"
        elif not missing_evidence and alternatives_met:
            status = "verified"
        elif (any(evidence.get(name) is True for name in phase["evidence"])
              or any(evidence.get(name) is True
                     for group in phase.get("evidence_any", []) for option in group for name in option)):
            status = "in_progress"
        else:
            status = "ready"
        result = {"id": phase["id"], "title": phase["title"], "status": status,
                  "missing_capabilities": missing_capabilities,
                  "missing_evidence": missing_evidence, "prerequisites": prerequisites}
        results.append(result)
        by_id[phase["id"]] = result
    return results
