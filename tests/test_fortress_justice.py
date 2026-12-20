import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
import fortress_justice as fj


class JusticeTest(unittest.TestCase):
    def test_chains_a_tenth_six_to_sixteen(self):
        self.assertEqual(fj.chains_wanted(30), 6)
        self.assertEqual(fj.chains_wanted(137), 14)
        self.assertEqual(fj.chains_wanted(400), 16)

    def test_hammerer_metric(self):
        state = {'hammerer_office': True, 'hammerer_free': True, 'murders': 2, 'chains': 14}
        self.assertTrue(fj.hammerer_ok({}, state, 137, True))
        self.assertFalse(fj.hammerer_ok({}, state, 99, True))
        self.assertFalse(fj.hammerer_ok({}, state, 137, False))
        self.assertFalse(fj.hammerer_ok({}, dict(state, murders=0), 137, True))
        self.assertFalse(fj.hammerer_ok({}, dict(state, chains=6), 137, True))
        self.assertFalse(fj.hammerer_ok({}, dict(state, hammerer_free=False), 137, True))

    def test_jail_floor_alone(self):
        sk = {'quarry': {'plan': {'start': {'x': 102, 'y': 85}}}, 'justice': {'jail_z': 138, 'below_z': 137, 'citizens': 137}}
        room = fj.layout(sk)['jail_floor']
        self.assertEqual({t['z'] for t in room['tiles']}, {138})
        self.assertEqual(room['tiles'][0], {'x': 154, 'y': 86, 'z': 138, 'dig': 'DownStair'})
        self.assertEqual(len(room['furniture']), 15)  # Fourteen chains and the door (0.100.97).
        self.assertEqual(room['zones'][0]['type'], 'Dungeon')
        self.assertEqual(fj.layout({}), {})

    def test_jail_by_a_shaft_from_above(self):
        sk = {'quarry': {'plan': {'start': {'x': 102, 'y': 85}}},
              'justice': {'jail_z': 138, 'citizens': 137, 'entry': {'x': 103, 'y': 86, 'top': 141, 'z': 138}}}
        room = fj.layout(sk)['jail_floor138']
        self.assertEqual(room['tiles'][:4], [{'x': 103, 'y': 86, 'z': 141, 'dig': 'DownStair'},
                                             {'x': 103, 'y': 86, 'z': 140, 'dig': 'UpDownStair'},
                                             {'x': 103, 'y': 86, 'z': 139, 'dig': 'UpDownStair'},
                                             {'x': 103, 'y': 86, 'z': 138, 'dig': 'UpStair'}])
        self.assertEqual(room['zones'][0]['x'], 97)
        self.assertEqual(room['furniture'][1]['y'], 90)


    def test_cases_ready_told_once(self):
        state = {'trial_cases': [{'id': 214, 'crime': 'Theft', 'year': 263, 'named': [
            {'id': 1, 'name': 'Ast Eribthol "Gorgedeeps", Stonecutter', 'citizen': True, 'by': 'Isdi Tumwistodi "Machinedive", chieftain'}]},
            {'id': 208, 'crime': 'Espionage', 'year': 261, 'named': [{'id': 2, 'name': 'Geb Engduledin', 'by': 'confession'}]},
            {'id': 9, 'crime': 'Murder', 'year': 262, 'named': [{'id': 3, 'name': 'Dead One', 'dead': True}]},
            {'id': 10, 'crime': 'Theft', 'year': 262, 'named': [{'id': 4}]}]}
        memory = {}
        fresh, line = fj.cases_ready(state, memory)
        self.assertEqual([c['crime_id'] for c in fresh], [214, 208])
        self.assertIn('Ast Eribthol "Gorgedeeps" (named by Isdi Tumwistodi "Machinedive")', line)
        self.assertIn('Geb Engduledin (by own confession)', line)
        self.assertEqual(len(memory['cases']), 2)
        self.assertEqual(fj.cases_ready(state, memory), ([], ''))

class MilestoneTests(unittest.TestCase):
    def test_a_milestone_reached_stays_reached(self):
        # Owner, 2026-12-10 15:16: offices that open at a milestone remain after losses.
        from types import SimpleNamespace
        from fortress_rules import milestone_citizens
        import fortress_justice as fj
        c = SimpleNamespace(a={}, saga=SimpleNamespace(data={'peak_citizens': 162}))
        self.assertEqual(milestone_citizens(c, {'citizens': 62}), 162)
        state = {'hammerer_office': True, 'hammerer_free': True, 'murders': 3, 'chains': 99}
        self.assertTrue(fj.hammerer_ok({}, state, 62, True, peak=162))
        self.assertFalse(fj.hammerer_ok({}, state, 62, True, peak=62))


if __name__ == '__main__':
    unittest.main()


class AgentsNamedTest(unittest.TestCase):
    def test_names_from_report_words(self):
        details = ['In the midspring of 263, subject, as "the human the dancer Isdi Machinedive of The Sly Union", corrupted Ast Gorgedeeps in order to have an agent in Phantomstandard.',
                   'Subject revealed that in the midspring of 263, Ast Gorgedeeps plotted to steal The Queen of Dunes under the influence of subject.',
                   'In the early autumn of 227, an unidentified creature corrupted fellow believer subject in order to have someone.',
                   'In the late spring of 263, subject corrupted Udib Gateflashes in order to have an agent in Phantomstandard.',
                   'Subject revealed that in the early autumn of 250, an unidentified creature plotted to steal The Speechless Tresses.']
        self.assertEqual(fj.agents_named(details), ['Ast Gorgedeeps', 'Udib Gateflashes'])


class ConvictionTest(unittest.TestCase):
    def test_one_confessed_case_a_day(self):
        memory = {'cases': [
            {'crime_id': 4, 'named': [{'id': 1, 'name': 'Tulon', 'by': 'Gel', 'here': True}]},
            {'crime_id': 250, 'named': [{'id': 1, 'name': 'Tulon', 'by': 'confession', 'here': True}]},
            {'crime_id': 9, 'named': [{'id': 2, 'name': 'Gone', 'by': 'confession', 'here': False}]}]}
        self.assertEqual(fj.conviction_next(memory, 5000), (250, 1, 'Tulon'))
        memory['convicted_cases'] = [250]
        self.assertIsNone(fj.conviction_next(memory, 5000))
        memory['convicted_cases'] = []
        memory['convicted_at'] = 4500
        self.assertIsNone(fj.conviction_next(memory, 5000))
        self.assertEqual(fj.conviction_next(memory, 4500 + fj.DAY), (250, 1, 'Tulon'))
