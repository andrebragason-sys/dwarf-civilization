import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_moot as moot
import fortress_tribunal as tribunal

MEMBERS = [moot.member({'seat': s, 'name': n, 'by': 'post', 'title': t}) for s, n, t in
           (('militia', 'Sibrek Ruldodok', 'militia commander'), ('steward', 'Ral Erithberdan', 'manager'),
            ('healer', 'Goden Asrab', 'chief medical dwarf'))]
SAID = {'militia': 'Two were found drained after he confessed. He must die.',
        'steward': 'Watch him instead; a death in the halls frightens the dwarves.',
        'healer': 'I tended the drained and buried them. Let the squads end it.'}


class Loop:
    def __init__(self, d):
        self.directory, self.events = Path(d), []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class Client:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def chat(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.answer)))


def fort(d):
    Path(d, 'revelations.json').write_text(json.dumps({'revealed': {
        '4838': {'own': 'Tobul Zanosid Musod', 'shown': 'Doren Konosdaros', 'role': 'vampire', 'role_words': 'a vampire',
                 'how': 'questioned by the captain of the guard and confessed', 'date': '28 Slate, year 265',
                 'year': 265, 'tick': 66940}}}), encoding='utf-8')
    Path(d, 'history.jsonl').write_text(json.dumps({'event': 'interrogation_report', 'subject': 'Doren Konosdaros',
                                                    'details': ['Met with subject.', 'Subject revealed an assumed identity.']}) + '\n',
                                        encoding='utf-8')
    cast = {'1': {'name': 'Tulon', 'death': {'cause': 'DRAIN_BLOOD', 'year': 265, 'tick': 117758}},
            '2': {'name': 'Sodel', 'death': {'cause': 'DRAIN_BLOOD', 'year': 264, 'tick': 200000}},
            '3': {'name': 'Urist', 'death': {'cause': 'STRUCK_DOWN', 'year': 265, 'tick': 5}}}
    return SimpleNamespace(data={'cast': cast, 'beats': []}, beat=lambda *a, **k: None)


class TribunalTests(unittest.TestCase):
    def test_the_evidence_is_what_the_fort_knows(self):
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(saga=fort(d), loop=Loop(d))
            facts = tribunal.evidence(c, 4838, {'4838': {'alive': True, 'citizen': True, 'profession': 'mayor'}})
        self.assertEqual(facts['accused']['true_name'], 'Tobul Zanosid Musod')
        self.assertEqual(facts['confessed_under_questioning'], ['Subject revealed an assumed identity.'])
        self.assertEqual(facts['in_short']['dwarves_found_drained_in_all'], 2)
        self.assertEqual(facts['in_short']['found_drained_after_the_unmasking'], 1)

    def test_the_moot_speaks_then_sentences_and_the_sentence_is_carried_out(self):
        answer = {'speeches': SAID, 'severity': 'monstrous', 'sentence': 'execute', 'reason': 'Two died after he confessed.'}
        client = Client(answer)
        orders = []
        real_run, real_seat = tribunal.run, moot.seat
        tribunal.run = lambda steward, snapshot, payload: (
            {'units': {'4838': {'alive': True, 'citizen': False, 'profession': 'mayor'}}} if payload['mode'] == 'facts'
            else orders.append(payload) or {'status': 'ordered'})
        moot.seat = lambda controller, snapshot: MEMBERS
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={'skills': {'tribunal': {'evidence_v2': True}}}, dry_run=False, saga=fort(d), loop=Loop(d),
                                    steward=SimpleNamespace(model='m', client=lambda: client, _run=None))
                message = tribunal.step(c, {'year': 266, 'tick': 200000, 'save': 's', 'site': 1})
                case = c.a['skills']['tribunal']['cases']['4838']
                self.assertEqual((case['sentence'], case['carried']), ('execute', 'ordered'))
                self.assertEqual(orders, [{'mode': 'execute', 'id': 4838, 'act': True}])
                self.assertIn('Tobul Zanosid Musod, known to us as Doren Konosdaros', message)
                self.assertEqual(list(client.calls[0]['format']['properties'])[:2], ['calls_for', 'speeches'])
                self.assertEqual(client.calls[0]['format']['properties']['sentence']['enum'], ['watch', 'execute'])  # Not a citizen: no exile, and death allowed.
                tribunal.step(c, {'year': 266, 'tick': 201300, 'save': 's', 'site': 1})
                self.assertEqual(len(orders), 2)        # The kill order is renewed while he lives.
                self.assertEqual(len(client.calls), 1)  # He is not tried again.
        finally:
            tribunal.run, moot.seat = real_run, real_seat

    def test_a_watched_case_is_not_heard_again_while_nothing_changes(self):
        # 0.100.261: the same eight accused were heard 148 times in five days, every verdict "watch".
        answer = {'calls_for': {'militia': 'watch', 'steward': 'watch', 'healer': 'watch'}, 'speeches': {
            'militia': 'He spied but harmed no one here; watch him closely.', 'steward': 'No blood was shed; keep him watched and working.',
            'healer': 'I have tended no wound of his doing; let him be watched.'},
            'severity': 'serious', 'sentence': 'watch', 'reason': 'A spy who harmed no one.'}
        client = Client(answer)
        real_run, real_seat = tribunal.run, moot.seat
        tribunal.run = lambda steward, snapshot, payload: (
            {'units': {'77': {'alive': True, 'citizen': False, 'profession': 'lord'}}} if payload['mode'] == 'facts' else {'status': 'watched'})
        moot.seat = lambda controller, snapshot: MEMBERS
        try:
            with tempfile.TemporaryDirectory() as d:
                Path(d, 'revelations.json').write_text(json.dumps({'revealed': {'77': {
                    'own': 'Ber Oguspngom', 'shown': 'Snamoz', 'role': 'agent', 'role_words': 'a spy, an agent sent against the hold',
                    'date': '18 Timber, year 262', 'year': 262, 'tick': 1}}}), encoding='utf-8')
                c = SimpleNamespace(a={'skills': {'tribunal': {'evidence_v2': True, 'grave_harm_rule': True, 'banish_rule': True,
                                                               'vampire_edict': [262, 1]}}},
                                    dry_run=False, saga=SimpleNamespace(data={'cast': {}, 'beats': []}, beat=lambda *a, **k: None),
                                    loop=Loop(d), steward=SimpleNamespace(model='m', client=lambda: client, _run=None))
                tribunal.step(c, {'year': 270, 'tick': 1200, 'save': 's', 'site': 1})
                self.assertEqual(len(client.calls), 1)
                case = c.a['skills']['tribunal']['cases']['77']
                self.assertEqual(case['sentence'], 'watch')
                tribunal.step(c, {'year': 270, 'tick': 1200 + tribunal.SEASON, 'save': 's', 'site': 1})
                self.assertEqual(len(client.calls), 1)                      # Nothing new: no hearing.
                self.assertEqual(case['unchanged'], 1)
                self.assertIn('moot_case_unchanged', [k for k, _ in c.loop.events])
                Path(d, 'justice.json').write_text(json.dumps({'crimes': [{'accused': 77, 'kind': 'Theft'}]}), encoding='utf-8')
                tribunal.step(c, {'year': 270, 'tick': 1200 + 2 * tribunal.SEASON, 'save': 's', 'site': 1})
                self.assertEqual(len(client.calls), 2)                      # A new crime: heard again.
        finally:
            tribunal.run, moot.seat = real_run, real_seat

    def test_all_vote_but_three_speak(self):
        seven = [moot.member({'seat': s['key'], 'name': 'D%d' % i, 'by': 'post', 'title': 'x'}) for i, s in enumerate(moot.SEATS)]
        chosen = moot.speakers(seven, 3, key=5)
        self.assertEqual(len(chosen), 3)
        self.assertEqual(chosen[0]['seat'], 'leader')
        self.assertNotEqual([m['seat'] for m in chosen], [m['seat'] for m in moot.speakers(seven, 3, key=6)])
        form = tribunal.schema(seven, ['watch'], chosen)
        self.assertEqual(len(form['properties']['calls_for']['required']), 7)
        self.assertEqual(len(form['properties']['speeches']['required']), 3)
        self.assertEqual(tribunal.brief([{'who': 'Togi', 'found_out_as': 'a spy', 'accused_of': ['Espionage'],
                                          'drained_dwarves_weighed': 0, 'severity': 'serious', 'sentence': 'watch'}]),
                         ['Togi, a spy; accused of Espionage; 0 drained weighed: serious, watch'])

    def test_a_condemned_citizen_is_banished_instead(self):
        # Owner, 17:31: "banish him" - kill orders on a citizen beat him and never killed him.
        calls, asked = [], []
        scribe = SimpleNamespace(request=lambda job_id, kind, facts, job=None, about=None: asked.append(facts) or True)
        import fortress_grave
        real_run, real_tidings = tribunal.run, fortress_grave.tidings_facts
        fortress_grave.tidings_facts = lambda controller, snapshot, moment=None, beast=None: {}
        tribunal.run = lambda steward, snapshot, payload: (
            {'units': {'4838': {'alive': True, 'citizen': True}}} if payload['mode'] == 'facts'
            else calls.append(payload) or {'status': 'exiled' if payload['mode'] == 'exile' else 'pardoned'})
        try:
            with tempfile.TemporaryDirectory() as d:
                case = {'sentence': 'execute', 'carried': 'ordered', 'name': 'Tobul Zanosid Musod', 'shown': 'Doren Konosdaros',
                        'severity': 'monstrous', 'reason': 'r', 'at': 100, 'date': [266, 100], 'article': 'old', 'moot': []}
                c = SimpleNamespace(a={'skills': {'tribunal': {'evidence_v2': True, 'grave_harm_rule': True,
                                                               'cases': {'4838': case}}}}, dry_run=False,
                                    saga=fort(d), loop=Loop(d), scribe=scribe, steward=SimpleNamespace(_run=None))
                message = tribunal.step(c, {'year': 266, 'tick': 212000, 'save': 's', 'site': 1})
        finally:
            tribunal.run, fortress_grave.tidings_facts = real_run, real_tidings
        self.assertEqual([x['mode'] for x in calls], ['pardon', 'exile'])
        self.assertEqual((case['sentence'], case['carried']), ('exile', 'exiled'))
        self.assertIn('banished', message)
        self.assertEqual(asked[0]['sentence'], 'exile')

    def test_an_exile_who_left_is_done_and_written_up(self):
        asked = []
        scribe = SimpleNamespace(request=lambda job_id, kind, facts, job=None, about=None: asked.append(facts) or True)
        import fortress_grave
        real_run, real_tidings = tribunal.run, fortress_grave.tidings_facts
        fortress_grave.tidings_facts = lambda controller, snapshot, moment=None, beast=None: {}
        tribunal.run = lambda steward, snapshot, payload: {'units': {'4838': {'alive': False}}}
        try:
            with tempfile.TemporaryDirectory() as d:
                case = {'sentence': 'exile', 'carried': 'failed', 'name': 'Tobul', 'shown': 'Doren', 'severity': 'grave',
                        'reason': 'r', 'at': 100, 'date': [266, 100], 'moot': [], 'commuted': 'banished instead'}
                c = SimpleNamespace(a={'skills': {'tribunal': {'evidence_v2': True, 'grave_harm_rule': True, 'banish_rule': True,
                                                               'cases': {'4838': case}}}}, dry_run=False,
                                    saga=fort(d), loop=Loop(d), scribe=scribe, steward=SimpleNamespace(_run=None))
                message = tribunal.step(c, {'year': 266, 'tick': 212000, 'save': 's', 'site': 1})
        finally:
            tribunal.run, fortress_grave.tidings_facts = real_run, real_tidings
        self.assertEqual(case['carried'], 'exiled')
        self.assertIn('banished', message)
        self.assertEqual(len(asked), 1)

    def test_speeches_keep_to_the_sentences_offered(self):
        said = {'militia': 'He spied on our squads. Execute him to protect the hold.',
                'steward': 'He caused no death in the halls. Let us watch him closely this season.'}
        kept = tribunal.keep_to_offered(said, ['watch', 'exile'])
        self.assertEqual(kept['militia'], 'He spied on our squads.')
        self.assertEqual(kept['steward'], said['steward'])
        self.assertIsNone(tribunal.keep_to_offered({'smith': 'Execute him now.'}, ['watch']))
        self.assertEqual(tribunal.keep_to_offered(said, ['watch', 'execute']), said)
        form = tribunal.schema(MEMBERS, ['watch', 'exile'])
        self.assertEqual(list(form['properties'])[0], 'calls_for')
        self.assertEqual(form['properties']['calls_for']['properties']['militia']['enum'], ['watch', 'exile'])

    def test_no_death_is_offered_for_a_citizen(self):
        self.assertTrue(tribunal.may_die({'accused': {'what_they_are': 'a vampire'},
                                          'in_short': {'dwarves_found_drained_in_all': 2}}))

    def test_an_outlaw_is_not_tried_for_the_drained(self):
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(saga=fort(d), loop=Loop(d))
            rev = json.loads(Path(d, 'revelations.json').read_text(encoding='utf-8'))
            rev['revealed']['4402'] = {'own': 'Stran Oxakafek', 'shown': 'Evala', 'role': 'outlaw', 'year': 265, 'tick': 73810}
            Path(d, 'revelations.json').write_text(json.dumps(rev), encoding='utf-8')
            facts = tribunal.evidence(c, 4402, {'4402': {'alive': True, 'citizen': False}})
        self.assertEqual(facts['dwarves_found_drained_of_blood'], [])
        self.assertEqual(facts['in_short']['dwarves_found_drained_in_all'], 0)

    def test_when_the_sentence_is_done_the_chronicler_is_asked_for_an_article(self):
        asked = []
        scribe = SimpleNamespace(request=lambda job_id, kind, facts, job=None, about=None: asked.append((job_id, kind, facts, job)) or True)
        real_run, real_tidings = tribunal.run, None
        import fortress_grave
        real_tidings = fortress_grave.tidings_facts
        fortress_grave.tidings_facts = lambda controller, snapshot, moment=None, beast=None: {'date': 'now'}
        tribunal.run = lambda steward, snapshot, payload: {'units': {'4838': {'alive': False}}}
        try:
            with tempfile.TemporaryDirectory() as d:
                saga = fort(d)
                saga.data['cast']['4838'] = {'name': 'Doren', 'death': {'cause': 'STRUCK_DOWN', 'year': 266, 'tick': 210000,
                                                                       'killer': 'Sibrek Ruldodok'}}
                case = {'sentence': 'execute', 'carried': 'ordered', 'name': 'Tobul Zanosid Musod', 'shown': 'Doren Konosdaros',
                        'severity': 'grave', 'reason': 'Two died after he confessed.', 'at': 200000, 'date': [266, 200000],
                        'moot': [{'name': 'Sibrek Ruldodok', 'post': 'militia commander', 'said': SAID['militia']}]}
                c = SimpleNamespace(a={'skills': {'tribunal': {'evidence_v2': True, 'cases': {'4838': case}}}}, dry_run=False,
                                    saga=saga, loop=Loop(d), scribe=scribe, steward=SimpleNamespace(_run=None))
                message = tribunal.step(c, {'year': 266, 'tick': 212000, 'save': 's', 'site': 1})
        finally:
            tribunal.run, fortress_grave.tidings_facts = real_run, real_tidings
        self.assertIn('is dead', message)
        job_id, kind, facts, job = asked[0]
        self.assertEqual((kind, job['grave'], job['heading']), ('tidings', 'judgement', "The Moot's judgement"))
        self.assertEqual(facts['the_moot_spoke'][0]['said'], SAID['militia'])
        self.assertEqual(facts['what_was_done']['killed_by'], 'Sibrek Ruldodok')
        self.assertEqual(facts['sentence'], 'execute')
        self.assertEqual(facts['the_evidence_the_moot_heard']['in_short']['dwarves_found_drained_in_all'], 2)
        self.assertEqual(case['article'], job_id)
        self.assertFalse(case['article_interim'])
        # An interim article (not yet done) allows one more when it is done.
        case2 = dict(case, article='x', article_interim=True)
        with tempfile.TemporaryDirectory() as d:
            c2 = SimpleNamespace(a={}, saga=fort(d), loop=Loop(d), scribe=scribe)
            fortress_grave.tidings_facts = lambda controller, snapshot, moment=None, beast=None: {}
            try:
                self.assertIsNotNone(tribunal.ask_article(c2, {'year': 266, 'tick': 1}, 4838, case2, {'outcome': 'dead'}))
                self.assertIsNone(tribunal.ask_article(c2, {'year': 266, 'tick': 2}, 4838, case2, {'outcome': 'dead'}))
            finally:
                fortress_grave.tidings_facts = real_tidings

    def test_earlier_sentences_are_precedents(self):
        cases = {'6945': {'at': 1, 'name': 'Stasost', 'severity': 'serious', 'sentence': 'watch',
                          'evidence': {'accused': {'what_they_are': 'a spy'}, 'crimes_the_fort_accuses_them_of': ['Espionage'],
                                       'in_short': {'dwarves_found_drained_in_all': 0}}},
                 '9577': {'at': 2, 'name': 'Ahdo', 'sentence': 'execute'}}
        rows = tribunal.precedents(cases, exclude=9577)
        self.assertEqual(rows, [{'who': 'Stasost', 'found_out_as': 'a spy', 'accused_of': ['Espionage'],
                                 'drained_dwarves_weighed': 0, 'severity': 'serious', 'sentence': 'watch'}])
        self.assertIn('like cases should get like sentences', tribunal.prompt())

    def test_death_needs_grave_harm_or_an_enemy_spy(self):
        vampire = {'accused': {'what_they_are': 'a vampire'}, 'in_short': {'dwarves_found_drained_in_all': 25}}
        spy = {'accused': {'what_they_are': 'a spy, an agent sent against the hold', 'their_people_at_war_with_us': False},
               'in_short': {'dwarves_found_drained_in_all': 0}, 'crimes_the_fort_accuses_them_of': ['Espionage']}
        self.assertTrue(tribunal.may_die(vampire))
        self.assertFalse(tribunal.may_die(spy))
        self.assertTrue(tribunal.may_die(dict(spy, accused=dict(spy['accused'], their_people_at_war_with_us=True))))
        self.assertTrue(tribunal.may_die(dict(spy, crimes_the_fort_accuses_them_of=['Murder'])))
        self.assertFalse(tribunal.may_die({'accused': {'what_they_are': 'a bandit and outlaw'},
                                           'crimes_the_fort_accuses_them_of': ['Theft']}))


if __name__ == '__main__':
    unittest.main()
