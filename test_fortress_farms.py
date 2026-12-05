import unittest
from unittest.mock import Mock

from fortress_farms import code, survey


class FarmSurveyTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = {'save': 'region1', 'site': 7}

    def test_code_is_bound_and_read_only(self):
        result = code(self.snapshot)
        self.assertIn('bound.save', result)
        self.assertIn('bound.site', result)
        self.assertIn('FARM_SURVEY_RESULT:', result)
        self.assertIn('flags.hidden', result)
        self.assertNotIn('dfhack.run_script', result)
        self.assertNotIn('constructBuilding', result)
        self.assertNotIn('designations.', result)

    def test_invalid_fortress_identity_rejected(self):
        for snapshot in (None, {}, {'save': '', 'site': 1},
                         {'save': 's', 'site': True}, {'save': 's', 'site': -1}):
            with self.subTest(snapshot=snapshot), self.assertRaises(ValueError):
                code(snapshot)

    def test_parses_bounded_survey_json(self):
        steward = Mock()
        steward._run.return_value = 'prefix FARM_SURVEY_RESULT:{"farm_candidates":[],"crops":[]}\n'
        self.assertEqual(survey(steward, self.snapshot),
                         {'farm_candidates': [], 'crops': []})
        steward._run.assert_called_once()
        self.assertEqual(steward._run.call_args.args[0], 'lua')

    def test_missing_or_malformed_receipt_rejected(self):
        steward = Mock()
        for output in ('no result', 'FARM_SURVEY_RESULT:not-json',
                       'FARM_SURVEY_RESULT:{"crops":[]}'):
            steward._run.return_value = output
            with self.subTest(output=output), self.assertRaises(RuntimeError):
                survey(steward, self.snapshot)


if __name__ == '__main__':
    unittest.main()
