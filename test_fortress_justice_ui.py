"""0.100.234: convictions on the game's own Justice screen; the game sets the sentence."""
import unittest

import fortress_justice as fj


class JusticeScreenTests(unittest.TestCase):
    def test_the_old_data_conviction_is_off_and_the_screen_is_on(self):
        self.assertFalse(fj.CONVICT)
        self.assertTrue(fj.CONVICT_UI)
        self.assertEqual((fj.MIN_MURDER, fj.MIN_OTHER), (2, 3))
        self.assertIn("'D_JUSTICE'", fj.UI_SOURCE)        # Opened by the game's own key, never by setting its fields.
        self.assertNotIn('info.open=true', fj.UI_SOURCE.replace(' ', ''))
        self.assertIn("K('SELECT')", fj.UI_SOURCE)        # The confirmation is answered, as a player presses Enter.
        self.assertIn("'Cold cases'", fj.UI_SOURCE)       # Named crimes go cold: both tabs are walked, scrolled.

    def test_a_conviction_is_told_with_its_witnesses_and_sentence(self):
        line = fj.conviction_line({'result': 'convicted', 'name': 'Sigun Musarathel', 'title': 'Vandalism',
                                   'witnesses': 21, 'prison': 1})
        self.assertEqual(line, 'Justice: Sigun Musarathel is convicted of vandalism on the word of 21 witnesses; '
                               'the sentence: prison (1).')
        self.assertIn('the guard', fj.conviction_line({'result': 'convicted', 'name': 'X', 'title': 'Theft', 'witnesses': 3}))
        self.assertEqual(fj.conviction_line({'result': 'no case matched'}), '')
        self.assertEqual(fj.conviction_line(None), '')

    def test_the_receipt_is_read_from_the_game(self):
        class Steward:
            def _run(self, kind, code):
                self.code = code
                return 'noise\nJUSTICE_UI:{"started": true, "eligible": 2, "previous": {"result": "convicted"}}'
        st = Steward()
        r = fj.convict_ui(st, {'save': 'autosave 1', 'site': 2192})
        self.assertTrue(r['started'])
        self.assertTrue(st.code.startswith('local p=require("json").decode('))
        self.assertIn('JUSTICE_UI:', st.code)


if __name__ == '__main__':
    unittest.main()
