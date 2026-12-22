import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.204: petitions decided by the owner's rules, then the council (local model), then a fallback; a yearly tally."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_petitions as fp

GUILD = {'id': 1, 'kind': 'Location', 'location': 'GUILDHALL', 'guild': 'MINER', 'our_dwarves_in_trade': 40, 'hall_stands': False}
BARD = {'id': 2, 'kind': 'Residency', 'reason': 'entertain_people', 'name': 'Ases Kelashcir', 'race': 'HUMAN'}
DWARF = {'id': 3, 'kind': 'Residency', 'reason': 'seek_refuge', 'name': 'Urist McDwarf', 'race': 'dwarf'}
AGENT = {'id': 4, 'kind': 'Residency', 'reason': 'study', 'name': 'Domas Galleysoldier', 'race': 'HUMAN'}


def controller(skills):
    loop = SimpleNamespace(directory=Path(tempfile.mkdtemp()), events=[], save=lambda: None)
    loop.event = lambda k, **d: loop.events.append((k, d))
    return SimpleNamespace(a={'skills': skills}, dry_run=False, loop=loop, steward=None)


def skills(room=1, threat=False):
    return {'institutions': {'visitor_room': room}, 'justice': {'citizens': 160, 'agents': ['Domas Galleysoldier']},
            'defence': {'status': 'under_threat' if threat else 'ready'}}


class PetitionTests(unittest.TestCase):
    def run_step(self, c, petitions, answers=None, gone=None, tick=2500):
        result = {'petitions': petitions, 'gone': gone or {}, 'ui_open': False}
        with mock.patch.object(fp, 'run', return_value=result), mock.patch.object(fp, 'idle', return_value=False), \
                mock.patch.object(fp, 'ask', return_value=answers or {}):
            return fp.step(c, {'year': 270, 'tick': tick, 'save': 's', 'site': 1})

    def test_rules_council_and_fallback(self):
        c = controller(skills())
        msg = self.run_step(c, [GUILD, BARD, DWARF, AGENT], answers={2: ('deny', 'the tavern is full', 'broker')})
        d = c.a['skills']['petitions']['decided']
        self.assertEqual((d['3']['answer'], d['3']['by']), ('accept', 'rule'))      # Dwarves always welcome.
        self.assertEqual((d['4']['answer'], d['4']['by']), ('deny', 'rule'))        # A known agent.
        self.assertEqual((d['2']['answer'], d['2']['by']), ('deny', 'council'))     # The council's answer.
        self.assertEqual((d['1']['answer'], d['1']['by']), ('accept', 'fallback'))  # No answer: 40 miners, a hall.
        self.assertIn('MINER', c.a['skills']['petitions']['guilds'])
        self.assertIn('said the broker', msg)

    def test_share_is_a_hard_limit(self):
        c = controller(skills(room=0))
        self.run_step(c, [BARD], answers={2: ('accept', 'we love songs', 'mayor')})
        self.assertEqual(c.a['skills']['petitions']['decided']['2']['answer'], 'deny')

    def test_threat_keeps_newcomers_out(self):
        c = controller(skills(threat=True))
        self.run_step(c, [DWARF])
        self.assertEqual(c.a['skills']['petitions']['decided']['3']['reason'], 'no newcomers while enemies are in sight')

    def test_tally_and_file(self):
        c = controller(skills())
        self.run_step(c, [GUILD])
        self.run_step(c, [], gone={'1': 'accepted'}, tick=4000)
        years = json.loads((c.loop.directory / 'petitions.json').read_text(encoding='utf-8'))['years']
        self.assertEqual(years['270']['asked'], 1)
        self.assertEqual(years['270']['by_kind']['guildhall']['owner'], 1)  # Answered in the game before the screen work.
        self.assertTrue(any(k == 'petition_ended' for k, _ in c.loop.events))

    def test_lua_reads_what_the_council_needs(self):
        for word in ('our_dwarves_in_trade', 'our_worshippers', 'hall_stands', 'petition_not_accepted', 'watch'):
            self.assertIn(word, fp.SOURCE)


    def test_answers_go_to_the_game_screen(self):
        c = controller(skills())
        seen = []
        with mock.patch.object(fp, 'answer', side_effect=lambda st, snap, todo: seen.append(sorted(todo)) or {'started': True}):
            self.run_step(c, [GUILD, BARD, DWARF, AGENT], answers={2: ('deny', 'Broker: the tavern is full', '')})
        self.assertEqual(seen, [[('1', 'accept'), ('2', 'deny'), ('3', 'accept'), ('4', 'deny')]])
        d = c.a['skills']['petitions']['decided']
        self.assertTrue(all(r['answered_by_ui'] and r['ui_tries'] == 1 for r in d.values()))
        self.assertEqual(d['2']['what_kind'], 'residency:' + BARD['reason'])   # what was asked, not the council's words
        # Ended after our click: counted as the answer we gave.
        with mock.patch.object(fp, 'answer', return_value={'started': True}):
            self.run_step(c, [], gone={'2': 'not_accepted', '3': 'accepted'}, tick=4000)
        self.assertEqual((d['2']['ended'], d['3']['ended']), ('denied', 'accepted'))

    def test_the_officer_is_read_from_a_named_reply(self):
        reply = mock.MagicMock()
        reply.message.content = json.dumps({'answers': [{'id': 2, 'answer': 'deny', 'reason': 'Militia commander: no room'}]})
        steward = mock.MagicMock()
        steward.client.return_value.chat.return_value = reply
        c = controller(skills())
        c.steward = steward
        got = fp.ask(c, [BARD], {})
        self.assertEqual(got[2][2], 'militia commander')


    def test_owed_guilds_are_given_finished_halls_and_keep_them(self):
        c = controller(skills())
        c.steward = mock.MagicMock()
        c.steward._run.return_value = 'GUILDHALLS_RESULT:{"halls": []}'
        memory = {}
        rooms = {'dcivic_guild1': (1, 1, 129, 9, 9), 'dcivic_guild2': (11, 1, 129, 9, 9), 'dguilds_masons_hall': (5, 5, 128, 9, 9)}
        with mock.patch.object(fp, 'hall_candidates', return_value=rooms):
            new = fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['MINER', 'RANGER'])
            self.assertEqual(new, [('MINER', 'dcivic_guild1'), ('RANGER', 'dcivic_guild2')])
            # Once a hall stands the guild is no longer owed, but keeps its hall; a new guild takes the next one.
            new = fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['FARMER'])
        self.assertEqual(new, [('FARMER', 'dguilds_masons_hall')])
        self.assertEqual(memory['hall_rooms'], {'dcivic_guild1': 'MINER', 'dcivic_guild2': 'RANGER', 'dguilds_masons_hall': 'FARMER'})
        sent = c.steward._run.call_args[0][1]
        self.assertIn(''.join('\\%03d' % ord(ch) for ch in 'FARMER'), sent)   # sent escaped for Lua


    def test_a_hall_already_located_is_not_offered(self):
        c = controller(skills())
        c.steward = mock.MagicMock()
        c.steward._run.return_value = 'GUILDHALLS_RESULT:{"halls": []}'
        rooms = {'dcivic_guild1': (1, 1, 129, 9, 9), 'dcivic_guild2': (11, 1, 129, 9, 9)}
        with mock.patch.object(fp, 'hall_candidates', return_value=rooms):
            new = fp.keep_guildhalls(c, {'save': 's', 'site': 1}, {}, ['MASON'], located=['1,1,129'])
        self.assertEqual(new, [('MASON', 'dcivic_guild2')])


    def test_a_petition_judged_without_members_is_judged_again(self):
        c = controller(skills())
        temple = {'id': 9, 'kind': 'Location', 'location': 'TEMPLE', 'god': 'Vicu', 'our_worshippers': 0}
        self.run_step(c, [temple], answers={9: ('deny', 'Priest: too few', 'priest')})
        d = c.a['skills']['petitions']['decided']
        self.assertEqual(d['9']['answer'], 'deny')
        counted = dict(temple, our_worshippers=74, members=74, asked_by='The Doctrine of Swamps')
        self.run_step(c, [counted], answers={9: ('accept', 'Priest: 74 of ours pray there', 'priest')}, tick=4000)
        self.assertEqual((d['9']['answer'], d['9']['members']), ('accept', 74))


    def test_a_guild_with_no_free_hall_waits_for_the_civic_floor(self):
        import fortress_civic
        c = controller(skills())
        c.steward = mock.MagicMock()
        c.steward._run.return_value = 'GUILDHALLS_RESULT:{"halls": []}'
        memory = {'hall_rooms': {'dcivic_guild1': 'MINER'}, 'guilds': ['FARMER', 'RANGER', 'STONEWORKER']}
        with mock.patch.object(fp, 'hall_candidates', return_value={'dcivic_guild1': (1, 1, 129, 9, 9)}):
            new = fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['STONEWORKER', 'TEMPLE:1:9'])
        self.assertEqual(new, [])
        self.assertEqual(memory['civic_guilds'], ['STONEWORKER'])
        self.assertEqual(fortress_civic.guilds({'petitions': memory}), ['STONEWORKER'])


    def test_a_granted_temple_with_no_hall_takes_a_temple_to_no_god(self):
        c = controller(skills())
        c.steward = mock.MagicMock()
        c.steward._run.return_value = 'GUILDHALLS_RESULT:{"halls": [], "dedicated": []}'
        memory = {}
        with mock.patch.object(fp, 'hall_candidates', return_value={}):
            new = fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['TEMPLE:1:1645'], open_temples=[9, 12])
        self.assertEqual(new, [('TEMPLE:1:1645', 'temple location 9')])
        self.assertEqual(memory['temples_dedicated'], {'TEMPLE:1:1645': 9})
        sent = c.steward._run.call_args[0][1]
        self.assertIn(''.join('\\%03d' % ord(ch) for ch in 'dedicate'), sent)


    def test_a_fort_without_a_city_keeps_its_promises(self):
        """0.100.412: Hallcages' cavern lies straight under it: no city, no civic floor, and the farmers' hall was promised."""
        import fortress_quarter as fq
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}})
        self.assertTrue(q.give('deep_hall', lambda k: ('A', 't', 'L')) and q.give('granted1', lambda k: ('A', 't', 'L')))
        rooms = {'quarter_mode': True, 'quarter_top': 44, 'quarter': q.m,
                 'rooms': {'deep_hall': {'status': 'done'}, 'mine1': {'status': 'breached'}}}
        s = {'rooms': rooms, 'quarry': {'plan': {'start': {'x': 112, 'y': 119, 'z': 46}, 'quarry_z': 44}}}
        c = controller(s)
        c.steward = mock.MagicMock()
        c.steward._run.return_value = 'GUILDHALLS_RESULT:{"halls": []}'
        memory = s['petitions'] = {}
        self.assertEqual(fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['FARMER']), [])
        self.assertEqual((memory['promised'], memory['civic_guilds']), (['FARMER'], []))
        rooms['rooms']['granted1'] = {'status': 'done'}
        self.assertEqual(fp.keep_guildhalls(c, {'save': 's', 'site': 1}, memory, ['FARMER']), [('FARMER', 'granted1')])
        x, y, z, w, h = fp.hall_candidates(s)['granted1']
        self.assertGreaterEqual(w * h, 20)
        recs = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)['granted1']
        kinds = [f['type'] for f in recs['furniture']]
        self.assertTrue(kinds.count('Table') >= 2 and 'Chair' in kinds and 'Door' in kinds)
        places = [(f['x'], f['y']) for f in recs['furniture']]
        self.assertEqual(len(places), len(set(places)))


if __name__ == '__main__':
    unittest.main()
