import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_uniforms import step


SLOTS = ("armor", "helm", "pants", "gloves", "shoes", "shield", "battle_axe")
FULL_KIT = {"armor": 1, "helm": 1, "pants": 1, "gloves": 2,
            "shoes": 2, "shield": 1, "battle_axe": 1}


def military(*, signature="m", configured=False, training=(), drink=120):
    return {
        "citizens": 12, "adults": 12, "drink": drink, "protected_ids": [],
        "signature": signature,
        "squads": [{"id": 7, "leader_present": True, "direct_orders": 0,
                    "schedule_known": True, "training_months": list(training),
                    "membership_unresolved": False,
                    "members": [{"unit_id": 111, "position": 0}]}],
    }


def uniforms(*, signature="u", configured=False):
    return {"supported": True, "signature": signature,
            "positions": [{"squad_id": 7, "position": 0, "unit_id": 111,
                           "empty": not configured, "configured": configured}]}


def iron(*, signature="i"):
    return {"supported": True, "signature": signature, "inventory_ambiguous": False,
            "stock": dict(FULL_KIT), "allocated_items": [], "stock_ids": {slot: [] for slot in SLOTS}}


class UniformServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch("fortress_uniforms.ROOT", Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.snapshot = {"save": "s", "site": 1, "versions": {"df": "test"}, "year": 250}
        self.controller = SimpleNamespace(
            a={"deep_city": {"started": True}}, dry_run=False, loop=Mock(), steward=Mock(),
            take_model_turn=Mock(return_value=True),
        )
        self.controller.steward.interface_lock = threading.RLock()
        self.controller.steward._run.return_value = "ADMIN_PAUSED"
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {"choice_id": "7:0:111"})

    def run_with_observations(self, *, uniform_values=None, military_values=None,
                              iron_values=None):
        with patch("fortress_uniforms.run", side_effect=uniform_values or [uniforms()]) as uniform_run, \
             patch("fortress_uniforms.military_run", side_effect=military_values or [military()]) as army_run, \
             patch("fortress_uniforms.iron_run", side_effect=iron_values or [iron()]) as iron_run:
            result = step(self.controller, self.snapshot)
        return result, uniform_run, army_run, iron_run

    def test_dry_run_and_stop_gate_never_configure(self):
        self.controller.dry_run = True
        result, uniform_run, army_run, iron_run = self.run_with_observations()
        self.assertIn("DRY RUN", result)
        uniform_run.assert_called_once()
        army_run.assert_called_once()
        iron_run.assert_called_once()
        self.controller.steward._run.assert_not_called()
        self.assertEqual(self.controller.a.get("uniforms", {}).get("operations", {}), {})

        stop = Path(self.tmp.name) / "autonomy-runtime" / "stop"
        stop.parent.mkdir()
        stop.write_text("stop", encoding="utf-8")
        with patch("fortress_uniforms.run") as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()

    def test_real_helper_offers_vacant_uniform_row_with_full_kit_in_dry_run(self):
        """Exercise uniform_policy.choices with the native observer row schema."""
        self.controller.dry_run = True
        vacant = {"supported": True, "signature": "u",
                  "positions": [{"squad_id": 7, "position": 0, "unit_id": 111,
                                 "empty": True, "configured": False}]}
        with patch("fortress_uniforms.run", return_value=vacant) as uniform_run, \
             patch("fortress_uniforms.military_run", return_value=military()) as army_run, \
             patch("fortress_uniforms.iron_run", return_value=iron()) as iron_run:
            result = step(self.controller, self.snapshot)
        self.assertIn("DRY RUN", result)
        self.assertEqual(self.controller.steward.client().chat.call_count, 1)
        self.assertEqual(uniform_run.call_count, 1)
        self.assertEqual(army_run.call_count, 1)
        self.assertEqual(iron_run.call_count, 1)
        self.controller.steward._run.assert_not_called()
        self.assertEqual(self.controller.a["uniforms"]["operations"], {})

    def test_real_helper_does_not_overwrite_existing_custom_uniform(self):
        self.controller.dry_run = True
        custom = {"supported": True, "signature": "u",
                  "positions": [{"squad_id": 7, "position": 0, "unit_id": 111,
                                 "empty": False, "configured": True}]}
        with patch("fortress_uniforms.run", return_value=custom) as uniform_run, \
             patch("fortress_uniforms.military_run", return_value=military()) as army_run, \
             patch("fortress_uniforms.iron_run", return_value=iron()) as iron_run:
            result = step(self.controller, self.snapshot)
        self.assertIsNone(result)
        uniform_run.assert_called_once()
        army_run.assert_called_once()
        iron_run.assert_called_once()
        self.controller.steward.client().chat.assert_not_called()
        self.controller.steward._run.assert_not_called()
        self.assertEqual(self.controller.a["uniforms"]["operations"], {})

    def test_strict_model_choice_rejects_unlisted_or_extra_fields(self):
        for content in ('{"choice_id":"7:9:999"}',
                        '{"choice_id":"7:0:111","unit_id":111}'):
            with self.subTest(content=content):
                self.controller.steward.client().chat.return_value.message.content = content
                with patch("fortress_uniforms.run", return_value=uniforms()), \
                     patch("fortress_uniforms.military_run", return_value=military()), \
                     patch("fortress_uniforms.iron_run", return_value=iron()):
                    with self.assertRaises(ValueError):
                        step(self.controller, self.snapshot)
                self.controller.steward._run.assert_not_called()
                self.assertEqual(self.controller.a.get("uniforms", {}).get("operations", {}), {})

    def test_fresh_context_change_withholds_configuration(self):
        result, uniform_run, army_run, iron_run = self.run_with_observations(
            uniform_values=[uniforms(signature="u1"), uniforms(signature="u2")],
            military_values=[military(signature="m1"), military(signature="m1")],
            iron_values=[iron(signature="i1"), iron(signature="i1")],
        )
        self.assertIn("context changed", result)
        self.assertEqual(uniform_run.call_count, 2)
        self.assertEqual(army_run.call_count, 2)
        self.assertEqual(iron_run.call_count, 2)
        self.assertEqual(self.controller.a["uniforms"]["operations"], {})

    def test_uncertain_intent_waits_without_replay(self):
        record = {"id": "7:0:111", "squad_id": 7, "position": 0, "unit_id": 111,
                  "status": "uncertain"}
        self.controller.a["uniforms"] = {"operations": {record["id"]: record}}
        result, uniform_run, army_run, iron_run = self.run_with_observations()
        self.assertIn("without replay", result)
        self.assertEqual(record["status"], "uncertain")
        uniform_run.assert_called_once()
        army_run.assert_not_called()
        iron_run.assert_not_called()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_independent_observation_verifies_configuration_and_manual_change_supersedes(self):
        record = {"id": "7:0:111", "squad_id": 7, "position": 0, "unit_id": 111,
                  "status": "intent"}
        self.controller.a["uniforms"] = {"operations": {record["id"]: record}}
        _, uniform_run, army_run, iron_run = self.run_with_observations(
            uniform_values=[uniforms(configured=True)])
        self.assertEqual(record["status"], "configuration_verified")
        uniform_run.assert_called_once()
        army_run.assert_called_once()
        iron_run.assert_called_once()
        self.controller.take_model_turn.assert_not_called()

        self.controller.a["uniforms"]["observation"] = uniforms(configured=False)
        _, uniform_run, army_run, iron_run = self.run_with_observations(
            uniform_values=[uniforms(configured=False)])
        self.assertEqual(record["status"], "superseded")
        uniform_run.assert_called_once()
        army_run.assert_called_once()
        iron_run.assert_called_once()
        self.controller.take_model_turn.assert_not_called()

    def test_intent_is_saved_before_configuration_and_post_observation_verifies(self):
        observations = [uniforms(), uniforms(), {**uniforms(configured=True)}]

        def run_effect(_steward, _snapshot, choice=None, **kwargs):
            if choice is not None:
                record = self.controller.a["uniforms"]["operations"]["7:0:111"]
                self.assertEqual(record["status"], "intent")
                self.assertTrue(kwargs.get("allow_changes"))
                return {"status": "configured"}
            return observations.pop(0)

        with patch("fortress_uniforms.run", side_effect=run_effect) as uniform_run, \
             patch("fortress_uniforms.military_run", side_effect=[military(), military()]), \
             patch("fortress_uniforms.iron_run", side_effect=[iron(), iron()]):
            result = step(self.controller, self.snapshot)
        self.assertIn("configuration_verified", result)
        record = self.controller.a["uniforms"]["operations"]["7:0:111"]
        self.assertEqual(record["status"], "configuration_verified")
        self.assertEqual(uniform_run.call_count, 4)
        self.controller.loop.save.assert_called()


if __name__ == "__main__":
    unittest.main()
