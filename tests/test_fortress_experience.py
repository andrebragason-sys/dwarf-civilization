import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path

from fortress_experience import ExperienceStore


class ExperienceStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "shared" / "experience.sqlite3"
        self.store = ExperienceStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def record(self, **overrides):
        data = dict(incident_id="incident-1", fortress="Granitehome",
                    problem="Food stockpile ran low", action="Changed hauling priority",
                    outcome="observed_success", evidence={"note": "stock recovered"},
                    tags=["food", "hauling"], versions={"game": "1.0", "controller": "2"},
                    actor="controller", verified=True)
        data.update(overrides)
        return self.store.record_incident(**data)

    def test_persists_and_retrieves_across_fortresses(self):
        self.record()
        reopened = ExperienceStore(self.path)
        found = reopened.retrieve(tags=["food"], versions={"game": "1.0"})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["fortress"], "Granitehome")
        self.assertEqual(found[0]["matched_tags"], ["food"])
        self.assertTrue(found[0]["verified"])

    def test_duplicate_incident_id_is_idempotent(self):
        self.record()
        self.record(problem="Different duplicate", outcome="failed")
        found = self.store.retrieve(tags=["food"], versions={"game": "1.0"})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["problem"], "Food stockpile ran low")

    def test_versions_must_match_requested_keys(self):
        self.record()
        self.assertEqual(self.store.retrieve(tags=["food"], versions={"game": "2.0"}), [])
        self.assertEqual(self.store.retrieve(tags=["food"], versions={"missing": "x"}), [])

    def test_manual_authors_are_excluded(self):
        self.record(actor="assistant")
        self.record(incident_id="incident-2", actor="human")
        self.assertEqual(self.store.retrieve(tags=["food"], versions={"game": "1.0"}), [])

    def test_failed_and_uncertain_experiences_are_retained(self):
        self.record(outcome="failed")
        self.record(incident_id="incident-2", outcome="uncertain")
        found = self.store.retrieve(tags=["food"], versions={"game": "1.0"})
        self.assertEqual({x["outcome"] for x in found}, {"failed", "uncertain"})

    def test_limit_validation_and_enforcement(self):
        for i in range(3):
            self.record(incident_id=f"i{i}")
        self.assertEqual(len(self.store.retrieve(tags=["food"], versions={}, limit=2)), 2)
        for invalid in (0, -1, True, 1.5, 21):
            with self.subTest(limit=invalid), self.assertRaises(ValueError):
                self.store.retrieve(tags=["food"], versions={}, limit=invalid)

    def test_in_memory_database_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "disk-backed"):
            ExperienceStore(":memory:")

    def test_no_tag_overlap_is_excluded(self):
        self.record()
        self.assertEqual(self.store.retrieve(tags=["mining"], versions={}), [])


if __name__ == "__main__":
    unittest.main()
