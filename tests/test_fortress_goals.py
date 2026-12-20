import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest
from pathlib import Path

from fortress_goals import PHASES, evaluate_phases


ROOT = Path(__file__).resolve().parent.parent


class FortressGoalsTests(unittest.TestCase):
    def test_catalog_matches_all_goal_and_audit_phase_ids_and_titles(self):
        goal = json.loads((ROOT / "city_goal_autonomous.json").read_text(encoding="utf-8"))
        audit = json.loads((ROOT / "capability_audit.json").read_text(encoding="utf-8"))
        expected_ids = [phase["id"] for phase in goal["milestones"]]
        self.assertEqual(len(PHASES), 22)
        self.assertEqual([phase["id"] for phase in PHASES], expected_ids)
        self.assertEqual([phase["id"] for phase in audit["phases"]], expected_ids)
        self.assertTrue(all(phase["title"] for phase in PHASES))
        self.assertTrue(all(phase["evidence"] or phase.get('evidence_any') for phase in PHASES))

    def test_dependencies_require_verified_prerequisites(self):
        result = evaluate_phases({}, set(PHASES[0]['capabilities']) | set(PHASES[1]['capabilities']))
        phases = {phase["id"]: phase for phase in result}
        self.assertEqual(phases["survey"]["status"], "ready")
        self.assertEqual(phases["starter"]["status"], "blocked_prerequisite")
        self.assertEqual(phases["starter"]["prerequisites"], ["survey"])

    def test_missing_capabilities_block_even_with_all_claimed_evidence(self):
        evidence = {key: True for phase in PHASES for key in phase["evidence"]}
        available = {"order_furniture", "excavate_starter", "starter_surface",
                     "labor_management", "play_monitor", "annual_chronicle"}
        result = evaluate_phases(evidence, available)
        by_id = {phase["id"]: phase for phase in result}
        self.assertEqual(by_id["survey"]["status"], "blocked_capability")
        self.assertTrue(by_id["survey"]["missing_capabilities"])
        self.assertEqual(by_id["starter"]["status"], "blocked_capability")

    def test_false_and_missing_predicates_prevent_verification(self):
        phase = PHASES[0]
        evidence = {key: True for key in phase["evidence"]}
        evidence[phase["evidence"][0]] = False
        result = evaluate_phases(evidence, set(phase['capabilities']))[0]
        self.assertEqual(result["missing_evidence"], [phase["evidence"][0]])
        self.assertEqual(result["status"], "in_progress")

    def test_evidence_progress_status_and_regression_are_stateless(self):
        capabilities = set(PHASES[0]["capabilities"])
        one = PHASES[0]["evidence"][0]
        all_evidence = {key: True for key in PHASES[0]["evidence"]}
        self.assertEqual(evaluate_phases({one: True}, capabilities)[0]["status"], "in_progress")
        self.assertEqual(evaluate_phases(all_evidence, capabilities)[0]["status"], "verified")
        self.assertEqual(evaluate_phases({}, capabilities)[0]["status"], "ready")

    def test_prose_and_item_counts_are_not_evidence(self):
        evidence = {"starter": "Everything is complete", "bed": 40,
                    "starter.bed_installed": 40}
        phase = evaluate_phases(evidence, {"excavate_starter", "order_furniture", "starter_surface"})[1]
        self.assertNotEqual(phase["status"], "verified")
        self.assertIn("starter.bed_installed", phase["missing_evidence"])

    def test_aquifer_not_present_branch_and_regression(self):
        evidence = {key: True for phase in PHASES for key in phase["evidence"]}
        evidence["aquifer.not_present_verified"] = True
        for phase in PHASES:
            for group in phase.get("evidence_any", []):
                for option in group:
                    for key in option:
                        evidence[key] = True
        evidence["aquifer.crossing_sealed"] = False
        capabilities = {name for phase in PHASES for name in phase["capabilities"]}
        capabilities.update({"terrain_survey", "district_planning", "guild_requirements"})
        self.assertEqual({p["id"]: p for p in evaluate_phases(evidence, capabilities)}["aquifer"]["status"], "verified")
        evidence["aquifer.not_present_verified"] = False
        result = {p["id"]: p for p in evaluate_phases(evidence, capabilities)}["aquifer"]
        self.assertNotEqual(result["status"], "verified")
        self.assertIn("aquifer.not_present_verified", result["missing_evidence"])

    def test_culture_guildhall_not_required_alternative(self):
        evidence = {key: True for phase in PHASES for key in phase["evidence"]}
        evidence["guildhall.not_required_verified"] = True
        evidence["culture.guildhall_eight_relevant_professionals"] = False
        evidence["culture.guildhall_requirements_met"] = False
        capabilities = {name for phase in PHASES for name in phase["capabilities"]}
        capabilities.update({"terrain_survey", "district_planning"})
        # Verify all other phases too, including their applicability predicates.
        for phase in PHASES:
            for group in phase.get("evidence_any", []):
                for option in group:
                    for key in option:
                        evidence[key] = True
        evidence["culture.guildhall_eight_relevant_professionals"] = False
        evidence["culture.guildhall_requirements_met"] = False
        culture = {p["id"]: p for p in evaluate_phases(evidence, capabilities)}["culture"]
        self.assertEqual(culture["status"], "verified")

    def test_only_true_booleans_count_as_predicates(self):
        phase = PHASES[0]
        evidence = {key: 1 for key in phase["evidence"]}
        result = evaluate_phases(evidence, set(phase["capabilities"]))[0]
        self.assertNotEqual(result["status"], "verified")

    def test_no_guild_requirement_does_not_bypass_civic_capabilities(self):
        evidence = {key: True for phase in PHASES for key in phase['evidence']}
        evidence['guildhall.not_required_verified'] = True
        result = {p['id']:p for p in evaluate_phases(evidence,set())}['culture']
        self.assertEqual(result['status'],'blocked_capability')
        self.assertIn('civic_construction',result['missing_capabilities'])


if __name__ == "__main__":
    unittest.main()
