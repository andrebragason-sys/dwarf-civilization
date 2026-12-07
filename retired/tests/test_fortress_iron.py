import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_iron import reconcile, step


SLOTS = ("armor", "helm", "pants", "gloves", "shoes", "shield", "battle_axe")


def iron_observation(*, signature="iron-state", orders=(), armor_stock=0):
    equipped = {slot: 0 for slot in SLOTS}
    stock = {slot: 0 for slot in SLOTS}
    stock["armor"] = armor_stock
    return {
        "supported": True, "manager_present": True, "forge_ready": True,
        "inventory_ambiguous": False, "iron_bars": 12, "fuel": 8,
        "drink": 120, "citizens": 12, "signature": signature,
        "pending": {slot: 0 for slot in SLOTS}, "orders": list(orders),
        "order_ids": [order["id"] for order in orders],
        "stock_ids": {slot: ([500] if slot == "armor" and armor_stock else []) for slot in SLOTS},
        "stock": stock,
    }


def army_observation(*, signature="army-state"):
    return {
        "signature": signature,
        "squads": [{"id": 7, "membership_unresolved": False, "members": [
            {"unit_id": 11, "equipped": {slot: 0 for slot in SLOTS}},
        ]}],
    }


def enabled_controller(*, dry_run=False):
    controller = SimpleNamespace(
        a={"deep_city": {"started": True}}, dry_run=dry_run,
        loop=Mock(), steward=Mock(), take_model_turn=Mock(return_value=True),
    )
    controller.steward.interface_lock = threading.RLock()
    controller.steward._run.return_value = "ADMIN_PAUSED"
    controller.steward.client().chat.return_value.message.content = json.dumps({"slot": "armor"})
    return controller


class IronEquipmentServiceTests(unittest.TestCase):
    def test_missing_supply_and_ambiguous_equipment_do_not_call_model(self):
        for key, value in [('inventory_ambiguous', True), ('drink', 0), ('forge_ready', False),
                           ('iron_bars', 2), ('fuel', 1), ('supported', False), ('manager_present', False)]:
            with self.subTest(key=key):
                self.controller = enabled_controller()
                o = iron_observation()
                o[key] = value
                with patch('fortress_iron.run', return_value=o), patch('fortress_iron.military_run') as army:
                    self.assertIsNone(step(self.controller, self.snapshot))
                army.assert_not_called()
                self.controller.take_model_turn.assert_not_called()

    def test_receipt_is_not_order_verification(self):
        with patch('fortress_iron.run', side_effect=[iron_observation(), iron_observation(),
                   {'status': 'submitted'}, iron_observation()]), \
                patch('fortress_iron.military_run', return_value=army_observation()):
            step(self.controller, self.snapshot)
        self.assertEqual(self.controller.a['iron_equipment']['operation']['status'], 'uncertain')

    def test_new_output_immediately_allocated_can_be_observed(self):
        record = {'slot': 'armor', 'status': 'order_verified', 'order_id': 2,
                  'before_orders': [1], 'before_stock': [49]}
        o = iron_observation()
        o['allocated_items'] = [{'id': 50, 'slot': 'armor', 'unit_id': 11}]
        reconcile(record, o)
        self.assertEqual(record['status'], 'output_observed')
        self.assertEqual(record['observed_new_stock_ids'], [50])

    def test_preexisting_reserved_item_is_not_new_output(self):
        record = {'slot': 'armor', 'status': 'order_verified', 'order_id': 2,
                  'before_orders': [1], 'before_stock': [50]}
        o = iron_observation()
        o['allocated_items'] = [{'id': 50, 'slot': 'armor', 'unit_id': 11}]
        reconcile(record, o)
        self.assertEqual(record['status'], 'awaiting_output')
        self.assertEqual(record['observed_new_stock_ids'], [])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch("fortress_iron.ROOT", Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {"save": "save-one", "site": 1, "versions": {"df": "test"},
                         "year": 250, "tick": 1000}
        self.controller = enabled_controller()

    def test_dry_run_never_pauses_or_persists_intent(self):
        self.controller.dry_run = True
        with patch("fortress_iron.run", return_value=iron_observation()) as native, \
             patch("fortress_iron.military_run", return_value=army_observation()):
            result = step(self.controller, self.snapshot)
        self.assertIn("DRY RUN", result)
        native.assert_called_once()
        self.controller.steward._run.assert_not_called()
        self.assertNotIn("operation", self.controller.a.get("iron_equipment", {}))

    def test_stop_gate_prevents_even_observation(self):
        stop = Path(self.tmp.name) / "autonomy-runtime" / "stop"
        stop.parent.mkdir()
        stop.write_text("stop", encoding="utf-8")
        with patch("fortress_iron.run") as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_uncertain_intent_is_reconciled_without_replay_or_new_model_turn(self):
        record = {"slot": "armor", "status": "uncertain", "year": 250,
                  "before_orders": [], "before_stock": []}
        self.controller.a["iron_equipment"] = {"operation": record, "history": [record]}
        with patch("fortress_iron.run", return_value=iron_observation()) as native, \
             patch("fortress_iron.military_run") as army:
            result = step(self.controller, self.snapshot)
        self.assertIn("no duplicate submission", result)
        self.assertEqual(record["status"], "uncertain")
        native.assert_called_once()
        army.assert_not_called()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_reconciliation_requires_new_unique_order_and_later_output(self):
        record = {"slot": "armor", "status": "intent", "before_orders": [1], "before_stock": []}
        visible_order = {"id": 2, "slot": "armor", "amount_total": 1, "amount_left": 1}
        reconcile(record, iron_observation(orders=[visible_order]))
        self.assertEqual(record["status"], "order_verified")
        self.assertEqual(record["order_id"], 2)
        reconcile(record, iron_observation())
        self.assertEqual(record["status"], "awaiting_output")
        reconcile(record, iron_observation(armor_stock=1))
        self.assertEqual(record["status"], "output_observed")
        self.assertIn("equipping unproven", record["boundary"])

    def test_ambiguous_order_reconciliation_stays_uncertain(self):
        record = {"slot": "armor", "status": "intent", "before_orders": [], "before_stock": []}
        orders = [
            {"id": 2, "slot": "armor", "amount_total": 1, "amount_left": 1},
            {"id": 3, "slot": "armor", "amount_total": 1, "amount_left": 1},
        ]
        reconcile(record, iron_observation(orders=orders))
        self.assertEqual(record["status"], "uncertain")
        self.assertNotIn("order_id", record)

    def test_model_payload_is_strictly_validated(self):
        for content, error in (("not-json", json.JSONDecodeError),
                               ('{"slot":"weapon"}', ValueError),
                               ('{"slot":"armor","amount":99}', ValueError)):
            with self.subTest(content=content):
                self.controller = enabled_controller()
                self.controller.steward.client().chat.return_value.message.content = content
                with patch("fortress_iron.run", return_value=iron_observation()), \
                     patch("fortress_iron.military_run", return_value=army_observation()):
                    with self.assertRaises(error):
                        step(self.controller, self.snapshot)
                self.controller.steward._run.assert_not_called()

    def test_fresh_state_change_withholds_order_and_does_not_record_intent(self):
        with patch("fortress_iron.run", side_effect=[
                iron_observation(signature="initial"), iron_observation(signature="changed")]) as native, \
             patch("fortress_iron.military_run", return_value=army_observation()):
            result = step(self.controller, self.snapshot)
        self.assertIn("context changed", result)
        self.assertEqual(native.call_count, 2)
        self.assertNotIn("operation", self.controller.a["iron_equipment"])
        self.assertEqual(self.controller.a["iron_equipment"].get("history", []), [])
        self.assertEqual(self.controller.steward._run.call_count, 1)  # safety pause only

    def test_annual_order_budget_stops_before_model_or_military(self):
        self.controller.a["iron_equipment"] = {"history": [{"year": 250} for _ in range(40)]}
        with patch("fortress_iron.run", return_value=iron_observation()) as native, \
             patch("fortress_iron.military_run") as army:
            result = step(self.controller, self.snapshot)
        self.assertIn("annual order budget", result)
        native.assert_called_once()
        army.assert_not_called()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_intent_is_durable_before_submit_and_lost_receipt_is_never_replayed(self):
        order = {"id": 41, "slot": "armor", "amount_total": 1, "amount_left": 1}
        native_calls = []

        def run_side_effect(_steward, _snapshot, slot=None, **kwargs):
            native_calls.append((slot, kwargs))
            if slot is None:
                if len(native_calls) == 1:
                    return iron_observation()
                if len(native_calls) == 2:
                    return iron_observation()
            if slot == 'armor' and len(native_calls) == 3:
                self.assertEqual(self.controller.a["iron_equipment"]["operation"]["status"], "intent")
                self.controller.loop.save.assert_called()
                raise RuntimeError("receipt lost")
            self.fail("uncertain request must not be replayed")

        with patch("fortress_iron.run", side_effect=run_side_effect), \
             patch("fortress_iron.military_run", return_value=army_observation()):
            with self.assertRaisesRegex(RuntimeError, "receipt lost"):
                step(self.controller, self.snapshot)
        record = self.controller.a["iron_equipment"]["operation"]
        self.assertEqual(record["status"], "uncertain")
        self.assertEqual([call[0] for call in native_calls], [None, None, "armor"])
        self.controller.loop.save.assert_called()

        self.controller.take_model_turn.reset_mock()
        with patch("fortress_iron.run", return_value=iron_observation()) as observe_only, \
             patch("fortress_iron.military_run") as army:
            step(self.controller, self.snapshot)
        observe_only.assert_called_once()
        army.assert_not_called()
        self.controller.take_model_turn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
