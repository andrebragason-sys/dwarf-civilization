import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from facility_layouts import starter_layout


class StarterLayoutTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"x": 10, "y": 20, "z": 5}
        self.tasks = starter_layout(self.plan)

    def test_bounds_and_source_anchor(self):
        for task in self.tasks:
            self.assertGreaterEqual(task["x"], 0)
            self.assertGreaterEqual(task["y"], 0)
            self.assertEqual(task["z"], self.plan["z"] - 1)
            self.assertLess(task["x"] + task["width"] - 1, 10000)
            self.assertLess(task["y"] + task["height"] - 1, 10000)
            self.assertEqual(task["source"], self.plan)
        with self.assertRaises(ValueError):
            starter_layout({"x": 0, "y": 20, "z": 5})
        with self.assertRaises(ValueError):
            starter_layout({"x": 9997, "y": 20, "z": 5})
        with self.assertRaises(ValueError):
            starter_layout({"x": 10, "y": 9990, "z": 5})

    def test_exactly_eight_beds_have_unique_locations(self):
        beds = [t for t in self.tasks if t["kind"] == "bed"]
        self.assertEqual(len(beds), 8)
        self.assertEqual(len({(t["x"], t["y"], t["z"]) for t in beds}), 8)

    def test_corridor_has_no_furniture_and_food_pile_is_temporary(self):
        x, y, z = self.plan["x"], self.plan["y"], self.plan["z"] - 1
        furniture = [t for t in self.tasks if t["action"] == "place_furniture"]
        self.assertFalse(any(t["z"] == z and x <= t["x"] < x + 3
                            and y + 3 <= t["y"] <= y + 6 for t in furniture))
        food = next(t for t in self.tasks if t["kind"] == "food")
        self.assertEqual((food["x"], food["y"], food["width"], food["height"]),
                         (x, y + 4, 3, 2))
        self.assertEqual(food["action"], "create_stockpile")

    def test_zones_and_optional_chest(self):
        dorm = next(t for t in self.tasks if t["kind"] == "dormitory")
        dining = next(t for t in self.tasks if t["kind"] == "dining")
        self.assertEqual((dorm["x"], dorm["y"], dorm["width"], dorm["height"]),
                         (9, 27, 5, 4))
        self.assertEqual((dining["x"], dining["y"], dining["width"], dining["height"]),
                         (10, 31, 3, 1))
        self.assertNotIn("chest", [t["kind"] for t in self.tasks])
        with_chest = starter_layout({**self.plan, "include_chest": True})
        self.assertEqual(sum(t["kind"] == "chest" for t in with_chest), 1)

    def test_coordinate_and_option_types_are_strict(self):
        for bad_plan in (
            {"x": True, "y": 20, "z": 5},
            {"x": 10, "y": 20.0, "z": 5},
            {"x": -1, "y": 20, "z": 5},
            {"x": 10, "y": 20, "z": 10000},
            {"x": 10, "y": 20, "z": 5, "include_chest": 1},
            None,
        ):
            with self.subTest(plan=bad_plan), self.assertRaises(ValueError):
                starter_layout(bad_plan)


if __name__ == "__main__":
    unittest.main()
