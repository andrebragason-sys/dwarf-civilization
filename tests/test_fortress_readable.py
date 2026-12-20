import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_readable import codes_in, plain, readable


class ReadableTests(unittest.TestCase):
    def test_codes_become_everyday_words(self):
        self.assertEqual(plain("The well waits for 'TRAPPARTS'."), "The well waits for 'mechanism'.")
        self.assertEqual(plain('PLANT_GROWTH and PLANT'), 'fruit and leaves and plants')
        self.assertEqual(plain('jobs: ConstructThrone, wood_block x5'), 'jobs: making a chair, wooden blocks x5')
        self.assertEqual(plain('ConstructWeaponRack'), 'making weapon rack')  # Unknown job codes too.
        self.assertEqual(plain('SOME_NEW_CODE'), 'some new code')

    def test_names_and_ordinary_words_stay(self):
        text = 'I watched Urist McMiner and Ónul Idalis carry a Bed. OK.'
        self.assertEqual(plain(text), text)
        self.assertEqual(codes_in(text), [])

    def test_payloads_keep_field_names_but_translate_item_keys(self):
        payload = {'needs': ['TRAPPARTS'], 'stocks_over_time': [{'DRINK': 30}], 'overseer_diary': ['Need CHAIN']}
        self.assertEqual(readable(payload), {'needs': ['mechanism'], 'stocks_over_time': [{'drink': 30}],
                                             'overseer_diary': ['Need rope']})

    def test_codes_left_in_a_story_are_found(self):
        self.assertEqual(codes_in('Still no TRAPPARTS; MakeChain queued.'), ['MakeChain', 'TRAPPARTS'])


if __name__ == '__main__':
    unittest.main()
