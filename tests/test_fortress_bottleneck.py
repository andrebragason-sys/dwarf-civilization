import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.393: the harness finds for itself what holds the fort back, and learns what helped."""
import unittest
from unittest.mock import MagicMock
from types import SimpleNamespace
from unittest.mock import patch

import fortress_bottleneck as fb
import fortress_workaround as fw

DAY = 1200


def seen(**more):
    return dict({'adults': 14, 'idle': 3, 'miners': 3, 'mining': 3, 'picks': 3, 'spare_picks': 0, 'marked': 900, 'shops': {}}, **more)


class Fort:
    """A fort that digs `pace` tiles a day."""
    def __init__(self, skills=None):
        self.events, self.now, self.marked = [], 0, 3000
        self.c = SimpleNamespace(a={'skills': skills or {}}, steward=None, dry_run=True,
                                 loop=SimpleNamespace(event=lambda k, **d: self.events.append((k, d)), save=lambda: None))

    def days(self, n, pace, every=0.25, **more):
        got = {}
        for _ in range(int(n / every)):
            self.now += int(DAY * every)
            self.marked -= pace * every
            with patch('fortress_bottleneck.look', return_value=seen(marked=self.marked, **more)):
                got = fb.troubles(self.c, {}, self.now)
        return got


class Bottleneck(unittest.TestCase):
    def setUp(self):
        # What the forts of this computer have learned must not decide a test.
        p = patch('fortress_workaround.learned', return_value={})
        p.start()
        self.addCleanup(p.stop)

    def test_too_few_picks_is_found_without_anyone_telling_it(self):
        fort = Fort()
        self.assertEqual(fort.days(3, 40), {})                     # not before a week has been seen
        got = fort.days(4, 40)
        self.assertEqual(list(got), [('digging_slow', 'fort')])
        facts = got[('digging_slow', 'fort')]
        self.assertEqual(facts['picks'], 3)
        self.assertAlmostEqual(facts['tiles_a_day'], 40, delta=3)
        self.assertGreater(facts['days_of_digging_ahead'], 28)

    def test_a_fast_game_is_read_too(self):
        """At Hallcages four days pass between two looks."""
        fort = Fort()
        got = fort.days(28, 30, every=4)
        self.assertEqual(list(got), [('digging_slow', 'fort')])

    def test_only_what_is_possible_is_offered(self):
        fort = Fort()
        offers = lambda facts: [w[0] for w in fw.PLAYBOOK['digging_slow'] if fb.FITS[('digging_slow', w[0])](fort.c, 'fort', facts)]
        self.assertEqual(offers({'spare_picks': 0}), ['metal_first', 'buy_picks'])
        self.assertEqual(offers({'spare_picks': 0, 'forges': 1, 'smelters': 1, 'iron_ore': 9}), ['forge_picks', 'buy_picks'])
        self.assertEqual(offers({'spare_picks': 2})[0], 'more_miners')
        fb.buy_picks(fort.c, 'fort')
        self.assertNotIn('buy_picks', offers({}))

    def test_a_remedy_is_judged_by_the_pace_and_rests(self):
        fort = Fort()
        fort.days(8, 40)
        self.assertEqual(fort.c.a['skills']['bottleneck']['current']['kind'], 'digging_slow')
        fort.marked = 9000
        fort.days(8, 80)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])
        self.assertEqual(fort.days(3, 80), {})                     # rests a month, whatever the backlog

    def test_a_quiet_week_credits_nobody(self):
        fort = Fort({'workaround': {'open': {'digging_slow:fort': {'way': 'forge_picks'}}}})
        fort.days(8, 40)
        fort.marked = 0
        fort.days(16, 0, mining=0)
        kinds = [k for k, _ in fort.events]
        self.assertIn('bottleneck_gone', kinds)
        self.assertNotIn('bottleneck_eased', kinds)
        self.assertEqual(fort.c.a['skills']['workaround']['open'], {})

    def test_a_crowded_workshop_and_idle_hands(self):
        fort = Fort()
        got = fort.days(7, 400, idle=4, shops={'Masons': {'built': 1, 'busy': 1, 'queued': 9}})
        self.assertEqual(list(got)[0], ('shop_full', 'Masons'))
        self.assertIn('works', fb.shop_sooner(fort.c, 'Masons'))
        self.assertEqual(fort.c.a['skills']['rooms']['asked_rooms'], ['works'])
        fort = Fort()
        self.assertEqual(list(fort.days(7, 400, idle=9)), [('idle_hands', 'fort')])

    def test_miners_drawn_to_other_work(self):
        """Hallcages, 285: 257 tiles marked, and all three miners smoothed floors."""
        fort = Fort()
        got = fort.days(7, 5, mining=0, miners_at={'SmoothFloor': 2, 'CustomReaction': 1})
        (kind, subject), facts = next(iter(got.items()))
        self.assertEqual((kind, facts['what_they_do_instead'][0]), ('miners_elsewhere', 'SmoothFloor'))
        self.assertTrue(fb.FITS[(kind, 'smooth_later')](fort.c, subject, facts))
        fb.smooth_later(fort.c, subject)
        self.assertFalse(fb.FITS[(kind, 'smooth_later')](fort.c, subject, facts))
        self.assertTrue(fort.c.a['skills']['rooms']['smooth_later'])

    def test_a_material_that_keeps_running_out_and_why(self):
        """Hallcages, 285: a hundred jobs called off for want of stone, and 223 of 261 boulders marked for the dump."""
        fort = Fort()
        why = {'stone': {'all': 261, 'free': 3, 'marked_for_dump': 223, 'forbidden': 22, 'in_use': 13, 'reserved': 0}}
        got = fort.days(7, 400, needs={'stone': 2}, why=why)
        self.assertEqual(list(got), [('material_short', 'stone')])
        facts = got[('material_short', 'stone')]
        self.assertEqual(facts['in_store']['marked_for_dump'], 223)
        offers = [w[0] for w in fw.PLAYBOOK['material_short'] if fb.FITS[('material_short', w[0])](fort.c, 'stone', facts)]
        self.assertEqual(offers, ['undump', 'ask_less', 'buy'])
        fw.encounter(fort.c, 'material_short', 'stone', facts, fort.now)
        self.assertEqual(fort.c.a['skills']['stonestore']['levers'], {'keep_loose': 160})
        self.assertEqual(fort.days(3, 400), {})                    # no more jobs called off: it worked
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])

    def test_a_material_left_alone_for_a_while(self):
        fort = Fort()
        fort.c.snapshot = {'year': 285, 'tick': 1000}
        fb.ask_less(fort.c, 'iron')
        self.assertEqual(fb.resting(fort.c, {'year': 285, 'tick': 1000 + 13 * DAY}), {'BAR': True})
        self.assertEqual(fb.resting(fort.c, {'year': 285, 'tick': 1000 + 15 * DAY}), {})

    def test_a_remedy_is_judged_by_what_came_after_it(self):
        """0.100.395: the miners went back to their rock, and an average with the old looks in it called that a failure."""
        fort = Fort()
        got = fort.days(24, 5, every=4, mining=1, miners_at={'SmoothFloor': 2})
        self.assertEqual(list(got), [('miners_elsewhere', 'fort')])
        fw.encounter(fort.c, 'miners_elsewhere', 'fort', got[('miners_elsewhere', 'fort')], fort.now)
        fort.days(12, 5, every=4, mining=3)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])

    def test_smoothing_is_the_stonecutters_work(self):
        """0.100.401: kept from engraving and gathering, Hallcages' miners went on smoothing."""
        source = (fb.ROOT / 'lua' / 'miners.lua').read_text(encoding='utf-8')
        for labor in ('ENGRAVER', 'STONECUTTER', 'HERBALIST'):
            self.assertIn('d.allowed_labors.' + labor, source)

    def test_nobody_comes_any_more(self):
        """0.100.402: Hallcages stood at fourteen dwarves for a year, having sent 288 worth of goods out."""
        fort = Fort()
        fort.days(40, 400, every=4, wealth={'made': 311000, 'exported': 288, 'imported': 5544})
        got = {}
        for _ in range(60):
            got = fort.days(4, 400, every=4, wealth={'made': 311000, 'exported': 288, 'imported': 5544}) or got
        self.assertEqual(list(got), [('no_newcomers', 'fort')])
        self.assertEqual(got[('no_newcomers', 'fort')]['wealth_sent_out'], 288)
        said = fw.encounter(fort.c, 'no_newcomers', 'fort', got[('no_newcomers', 'fort')], fort.now)
        self.assertIn('depot', said)
        self.assertEqual(fort.c.a['skills']['trade'], {'export_mark': 60, 'generous': True})
        fort.days(12, 400, every=4, adults=21)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])

    def test_a_hall_the_dwarves_miss(self):
        """0.100.403: thirteen of fourteen dwarves longed to pray, and the temple waited for a tavern that waited for a fifteenth."""
        skills = {'moods': {'last': {'citizens': 14, 'needs': [['PrayOrMeditate', 13], ['MakeMerry', 12]]}},
                  'rooms': {'rooms': {'deep_hall': {'status': 'done'}}, 'dig_backlog': 0}}
        fort = Fort(skills)
        self.assertEqual(list(fort.days(7, 400)), [('hall_missed', 'temple')])
        fb.hall_sooner(fort.c, 'temple')
        self.assertEqual(skills['rooms']['asked_rooms'], ['temple'])
        fort.days(3, 400)
        skills['rooms']['rooms']['temple'] = {'status': 'digging'}
        fort.days(2, 400)
        self.assertEqual(skills['bottleneck']['current']['subject'], 'temple')     # begun is not done
        skills['rooms']['rooms']['temple'] = {'status': 'done'}
        got = fort.days(1, 400)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])
        self.assertEqual(list(got), [('hall_missed', 'tavern')])                   # and then the next

    def test_the_buttons_at_the_edge_of_the_screen(self):
        """0.100.403: for years no envoy was heard, for the button that said DIPLOMACY was never read."""
        import fortress_screenalerts as sa
        fort = Fort({'trade': {'liaison_looked': 99}})
        shown = {'focus': 'dwarfmode/Default', 'buttons': ['ALERT', 'DIPLOMACY', 'TITLES'], 'alerts': []}
        with patch('fortress_screenalerts.look', return_value=shown):
            said = sa.step(fort.c, {}, 0)
            self.assertIn('TITLES', said)
            self.assertNotIn('DIPLOMACY', said)
            self.assertNotIn('liaison_looked', fort.c.a['skills']['trade'])         # the liaison service looks at once
            self.assertIsNone(sa.step(fort.c, {}, DAY))
            self.assertIn('DIPLOMACY', sa.step(fort.c, {}, 3 * DAY))                # still there: something is wrong
            self.assertIsNone(sa.step(fort.c, {}, 4 * DAY))

    def test_small_matters_do_not_hold_up_great_ones(self):
        """0.100.404: food for the next caravan kept the one cook from being chosen for two months."""
        fort = Fort({'moods': {'last': {'citizens': 14, 'needs': [['EatGoodMeal', 14]]}}})
        why = {'cooking goods': {'all': 0, 'free': 0}}
        got = fort.days(9, 400, needs={'cooking goods': 2}, why=why, shops={'Kitchen': {'built': 1, 'busy': 0, 'queued': 0}})
        self.assertEqual(set(got), {('need_unmet', 'EatGoodMeal'), ('material_short', 'cooking goods')})
        self.assertEqual([k for k, _ in fort.events].count('bottleneck_found'), 2)
        fb.buy(fort.c, 'cooking goods')
        self.assertIn('food', fort.c.a['skills']['trade']['raised'])

    def test_a_way_that_waits_for_a_caravan_stands_beside_the_next(self):
        fort = Fort({'moods': {'last': {'citizens': 14, 'needs': [['EatGoodMeal', 14]]}}, 'food': {}})
        shops = {'Kitchen': {'built': 1, 'busy': 0, 'queued': 0}}
        key = ('need_unmet', 'EatGoodMeal')
        facts = fort.days(7, 400, shops=shops)[key]
        noted = []
        with patch('fortress_workaround.choose', side_effect=[('fine_food', 'x'), ('one_cook', 'y')]), \
                patch('fortress_workaround.note', side_effect=lambda *a: noted.append(a)):
            fw.encounter(fort.c, *key, facts, fort.now)
            for _ in range(12):
                fort.now += DAY
                fw.encounter(fort.c, *key, facts, fort.now)
        self.assertTrue(fort.c.a['skills']['food'].get('chosen_cooks'))
        self.assertIn('food', fort.c.a['skills']['trade']['raised'])
        self.assertEqual(noted, [])                                # nothing is written down against the one that waits

    def test_a_letter_under_the_mouse_is_no_new_button(self):
        """0.100.407: the pointer lay on ALERT, and the owner was told of an unknown button that said AL RT."""
        import fortress_screenalerts as sa
        self.assertEqual([sa.button(n) for n in ('AL RT', 'LE', 'DIPLO ACY', 'TITLES', 'ALARM')], ['ALERT', 'ALERT', 'DIPLOMACY', 'TITLES', 'ALARM'])
        fort = Fort({'screenalerts': {'told': ['AL RT'], 'standing': {}}})
        with patch('fortress_screenalerts.look', return_value={'focus': 'dwarfmode/Default', 'buttons': ['AL RT'], 'alerts': []}):
            self.assertIsNone(sa.step(fort.c, {}, 0))
        self.assertEqual(fort.c.a['skills']['screenalerts']['told'], [])

    def test_what_cannot_be_helped_gives_up_its_place(self):
        fort = Fort({'moods': {'last': {'citizens': 14, 'needs': [['EatGoodMeal', 14]]}}})
        key = ('need_unmet', 'EatGoodMeal')
        self.assertIn(key, fort.days(7, 400))
        fort.c.a['skills']['workaround'] = {'open': {'%s:%s' % key: {'at': fort.now, 'exhausted_at': fort.now, 'tried': ['x']}}}
        with patch('fortress_bottleneck.new_way', return_value=False):
            self.assertEqual(fort.days(1, 400), {})
        self.assertIn('bottleneck_parked', [k for k, _ in fort.events])
        fort.c.a['skills']['workaround']['open'].clear()
        with patch('fortress_bottleneck.new_way', return_value=False):
            self.assertEqual(fort.days(60, 400), {})
        self.assertIn(key, fort.days(25, 400))                     # a season later it is looked at again

    def test_a_fort_with_nothing_to_do_begins_something(self):
        """0.100.407: every room was done, the miners sat idle, and nobody asked what else a fort might want."""
        import fortress_rooms as fr
        records = {'deep_hall': {'status': 'done'}, 'homes3': {'status': 'done'}}
        fort = Fort({'rooms': {'rooms': records, 'dig_backlog': 0, 'quarter_mode': True}})
        open_ = fort.c.a['skills'].setdefault('workaround', {}).setdefault('open', {})
        open_['build_idle:fort'] = {'kind': 'build_idle', 'subject': 'fort', 'since': 0, 'tried': ['more_crews'], 'way': None, 'at': 0, 'exhausted_at': 5}
        self.assertIn('begins', fw.encounter(fort.c, 'build_idle', 'fort', {}, 10))        # a new way is not kept waiting a season
        self.assertEqual(fort.c.a['skills']['rooms']['asked_rooms'], ['library'])
        fw.resolve(fort.c, 'build_idle', 'fort', 1000)
        records['library'] = {'status': 'done'}
        with patch('fortress_workaround.note') as noted:
            self.assertIn('statue garden', fw.encounter(fort.c, 'build_idle', 'fort', {}, 1500))   # dug in a day: no failure, and the next
        noted.assert_called_once_with('build_idle', 'next_room', True)
        self.assertNotIn('homes3', [n for n, _ in fb.ambitions(fort.c)])
        self.assertIn('homes4', [n for n, _ in fb.ambitions(fort.c)])
        fort.c.a['skills']['moods'] = {'last': {'citizens': 14}}
        with patch('fortress_rooms.bedrooms_coming', return_value=34):
            self.assertNotIn('homes4', [n for n, _ in fb.ambitions(fort.c)])                # beds enough for twice as many
        self.assertTrue(all(n in fr.ORDER for n, _ in fb.AMBITIONS))
        self.assertFalse(fb.FITS[('build_idle', 'more_miners')](fort.c, 'fort', {}))       # no more miners where nothing is to be dug
        fort.c.a['skills']['rooms'].update(wanted=['deep_hall', 'crafts'])
        self.assertEqual(fb.ambitions(fort.c), [])
        self.assertTrue(fb.FITS[('build_idle', 'more_miners')](fort.c, 'fort', {}))

    def test_a_fort_at_rest_is_no_trouble(self):
        """0.100.444: with nothing to dig and no way that fits, nobody is asked for a remedy."""
        fort = Fort({'rooms': {'rooms': {'mine1': {'status': 'breached'}}, 'wanted': []}})
        self.assertIsNone(fw.encounter(fort.c, 'build_idle', 'fort', {}, 10))
        self.assertNotIn('workaround_exhausted', [str(c.args[0]) for c in getattr(fort.c.loop.event, 'call_args_list', [])])
        self.assertIsNone(fw.encounter(fort.c, 'build_idle', 'fort', {}, 20))

    def test_those_who_long_to_drill(self):
        """0.100.408: eleven of fourteen longed for it, and a volunteers' squad came only with the fortieth dwarf."""
        import fortress_skills as fs
        skills = {'moods': {'last': {'citizens': 14, 'needs': [['MartialTraining', 11]]}}, 'defence': {'squad': {'members': 2}},
                  'rooms': {'rooms': {'barracks_hall': {'status': 'done'}}}}
        fort = Fort(skills)
        key = ('need_unmet', 'MartialTraining')
        facts = fort.days(7, 400)[key]
        self.assertEqual(facts['soldiers'], 2)
        self.assertFalse(fb.FITS[('need_unmet', 'drill_squad')](fort.c, key[1], dict(facts, dwarves_idle_percent=5)))
        fw.encounter(fort.c, *key, facts, fort.now)
        self.assertEqual(fs.volunteers_wanted(skills['defence'], 14), 1)
        self.assertEqual(fs.volunteers_wanted(skills['defence'], 162), 4)

    def test_a_cook_learns_by_cooking(self):
        """0.100.408: with 618 poor meals in store nothing more was cooked, so the chosen cook never learned."""
        import fortress_skills as fs
        skills = {'food': {'chosen_cooks': True}, 'bottleneck': {'cooks': {'good': 0, 'meals': 618, 'raw': 30}}}
        self.assertEqual(fs.cooking_lesson(skills, 14), 3)
        skills['bottleneck']['cooks'].update(raw=5)
        self.assertEqual(fs.cooking_lesson(skills, 14), 0)          # the raw food is for eating
        skills['bottleneck']['cooks'].update(raw=30, good=60)
        self.assertEqual(fs.cooking_lesson(skills, 14), 0)          # enough good ones
        skills['food'] = {}
        self.assertEqual(fs.cooking_lesson(skills, 14), 0)

    def test_newcomers_are_no_remedy(self):
        """0.100.411: twenty-one dwarves arrived who longed for nothing yet, and one cook was praised for good meals."""
        moods = {'last': {'citizens': 14, 'needs': [['EatGoodMeal', 14]]}}
        fort = Fort({'moods': moods})
        fort.days(7, 400)
        moods['last'] = {'citizens': 35, 'needs': [['EatGoodMeal', 14]]}
        fort.days(4, 400)
        self.assertNotIn('bottleneck_eased', [k for k, _ in fort.events])
        moods['last'] = {'citizens': 35, 'needs': [['EatGoodMeal', 9]]}
        fort.days(4, 400)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])

    def test_the_kitchen_is_fed(self):
        """0.100.411: a larder of dull meals counted as food enough, and the cook had nothing to put in the pot."""
        import fortress_forage as ff
        skills = {'forage': {'edible_shrubs': 262}, 'bottleneck': {'cooks': {'raw': 2}}, 'food': {}, 'trade': {'raised': {'food': {}}}}
        fort = Fort(skills)
        self.assertEqual(ff.fresh(skills, 35), 0)
        fw.encounter(fort.c, 'material_short', 'cooking goods', {'in_store': {'free': 2}}, 10)
        self.assertEqual(ff.fresh(skills, 35), 17)
        skills['bottleneck']['cooks']['raw'] = 40
        self.assertEqual(ff.fresh(skills, 35), 0)
        skills['food'], skills['bottleneck']['cooks']['raw'] = {'chosen_cooks': True}, 0
        self.assertEqual(ff.fresh(skills, 35), 17)                  # nobody complains, for nothing was ordered: gathered all the same
        memory = {'spent': {'material_short:cooking goods': []}}
        self.assertTrue(fb.new_way(fort.c, memory, 'material_short', 'cooking goods', {}))       # given up on, but there is a new way
        self.assertFalse(fb.new_way(fort.c, {'spent': {'material_short:cooking goods': ['gather_fresh']}}, 'material_short', 'cooking goods', {}))
        self.assertFalse(fb.new_way(fort.c, {}, 'material_short', 'cooking goods', {}))

    def test_what_the_dwarves_complain_of(self):
        """0.100.415: twenty-two of 44 drank without a cup and the tavern had not one chair; nobody read the complaints."""
        moods = {'last': {'citizens': 44, 'needs': [], 'bad_thoughts': [['CrowdedTables', 9], ['Itching', 30]]}}
        fort = Fort({'moods': moods, 'rooms': {'rooms': {}}})
        got = fort.days(7, 400)
        self.assertEqual(list(got), [('complaint', 'CrowdedTables')])
        self.assertIn('dining hall', fw.encounter(fort.c, 'complaint', 'CrowdedTables', got[('complaint', 'CrowdedTables')], fort.now))
        self.assertEqual(fort.c.a['skills']['rooms']['asked_rooms'], ['mess1'])
        fb.unanswered(fort.c); fb.unanswered(fort.c)
        self.assertEqual([d['thought'] for k, d in fort.events if k == 'complaint_unanswered'], ['Itching'])
        moods['last']['bad_thoughts'] = [['CrowdedTables', 4]]
        fort.days(4, 400)
        self.assertNotIn('bottleneck_eased', [k for k, _ in fort.events])       # the hall does not stand yet
        fort.c.a['skills']['rooms']['rooms']['mess1'] = {'status': 'done'}
        fort.days(2, 400)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])
        fb.more_cups(fort.c, 'DrinkWithoutCup')
        self.assertEqual(fort.c.a['skills']['stocks']['demand']['goblet']['n'], 44)

    def test_a_chair_at_every_table(self):
        import fortress_quarter as fq
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}})
        for name in ('deep_hall', 'tavern', 'hall2', 'mess1'):
            self.assertTrue(q.give(name, lambda k: ('A', 't', 'L')), name)
        recs = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)
        for name, least in (('tavern', 5), ('hall2', 4), ('mess1', 6)):
            fs = recs[name]['furniture']
            places = [(f['x'], f['y']) for f in fs]
            self.assertEqual(len(places), len(set(places)), name)
            tables = {(f['x'], f['y']) for f in fs if f['type'] == 'Table'}
            chairs = [(f['x'], f['y']) for f in fs if f['type'] == 'Chair']
            self.assertGreaterEqual(len(chairs), least, name)
            pairs = [((x - 1, y), (x, y)) for x, y in chairs]     # 0.100.462 (the owner, 2026-12-23)
            self.assertEqual(sorted(p[0] for p in pairs), sorted(tables), name)
            self.assertTrue(all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) > 1 for i, p in enumerate(pairs) for q in pairs[i + 1:] for a in p for b in q), name)
            self.assertTrue(recs[name].get('respace'))
            self.assertTrue(all(any((x + a, y + b) in tables for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) for x, y in chairs))

    def test_no_table_has_two_chairs_whatever_the_layout(self):
        import fortress_rooms as fr
        at = lambda kind, x, y: {'type': kind, 'x': x, 'y': y, 'z': 1}
        feast = {'furniture': [at('Chair', 0, 0), at('Table', 1, 0), at('Chair', 2, 0), at('Chair', 9, 9)]}
        got = fr.one_seat(feast)['furniture']
        self.assertEqual([(f['x'], f['type']) for f in got], [(1, 'Table'), (2, 'Chair'), (9, 'Chair')])
        shared = {'furniture': [at('Table', 0, 0), at('Chair', 1, 0), at('Table', 2, 0), at('Chair', 3, 0)]}
        self.assertEqual(len(fr.one_seat(shared)['furniture']), 4)

    def test_a_hall_waits_its_turn_to_be_set_out_anew(self):
        """0.100.464: every hall at once asked for its new seats beside the old, and the last loose stone went into tables."""
        from pathlib import Path
        lua = (Path(__file__).resolve().parent.parent / 'lua' / 'rooms.lua').read_text(encoding='utf-8')
        self.assertLess(lua.index("seats_wait=#stray>0 and"), lua.index("elseif seats_wait and not b and (f.type=='Table'"))

    def test_dining_halls_go_on_while_the_floors_have_any(self):
        """0.100.456."""
        fort = Fort({'rooms': {'rooms': {n: {'status': 'done'} for n in ('mess1', 'mess2', 'mess3')}}})
        self.assertEqual(fb._next_mess(fort.c), 'mess4')
        fort.c.a['skills']['rooms']['unplaced'] = ['mess4']
        self.assertIsNone(fb._next_mess(fort.c))

    def test_a_glut_is_no_shortage(self):
        import fortress_skills as fs
        fort = Fort({'stocks': {'free': {'bed': 346, 'table': 20}}, 'rooms': {'rooms': {'homes3': {'status': 'furnishing', 'missing': {'Bed': 13}}}}})
        self.assertEqual(fs.glut(fort.c, {'bed': 3, 'table': 2}, 44), ['bed'])
        fs.glut(fort.c, {'bed': 3}, 44)
        self.assertEqual([k for k, _ in fort.events], ['glut'])

    def test_ore_that_lies_waiting_tells_of_a_full_smelter(self):
        """0.100.447: one smelter at work day and night, two jobs in its queue, 113 boulders before it."""
        shops = {'Smelter': {'built': 1, 'busy': 1, 'queued': 2}}
        fort = Fort({'supply': {'metal': {'ores': {'MAGNETITE': 77, 'HEMATITE': 36}, 'coal_lignite': 4}}})
        self.assertEqual(fb.ore_waiting(fort.c.a['skills']), 117)
        self.assertIn(('shop_full', 'Smelter'), fort.days(7, 0, idle=4, shops=shops))
        few = Fort({'supply': {'metal': {'ores': {'MAGNETITE': 12}}}})
        self.assertNotIn(('shop_full', 'Smelter'), few.days(7, 0, idle=4, shops=shops))

    def test_another_workshop_where_none_is_planned(self):
        """0.100.417: the one craftsdwarf's workshop was always full, no planned room held another, and nothing could be done."""
        import fortress_quarter as fq
        import fortress_rooms as fr
        fort = Fort({'rooms': {'quarter_mode': True, 'rooms': {'crafts': {'status': 'done'}, 'deep_hall': {'status': 'done'}}}})
        self.assertTrue(fb.FITS[('shop_full', 'shop_sooner')](fort.c, 'Craftsdwarfs', {}))
        self.assertIsNone(fb._extra_free(fort.c, 'Quern'))
        self.assertIn('extra1', fb.shop_sooner(fort.c, 'Craftsdwarfs'))
        m = fort.c.a['skills']['rooms']
        m['quarter'] = {'levels': [], 'given': {}, 'cores': True}
        q = fq.quarter_of(m)
        for name in ('deep_hall', 'extra1'):
            self.assertTrue(fq.handles(name) and q.give(name, lambda k: ('A', 't', 'L')))
        shops = [f for f in q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)['extra1']['furniture'] if f['type'] == 'Workshop']
        self.assertEqual([f['subtype'] for f in shops], ['Craftsdwarfs'] * 2)

    def test_a_temple_given_away_is_missed(self):
        skills = {'moods': {'last': {'citizens': 44, 'needs': [['PrayOrMeditate', 37]]}}, 'petitions': {'open_temples': 0},
                  'rooms': {'rooms': {'deep_hall': {'status': 'done'}, 'temple': {'status': 'done'}}}}
        self.assertEqual(fb.missed_hall(skills), ('temple2', 'PrayOrMeditate', 37))
        skills['rooms']['rooms']['temple2'] = {'status': 'done'}
        self.assertEqual(fb.missed_hall(skills)[0], 'temple3')            # that one was given away too
        skills['petitions']['open_temples'] = 1
        self.assertIsNone(fb.missed_hall(skills))

    def test_idle_hands_get_work(self):
        """0.100.421 (the owner): "we should be trying to have more work they can take up doing on their own accord"."""
        import fortress_masonry as fm
        rooms = {'quarter_mode': True, 'rooms': {'deep_hall': {'status': 'done'}, 'homes5': {'status': 'digging'}}, 'wanted': ['deep_hall', 'homes5']}
        fort = Fort({'rooms': rooms})
        got = fort.days(7, 400, idle=4)
        self.assertEqual(list(got), [('idle_hands', 'fort')])                          # four of fourteen
        self.assertEqual(fb.ambitions(fort.c), [])
        self.assertIn('begins', fw.encounter(fort.c, 'idle_hands', 'fort', got[('idle_hands', 'fort')], fort.now))   # beside the one being dug
        self.assertEqual(len(rooms['asked_rooms']), 1)
        self.assertEqual(fm.spare_masons({}), 1)
        self.assertEqual(fm.spare_masons({'bottleneck': {'looks': [{'idle': 13}]}}), 4)

    def test_the_statue_garden_is_laid(self):
        import fortress_quarter as fq
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}})
        self.assertTrue(q.give('deep_hall', lambda k: ('A', 't', 'L')) and q.give('garden', lambda k: ('A', 't', 'L')))
        garden = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)['garden']
        statues = [f for f in garden['furniture'] if f['type'] == 'Statue']
        self.assertGreaterEqual(len(statues), 3)
        self.assertEqual(garden['zones'][0]['type'], 'MeetingHall')

    def test_a_longing_no_hall_stills(self):
        """0.100.404: 664 meals in store, none worth more than ten, and fourteen of fourteen dwarves longed for a good one."""
        moods = {'last': {'citizens': 14, 'needs': [['EatGoodMeal', 14]]}}
        fort = Fort({'moods': moods})
        shops = {'Kitchen': {'built': 1, 'busy': 0, 'queued': 0}}
        got = fort.days(7, 400, shops=shops)
        self.assertEqual(list(got), [('need_unmet', 'EatGoodMeal')])
        offers = [w[0] for w in fw.PLAYBOOK['need_unmet'] if fb.FITS[('need_unmet', w[0])](fort.c, 'EatGoodMeal', got[('need_unmet', 'EatGoodMeal')])]
        self.assertEqual(offers, ['one_cook', 'fine_food'])
        fw.encounter(fort.c, 'need_unmet', 'EatGoodMeal', got[('need_unmet', 'EatGoodMeal')], fort.now)
        self.assertTrue(fort.c.a['skills']['food']['chosen_cooks'])
        moods['last']['needs'] = [['EatGoodMeal', 12]]
        fort.days(3, 400, shops=shops)
        self.assertEqual(fort.c.a['skills']['bottleneck']['current']['subject'], 'EatGoodMeal')    # two of fourteen are not enough
        moods['last']['needs'] = [['EatGoodMeal', 8]]
        fort.days(3, 400, shops=shops)
        self.assertIn('bottleneck_eased', [k for k, _ in fort.events])

    def test_the_levers_reach_the_forge_and_the_caravan(self):
        import fortress_metal as fm
        import fortress_trade as ft
        fort = Fort({'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                     'supply': {'metal': {'picks': 3, 'miners': 3, 'iron_bars': 5, 'fuel': 20, 'ores': {}, 'kit': {}}}})
        before = (fm.wants(fort.c, {'citizens': 14, 'logs': 200}) or {}).get('iron_pick', 0)
        fb.forge_picks(fort.c, 'fort')
        self.assertEqual(((fm.wants(fort.c, {'citizens': 14, 'logs': 200}) or {}).get('iron_pick', 0), before), (3, 0))
        fb.buy_picks(fort.c, 'fort')
        fort.days(1, 10)
        self.assertEqual(ft.targets(14)['pick'], {'want': 12, 'score': 99})
        ft.RAISED = {}

    def test_the_ways_round_take_it_up(self):
        fort = Fort()
        got = fort.days(8, 40)
        for (kind, subject), facts in got.items():
            said = fw.encounter(fort.c, kind, subject, facts, fort.now)
        self.assertIn('digging slow', said)

    def test_those_who_long_to_craft_take_turns(self):
        """0.100.440: 54 of 74 longed to make something, and one workshop was kept busy by two or three."""
        import json as _json
        events = []
        moods = {'last': {'citizens': 80, 'needs': [['CraftObject', 54]]}}
        c = SimpleNamespace(a={'skills': {'moods': moods}}, steward=MagicMock(), dry_run=False,
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k)))
        self.assertIn('twelve at a time', fb.craft_turns(c, 'CraftObject'))
        self.assertEqual(fb.craft_wants(c.a['skills'], 300, 300), {})                 # nobody chosen yet
        c.steward._run.return_value = 'CRAFTERS_RESULT:' + _json.dumps({'chosen': 12, 'longing': 54, 'shops': 1})
        fb.set_crafters(c, {'save': 's', 'site': 1})
        self.assertEqual(fb.craft_wants(c.a['skills'], 300, 300), {'crafts': 5})
        self.assertEqual(fb.craft_wants(c.a['skills'], 20, 300), {'stone_crafts': 5})
        self.assertEqual(fb.craft_wants(c.a['skills'], 20, 20), {})
        moods['last']['needs'] = [['CraftObject', 10]]
        fb.set_crafters(c, {'save': 's', 'site': 1})
        self.assertNotIn('craft_turns', c.a['skills']['bottleneck'])
        self.assertEqual(events, ['craft_turns_over'])


if __name__ == '__main__':
    unittest.main()
