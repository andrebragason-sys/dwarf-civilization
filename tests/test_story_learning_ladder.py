import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_ai import Steward
from fortress_autonomy import AutonomousController
from fortress_ladder import SEASON, YEAR, allowed, goal_text, update
from fortress_lessons import Lessons, evidence, review
from fortress_loop import GoalLoop
from fortress_skills import AUTOMATION, automation_step
from fortress_story import Diary, Saga, WorldHistory, date


def person(i, **extra):
    return {'id': i, 'name': 'Urist %d' % i, 'profession': 'Miner', 'age': 30, 'kin': [], **extra}


def cast(people, tick=0, year=250, **extra):
    return {'status': 'observed', 'year': year, 'tick': tick, 'people': people,
            'artifacts': [], 'dead': [], 'fort_name': {'native': 'Kol', 'english': 'Hold'}, **extra}


SNAP = {'save': 'r', 'site': 1, 'year': 250, 'tick': 0, 'citizens': 2, 'reports': [],
        'supplies': {'DRINK': 20, 'FOOD': 30}, 'world_identity': {'world': 'W'}}


class SagaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.saga = Saga(self.dir)

    def test_founding_then_arrival_birth_marriage_mood(self):
        first = self.saga.update(cast([person(1), person(2)]), SNAP)
        self.assertEqual([b['kind'] for b in first], ['founding'])
        new = self.saga.update(cast([
            person(1, mood='Fey', kin=[{'relation': 'SPOUSE', 'name': 'Urist 2'}]), person(2),
            person(3), person(4, age=0)], tick=1200), SNAP)
        self.assertEqual(sorted(b['kind'] for b in new), ['arrival', 'birth', 'marriage', 'mood'])

    def test_death_with_cause_and_unexplained_absence(self):
        self.saga.update(cast([person(1), person(2), person(3)]), SNAP)
        new = self.saga.update(cast([person(3)], tick=500,
                                    dead=[{'id': 1, 'name': 'Urist 1', 'cause': 'THIRST'}]), SNAP)
        kinds = {b['kind']: b['text'] for b in new}
        self.assertIn('died of thirst', kinds['death'])
        self.assertIn('no death was observed', kinds['missing'])
        self.assertEqual(len(self.saga.need_deaths()), 1)
        self.assertEqual(self.saga.watch(), [3])
        self.assertEqual(Saga(self.dir).data['cast']['1']['death']['cause'], 'THIRST')

    def test_artifact_and_threat_reports_are_reported_once(self):
        self.saga.update(cast([person(1)]), SNAP)
        snap = {**SNAP, 'reports': [{'id': 5, 'year': 250, 'tick': 9, 'text': 'A vile force of darkness has arrived!'}]}
        update_cast = cast([person(1)], artifacts=[{'id': 9, 'name': 'Zas', 'name_english': 'The Mug'}])
        self.assertEqual(sorted(b['kind'] for b in self.saga.update(update_cast, snap)), ['artifact', 'threat'])
        self.assertEqual(self.saga.update(update_cast, snap), [])

    def test_diary_schedule_and_entry(self):
        diary = Diary(self.dir)
        self.saga.update(cast([person(1)]), SNAP)
        self.assertEqual(diary.due(self.saga, SNAP, False), 'dispatch')
        client = Mock()
        client.chat.return_value.message.content = 'We arrived. I am already tired.'
        entry = diary.write(client, 'm', self.saga, SNAP, 'dispatch', {'current_plan': 'farming'})
        self.assertEqual(entry['date'], '1 Granite, year 250')
        sent = json.loads(client.chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(sent['current_plan'], 'farming')
        self.assertTrue(sent['people_involved'])
        self.assertIn('already tired', (self.dir / 'dispatches.md').read_text(encoding='utf-8'))
        self.assertIsNone(diary.due(self.saga, {**SNAP, 'tick': 100}, True))
        self.assertIsNone(diary.due(self.saga, {**SNAP, 'tick': 8400}, True))  # A changed plan alone waits a fortnight.
        self.assertEqual(diary.due(self.saga, {**SNAP, 'tick': 16800}, True), 'entry')
        self.assertIsNone(diary.due(self.saga, {**SNAP, 'tick': 8400}, False))
        self.assertEqual(diary.due(self.saga, {**SNAP, 'tick': 33600}, False), 'entry')
        client.chat.return_value.message.content = ''
        with self.assertRaises(ValueError):
            diary.write(client, 'm', self.saga, SNAP, 'entry', {})
        self.assertEqual(len(diary.entries(250)), 1)

    def test_world_history_links_fortresses_in_one_world(self):
        history = WorldHistory(self.dir / 'world.json')
        self.saga.update(cast([person(1)]), SNAP)
        history.record(SNAP, self.saga, fallen=True, epitaph='Thirst.')
        later = {**SNAP, 'site': 2, 'save': 'r2'}
        self.assertEqual(WorldHistory(self.dir / 'world.json').predecessors(later)[0]['epitaph'], 'Thirst.')
        self.assertEqual(history.predecessors(SNAP), [])
        self.assertEqual(history.predecessors({**later, 'world_identity': {'world': 'Other'}}), [])

    def test_acknowledged_popups_become_beats_and_mark_the_caravan(self):
        popup = [{'year': 250, 'tick': 9, 'text': 'the supply caravan from The Swords is a welcome sight. [B]Take stock.'}]
        self.assertEqual([b['kind'] for b in self.saga.announce(popup)], ['announcement'])
        self.assertNotIn('[B]', self.saga.data['beats'][-1]['text'])
        memory = {}
        update(memory, {'year': 250, 'tick': 9, 'citizens': 7, 'reports': []}, [], popup)
        self.assertIn('caravan', memory['ladder']['passed'])

    def test_date(self):
        self.assertEqual(date(5, 403199), '28 Obsidian, year 5')


class BlogTests(unittest.TestCase):
    def test_blog_renders_escaped_records(self):
        import fortress_blog
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'harness-log.json').write_text(json.dumps({'entries': [
                {'date': '2026-12-06', 'title': 'A <b> title', 'went_wrong': 'x', 'learned': 'y', 'tweak': 'z'}]}))
            (root / 'lessons.json').write_text(json.dumps({'lessons': [{'text': 'Brew first', 'fortress': 'r', 'year': 250, 'status': 'verified'}]}))
            state = root / 'play-progress'
            saga = Saga(state.mkdir() or state)
            saga.update(cast([person(1)]), SNAP)
            Diary(state).path.write_text(json.dumps({'date': '1 Granite', 'year': 250, 'tick': 0, 'text': 'Hello'}) + '\n')
            with patch.object(fortress_blog, 'ROOT', root), patch.object(fortress_blog, 'PAGE', root / 'blog.html'):
                page = fortress_blog.render().read_text(encoding='utf-8')
            self.assertIn('A &lt;b&gt; title', page)
            self.assertIn('Brew first', page)
            self.assertIn('Hello', page)


class LessonTests(unittest.TestCase):
    def test_review_records_bounded_deduplicated_lessons(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            lessons = Lessons(directory / 'lessons.json')
            saga, diary = Saga(directory), Diary(directory)
            saga.update(cast([person(1), person(2)]), SNAP)
            saga.update(cast([person(2)], tick=9, dead=[{'id': 1, 'name': 'x', 'cause': 'THIRST'}]), SNAP)
            facts = evidence(saga, diary, SNAP)
            self.assertEqual(facts['deaths'][0]['cause'], 'THIRST')
            client = Mock()
            rule = 'Brew drinks before digging when drink is below two per dwarf.'
            client.chat.return_value.message.content = json.dumps(
                {'summary': 'Thirst.', 'causes': ['No brewing'], 'lessons': [rule, rule.upper(), 'short']})
            result = review(client, 'm', facts, lessons, directory, 'post_mortem', 'r', 250)
            self.assertEqual(result['lessons'], [rule])
            stored = Lessons(directory / 'lessons.json')
            self.assertEqual([e['text'] for e in stored.data['lessons']], [rule])
            self.assertEqual(stored.recent(), [])   # The model's own lesson waits for its check (0.100.42).
            stored.verify(0, 'ok', 'checked')
            self.assertEqual(stored.recent(), [rule])
            self.assertIn(rule, Path(result['path']).read_text(encoding='utf-8'))
            client.chat.return_value.message.content = json.dumps({'summary': 1})
            with self.assertRaises(ValueError):
                review(client, 'm', facts, lessons, directory, 'post_mortem', 'r', 250)


class LadderTests(unittest.TestCase):
    def snap(self, tick, citizens=7, reports=()):
        return {'year': 250 + tick // YEAR, 'tick': tick % YEAR, 'citizens': citizens, 'reports': list(reports)}

    def test_season_and_year_need_a_clean_run(self):
        memory = {}
        self.assertEqual(update(memory, self.snap(0), [])['current'], 'well')
        memory['skills'] = {'well': {'status': 'working'}}
        self.assertEqual(update(memory, self.snap(0), [])['current'], 'season')
        self.assertEqual(allowed(memory['ladder'], ['farming', 'bedrooms', 'expansion', 'military']), ['farming', 'bedrooms'])
        death = 250 * YEAR + 50000
        self.assertNotIn('season', update(memory, self.snap(SEASON), [death])['passed'])
        ladder = update(memory, self.snap(50000 + SEASON), [death])
        self.assertIn('season', ladder['passed'])
        self.assertEqual(allowed(ladder, ['farming', 'bedrooms', 'expansion', 'military']), ['farming', 'bedrooms', 'expansion'])
        ladder = update(memory, self.snap(50000 + YEAR), [death])
        self.assertEqual(ladder['current'], 'caravan')
        self.assertEqual(allowed(ladder, ['military']), ['military'])
        self.assertIn('caravan', goal_text(ladder))

    def test_event_rungs(self):
        memory = {}
        expected = [{'id': 0, 'year': 250, 'text': 'You are expecting a supply caravan just before winter.'}]
        leaving = [{'id': 9, 'year': 250, 'text': 'The merchants from Niraldastot will be leaving soon.'}]
        self.assertIn('caravan', update({}, self.snap(5, reports=leaving), [])['passed'])
        self.assertNotIn('caravan', update({}, self.snap(5, reports=expected), [])['passed'])
        reports = [{'id': 1, 'year': 250, 'text': 'A caravan from Kol has arrived.'},
                   {'id': 2, 'year': 250, 'text': 'An ambush! Curse them!'}]
        ladder = update(memory, self.snap(10, reports=reports), [])
        self.assertIn('caravan', ladder['passed'])
        self.assertNotIn('siege', ladder['passed'])
        self.assertNotIn('siege', update(memory, self.snap(10 + SEASON, citizens=0, reports=reports), [])['passed'])
        memory['skills'] = {'well': {'status': 'working'}}
        ladder = update(memory, self.snap(20 + SEASON, citizens=50, reports=reports), [])
        self.assertTrue({'siege', 'fifty'} <= set(ladder['passed']))
        self.assertNotIn('baron', ladder['passed'])
        self.assertEqual(ladder['current'], 'year')


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for target in ('fortress_autonomy.ROOT', 'fortress_skills.ROOT'):
            patcher = patch(target, Path(self.tmp.name))  # A real stop file must not leak in.
            patcher.start()
            self.addCleanup(patcher.stop)
        self.s = {'loaded': True, 'fort': True, 'save': 'r', 'site': 1, 'year': 250, 'tick': 10,
                  'paused': True, 'citizens': 7, 'manager_count': 1, 'inventory': {'WOOD': 30},
                  'installed': {}, 'workshops': {'Carpenters': 1}, 'orders': [], 'professions': {}}
        steward = Steward({'df_directory': '.', 'dfhack_executable': 'unused', 'model': 'unused'})
        steward._run = Mock(return_value=json.dumps(self.s))
        self.model = Mock()
        steward.client = Mock(return_value=self.model)
        self.c = AutonomousController(GoalLoop(steward, {'goal': 'City', 'milestones': []}, Path(self.tmp.name)))
        self.c.use_planner = True
        self.c.model_budget = 1
        self.model.chat.return_value.message.content = json.dumps({'focus': 'production', 'reason': 'beds'})

    def test_strategy_stands_for_the_season_until_something_changes(self):
        names = ['production', 'farming']
        self.assertEqual(self.c.prioritize(self.s, names), 'production')
        self.assertTrue(self.c.a['plan_changed'])
        later = {**self.s, 'tick': 5000}
        self.assertEqual(self.c.prioritize(later, names), 'production')
        self.assertEqual(self.model.chat.call_count, 1)
        self.c.planner_memory()['review'] = True
        self.c.prioritize(later, names)
        self.assertEqual(self.model.chat.call_count, 2)
        self.c.prioritize({**self.s, 'tick': 100800}, names)
        self.assertEqual(self.model.chat.call_count, 3)

    def test_idle_focus_or_stale_wait_is_reconsidered(self):
        names = ['production', 'expansion']  # 0.100.253: one open area is no choice and is not asked
        self.c.prioritize(self.s, names)
        self.c.note_focus('production', used_turn=False)
        self.c.prioritize({**self.s, 'tick': 100}, names)
        self.assertEqual(self.model.chat.call_count, 1)  # Still within a game day.
        self.c.planner_memory()['strategy']['asked'] = 0  # Ten real minutes have passed too (0.96.1).
        self.c.prioritize({**self.s, 'tick': 1300}, names)
        self.assertEqual(self.model.chat.call_count, 2)
        self.model.chat.return_value.message.content = json.dumps({'focus': 'wait', 'reason': 'thirst'})
        self.c.planner_memory()['review'] = True
        self.assertEqual(self.c.prioritize({**self.s, 'tick': 2000}, names), 'wait')
        self.assertEqual(self.c.prioritize({**self.s, 'tick': 2500}, names), 'wait')
        self.assertEqual(self.model.chat.call_count, 3)
        self.c.planner_memory()['strategy']['asked'] = 0
        self.c.prioritize({**self.s, 'tick': 3300}, names)
        self.assertEqual(self.model.chat.call_count, 4)

    def test_planner_sees_lessons_goal_and_events(self):
        self.c.tell_story = True
        self.c.lessons.add(['Brew drinks before digging bedrooms.'], 'old', 249, 'post_mortem')
        self.c.lessons.verify(len(self.c.lessons.data['lessons']) - 1, 'ok', 'checked')  # Only checked lessons are shown.
        self.c.saga.update(cast([person(1)]), SNAP)
        self.c.prioritize(self.s, ['production', 'expansion'])
        sent = json.loads(self.model.chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(sent['lessons_from_fallen_fortresses'], ['Brew drinks before digging bedrooms.'])
        self.assertIn('well', sent['current_goal'])
        self.assertEqual(len(sent['recent_major_events']), 1)

    def run_cycle(self, snapshot, cast_result):
        from contextlib import ExitStack
        names = ['survival', 'workdetails', 'starter', 'excavation', 'farm_annex', 'facilities',
                 'expansion', 'bedrooms', 'offices']
        with ExitStack() as stack:
            steps = {n: stack.enter_context(patch('fortress_%s.step' % n, return_value=None)) for n in names}
            stack.enter_context(patch('fortress_autonomy.observe', return_value=snapshot))
            stack.enter_context(patch('fortress_story.observe_cast', return_value=cast_result))
            stack.enter_context(patch('builtins.print'))
            self.c.production_cycle = Mock(return_value='')
            return self.c.cycle(), steps

    def test_full_cycle_tells_the_story_and_holds_to_the_ladder(self):
        self.c.tell_story = self.c.use_ladder = True
        self.c.a['survey'], self.c.a['survey_at'] = {'observed': True}, 1e12
        snapshot = {**self.s, 'versions': {'df': 't'}, 'labor_automation': None, 'reports': [],
                    'supplies': {'DRINK': 20}, 'world_identity': {'world': 'W'}}
        self.model.chat.return_value.message.content = 'We arrived. I am already tired.'
        message, steps = self.run_cycle(snapshot, cast([person(1), person(2)], tick=10))
        self.assertIn('Diary updated', message)
        self.assertEqual(self.c.a['runtime']['services']['story'], 'checked')
        self.assertEqual(self.c.a['ladder']['current'], 'well')
        steps['facilities'].assert_called_once()
        steps['bedrooms'].assert_called_once()
        for gated in ('expansion',):
            steps[gated].assert_not_called()
        self.assertTrue(self.c.planner_memory()['review'])
        # A thirst death, then the new year: lessons are reviewed and no rung is claimed.
        gone = cast([person(2)], tick=350000, dead=[{'id': 1, 'name': 'Urist 1', 'cause': 'THIRST'}])
        self.c.a['story_at'] = 0
        with patch.object(self.c.diary, 'write', return_value={'date': 'd', 'text': 't'}):
            self.run_cycle({**snapshot, "tick": 350000, "citizens": 1}, gone)
        later = {**snapshot, 'year': 251, 'tick': 50, 'citizens': 1}
        self.c.a['model_cycle'] = 3  # Next cycle has two model turns.
        self.model.chat.return_value.message.content = json.dumps(
            {'summary': 'Thirst.', 'causes': [], 'lessons': ['Secure a water source before the first winter.']})
        with patch.object(self.c.diary, 'write', return_value={'date': 'd', 'text': 't'}), \
                patch.object(self.c.chronicle, 'generate_pending', return_value=None):
            message, _ = self.run_cycle(later, gone)
        self.assertEqual([e['text'] for _, e in self.c.lessons.pending()], ['Secure a water source before the first winter.'])
        self.assertNotIn('season', self.c.a['ladder']['passed'])
        self.assertEqual(self.c.history.data['fortresses']['W|1']['deaths'], 1)

    def test_water_access_only_looks_once_a_day(self):
        from fortress_skills import water_step
        answers = iter([{'status': 'no_site'}, {'status': 'reachable', 'shore': {}}])
        modes = []
        def fake(steward, snapshot, mode, known=None):
            modes.append(mode)
            return next(answers)
        with patch('fortress_skills.water_access', side_effect=fake):
            self.assertIn('only safe water', water_step(self.c, self.s))
            self.assertIsNone(water_step(self.c, {**self.s, 'tick': 600}))
            self.assertIn('can walk to a shore', water_step(self.c, {**self.s, 'tick': 1300}))
        self.assertEqual(modes, ['inspect', 'inspect'])  # Never digs into the river.
        self.assertEqual(self.c.a['skills']['water']['status'], 'reachable')

    def test_harvest_gathers_each_season_and_tops_up_when_low(self):
        from fortress_skills import harvest_step, harvest_target
        self.assertEqual((harvest_target(3), harvest_target(15), harvest_target(40)), (50, 120, 200))
        calls = []
        stock = {'plants': 10, 'designated': 0}
        def fake(steward, snapshot, mode, count=0):
            calls.append((mode, count))
            return {'status': 'observed', 'plants': stock['plants'], 'designated': stock['designated'] + count,
                    'marked': count, 'available': 300, 'citizens': 15}
        snap = {**self.s, 'citizens': 15}
        with patch('fortress_skills.harvest', side_effect=fake):
            self.assertIn('marked 110 shrubs', harvest_step(self.c, snap))
            self.assertIsNone(harvest_step(self.c, {**snap, 'tick': 500}))   # Within a game day.
            stock.update(plants=80, designated=0)
            self.assertIsNone(harvest_step(self.c, {**snap, 'tick': 5000}))  # Enough for now.
            stock.update(plants=20)
            self.assertIn('marked 100', harvest_step(self.c, {**snap, 'tick': 9000}))  # Below a third: top up.
            stock.update(plants=100)
            self.assertIn('marked 20', harvest_step(self.c, {**snap, 'tick': 100900}))  # A new season.
        self.assertEqual([c for c in calls if c[0] == 'designate'], [('designate', 110), ('designate', 100), ('designate', 20)])

    def calm(self, **extra):
        self.c.a.setdefault('skills', {})['water'] = {'status': 'reachable', 'checked_at': 10 ** 9}
        return {**self.s, 'supplies': {'DRINK': 100}, 'citizens': 7, **extra}

    def well_survey(self, tunnel=True, cistern=True):
        plan = lambda kind: {'kind': kind, 'well': {'x': 1, 'y': 1, 'z': 158}, 'stages': [], 'levels_down': 2}
        return {'status': 'surveyed', 'wells': [], 'tunnel': plan('tunnel') if tunnel else None,
                'tunnel_reason': None if tunnel else 'no aquifer', 'cistern': plan('cistern') if cistern else None,
                'cistern_reason': None if cistern else 'no room'}

    def test_well_model_chooses_digs_builds_and_finishes(self):
        from fortress_skills import well_step
        self.model.chat.return_value.message.content = json.dumps({'approach': 'cistern', 'reason': 'river is close'})
        answers = iter([self.well_survey(), {'status': 'digging_access'},
                        {'status': 'digging_access'}, {'status': 'filling'},
                        {'status': 'planned', 'needs': [{'item': 'BUCKET'}]}, {'status': 'working'}])
        calls = []
        def fake(steward, snapshot, mode, plan=None, designate=False, avoid=()):
            calls.append((mode, plan and plan['kind'], designate))
            return next(answers)
        messages = []
        with patch('fortress_skills.well', side_effect=fake), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            for tick in (0, 100, 700, 1400, 2100, 2800):
                messages.append(well_step(self.c, self.calm(tick=tick)))
        self.assertIn('chose a cistern (river is close)', messages[0])
        self.assertIsNone(messages[1])  # Within half a game day.
        self.assertIsNone(messages[2])
        self.assertIn('pond zone', messages[3])
        self.assertIn('waits for', messages[4])
        self.assertIn('cannot freeze', messages[5])
        self.assertEqual(calls[0], ('survey', None, False))
        self.assertTrue(all(c == ('advance', 'cistern', True) for c in calls[1:]))
        self.assertEqual(self.c.a['skills']['well']['needs'], ['BUCKET'])
        self.assertIsNone(well_step(self.c, {**self.s, 'tick': 9000}))
        self.assertEqual(len(calls), 6)
        self.assertTrue(any('cistern well worked' in l for l in self.c.lessons.recent()))

    def test_failed_approach_switches_after_two_seasons_and_leaves_a_lesson(self):
        from fortress_skills import SEASON, well_step
        self.model.chat.return_value.message.content = json.dumps({'approach': 'tunnel', 'reason': 'aquifer is near'})
        calls = []
        def fake(steward, snapshot, mode, plan=None, designate=False, avoid=()):
            calls.append((mode, plan and plan['kind']))
            return self.well_survey() if mode == 'survey' else {'status': 'digging_access'}
        crew = {'miners': 2, 'added': []}
        with patch('fortress_skills.well', side_effect=fake), patch('fortress_skills.miners', return_value=crew):
            self.assertIn('chose a tunnel', well_step(self.c, self.calm(tick=0)))
            self.assertIsNone(well_step(self.c, self.calm(tick=2 * SEASON - 600)))
            message = well_step(self.c, self.calm(tick=2 * SEASON))
        self.assertIn('switching approach', message)
        self.assertIn('no working well after two seasons', message)
        self.assertIn('chose a cistern (the only possible approach here)', message)
        self.assertEqual(self.model.chat.call_count, 1)  # The second choice needs no model turn.
        self.assertEqual(self.c.a['skills']['well']['attempts'][0]['approach'], 'tunnel')
        self.assertTrue(any('Well by tunnel failed' in l for l in self.c.lessons.recent()))
        self.assertEqual(calls[-1], ('advance', 'cistern'))

    def test_standing_water_found_mid_plan_takes_the_well(self):  # 0.100.104 (Brassvessels' flooded quarry stair)
        from fortress_skills import well_step
        self.model.chat.return_value.message.content = json.dumps({'approach': 'tunnel', 'reason': 'try digging'})
        over = {'kind': 'over_water', 'start': {'x': 96, 'y': 93, 'z': 150}, 'well': {'x': 96, 'y': 93, 'z': 150},
                'stages': [[{'x': 96, 'y': 93, 'z': 150, 'dig': 'Channel'}]]}
        calls = []
        def fake(steward, snapshot, mode, plan=None, designate=False, avoid=()):
            calls.append((mode, plan and plan['kind']))
            if mode == 'survey':
                return self.well_survey() if len(calls) == 1 else {**self.well_survey(), 'over_water': over}
            return {'status': 'exploring_down'}
        with patch('fortress_skills.well', side_effect=fake), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            well_step(self.c, self.calm())
            thirsty = {**self.calm(tick=700), 'supplies': {'DRINK': 20}, 'citizens': 13}
            message = well_step(self.c, thirsty)
        self.assertEqual(self.c.a['skills']['well']['approach'], 'over_water')
        self.assertIn('standing water', message)
        self.assertEqual(calls[-1], ('advance', 'over_water'))

    def test_tunnel_that_finds_no_aquifer_hands_over_at_once(self):
        from fortress_skills import well_step
        self.model.chat.return_value.message.content = json.dumps({'approach': 'tunnel', 'reason': 'try digging'})
        answers = iter([self.well_survey(), {'status': 'exploring_down', 'plan': {'kind': 'tunnel', 'explore': {'levels': 1}}},
                        {'status': 'exhausted', 'plan': {'kind': 'tunnel', 'explore': {'phase': 'exhausted'}}},
                        self.well_survey(), {'status': 'digging_access'}])
        crew = {'miners': 2, 'added': []}
        with patch('fortress_skills.well', side_effect=lambda *a, **k: next(answers)), \
                patch('fortress_skills.miners', return_value=crew):
            self.assertIn('chose a tunnel', well_step(self.c, self.calm()))
            self.assertEqual(self.c.a['skills']['well']['plan']['explore'], {'levels': 1})
            well_step(self.c, self.calm(tick=700))
            message = well_step(self.c, self.calm(tick=1400))
        self.assertIn('explored without finding an aquifer', message)
        self.assertEqual(self.c.a['skills']['well']['approach'], 'cistern')
        self.assertTrue(any('prefer a cistern' in l for l in self.c.lessons.recent()))

    def test_no_well_site_explains_both_and_bad_model_answer_falls_back(self):
        from fortress_skills import choose_approach, well_step
        with patch('fortress_skills.well', return_value=self.well_survey(tunnel=False, cistern=False)):
            self.assertIn('no aquifer; no room', well_step(self.c, self.calm()))
        self.model.chat.return_value.message.content = json.dumps({'approach': 'magma', 'reason': 'x'})
        self.assertEqual(choose_approach(self.c, ['tunnel', 'cistern'], {})[0], 'tunnel')

    def test_well_materials_first_brewing_later_or_as_fallback(self):
        from fortress_skills import brew_step, drink_target
        self.assertEqual(drink_target({'tick': 0}, 10), 100)
        self.assertEqual(drink_target({'tick': 250000}, 10), 200)
        stock = {'plants': 30, 'growths': 0, 'drink': 30, 'empty_barrels': 0, 'blocks': 0, 'buckets': 0, 'citizens': 7,
                 'still': True, 'carpenter': True, 'pending': {}, 'orders': [], 'chains': 3, 'mechanisms': 0,
                 'hard_boulders': 2}
        wanted = []
        def jobs(steward, snapshot, want, **kw):
            wanted.append(dict(want))
            return {'jobs': {}, 'added': dict(want), 'missing': []}
        self.c.a['skills'] = {'well': {'plan': {'kind': 'tunnel'}, 'status': 'exploring_down'}}
        with patch('fortress_skills.supply', return_value=stock), patch('fortress_skills.direct_jobs', side_effect=jobs):
            message = brew_step(self.c, self.s)
            self.assertEqual(wanted[-1], {'wood_block': 1, 'bucket': 1, 'mechanism': 1})  # No brewing yet.
            self.assertIn('Workshop jobs', message)
            stock.update(drink=4, blocks=1, buckets=1)
            self.assertIn('drink 4 of 70', brew_step(self.c, {**self.s, 'tick': 1000}))
            self.assertEqual(wanted[-1], {'mechanism': 1, 'barrel': 2, 'brew_plants': 3})  # Fallback: drink is low.
            self.c.a['skills']['well'] = {'status': 'working'}
            stock.update(drink=30)
            brew_step(self.c, {**self.s, 'tick': 2000})
            self.assertEqual(wanted[-1], {'barrel': 2, 'brew_plants': 3})  # The well works: brew.

    def test_order_watchdog_rechecks_activates_then_reports_stuck_orders(self):
        from fortress_skills import watch_orders
        memory = {}
        state = {'orders': [{'id': 5, 'name': 'bucket', 'validated': True, 'active': False}], 'manager': True}
        self.assertEqual(watch_orders(self.c, memory, state, 0), (False, [], None))
        self.assertEqual(watch_orders(self.c, memory, state, 1300), (True, [], None))  # Day one: recheck.
        self.assertEqual(watch_orders(self.c, memory, state, 2600), (False, [5], None))  # Day two: switch on.
        recheck, activate, message = watch_orders(self.c, memory, state, 3900)  # Day three: report.
        self.assertIn('stuck: bucket', message)
        state['orders'][0]['active'] = True
        self.assertEqual(watch_orders(self.c, memory, state, 4000), (False, [], 'Work orders are moving again.'))

    def test_publish_pushes_once_per_fortress_and_only_when_allowed(self):
        from fortress_skills import publish_step
        snap = {**self.s, 'save': 'region3', 'site': 9}
        with patch('subprocess.run') as run:
            self.assertIsNone(publish_step(self.c, snap))  # Not the real overseer: never pushes.
            run.assert_not_called()
            self.c.allow_publish = True
            run.return_value = Mock(returncode=0, stdout='main -> main', stderr='')
            self.assertIn('pushed to GitHub', publish_step(self.c, snap))
            self.assertIsNone(publish_step(self.c, snap))  # Same fortress: once only.
            run.return_value = Mock(returncode=1, stdout='', stderr='fatal: no login')
            self.assertIn('failed', publish_step(self.c, {**snap, 'site': 10}))
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args[0][0], ['git', 'push', 'origin', 'HEAD'])

    def test_checkups_record_worries_on_days_three_fourteen_and_twentyeight(self):
        from fortress_skills import checkup_step
        start = {**self.s, 'tick': 0, 'manager_count': 0}
        self.assertIsNone(checkup_step(self.c, start))
        message = checkup_step(self.c, {**start, 'tick': 3 * 1200})
        self.assertIn('Day 3 check', message)
        self.assertIn('no manager', message)
        self.assertIsNone(checkup_step(self.c, {**start, 'tick': 3 * 1200 + 10}))
        self.c.a['skills'] = {'core': {'status': 'ready'}, 'well': {'status': 'exploring_down', 'miners': 2}}
        self.assertIn('moving', checkup_step(self.c, {**self.s, 'tick': 14 * 1200}))
        lines = (self.c.loop.directory / 'checks.jsonl').read_text(encoding='utf-8').splitlines()
        self.assertEqual([json.loads(l)['day'] for l in lines], [3, 14])

    def test_background_writing_never_blocks_and_commits_on_the_main_thread(self):
        import threading
        release = threading.Event()
        committed, failed = [], []
        self.c.background_writing = True
        self.assertIsNone(self.c.write('Diary', lambda: release.wait(5) and 'text', committed.append))
        self.assertIsNone(self.c.collect_writing())  # Still writing: nothing waits for it.
        release.set()
        self.c._writing[1].result(5)
        self.c.collect_writing()
        self.assertEqual(committed, ['text'])
        def boom():
            raise ValueError('too long')
        self.c.write('Chronicle', boom, committed.append, lambda: failed.append(1))
        self.c._writing[1].exception(5)
        self.assertIn('will try again', self.c.collect_writing())
        self.assertEqual(failed, [1])
        self.c._writer.shutdown()

    def test_cistern_without_a_shore_is_never_chosen(self):
        from fortress_skills import well_step
        self.c.a['skills'] = {'water': {'status': 'unreachable', 'checked_at': 10 ** 9}}
        snap = {**self.s, 'supplies': {'DRINK': 100}}
        with patch('fortress_skills.well', side_effect=lambda *a, **k: self.well_survey() if a[2] == 'survey'
                   else {'status': 'exploring_down'}), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            message = well_step(self.c, snap)
        self.assertIn('chose a tunnel (the only possible approach here)', message)
        self.assertEqual(self.c.a['skills']['well']['plan']['kind'], 'tunnel')

    def test_deadline_waits_while_a_placed_well_waits_for_parts(self):
        from fortress_skills import SEASON, well_step
        start = 250 * 403200
        self.c.a['skills'] = {'well': {'status': 'planned', 'approach': 'tunnel', 'started_at': start - 3 * SEASON,
                                       'paused_at': start - 3 * SEASON, 'plan': {'kind': 'tunnel'},
                                       'last': {'column': {'state': 'water'}}},
                              'water': {'status': 'reachable', 'checked_at': 10 ** 9}}
        with patch('fortress_skills.well', return_value={'status': 'planned', 'column': {'state': 'water'}}):
            well_step(self.c, {**self.s, 'tick': 0, 'supplies': {'DRINK': 100}})
        self.assertEqual(self.c.a['skills']['well']['plan'], {'kind': 'tunnel'})  # Not abandoned.

    def test_well_parts_are_made_only_when_missing(self):
        from fortress_skills import brew_step
        stock = {'plants': 0, 'growths': 0, 'drink': 50, 'empty_barrels': 5, 'blocks': 1, 'buckets': 2, 'citizens': 7,
                 'still': False, 'carpenter': True, 'pending': {}, 'orders': [], 'chains': 0, 'mechanisms': 0,
                 'hard_boulders': 0}
        wanted = []
        def jobs(steward, snapshot, want, **kw):
            wanted.append(dict(want))
            return {'jobs': {}, 'added': dict(want), 'missing': []}
        self.c.a['skills'] = {'well': {'plan': {'kind': 'tunnel'}, 'status': 'planned'}}
        with patch('fortress_skills.supply', return_value=stock), patch('fortress_skills.direct_jobs', side_effect=jobs):
            message = brew_step(self.c, self.s)
            self.assertEqual(wanted[-1], {'rope': 1})
            self.assertIn('needs hard stone', message)  # No boulder: said once, not attempted.
            stock.update(chains=3, mechanisms=1)  # Embark ropes and a finished mechanism.
            self.assertIsNone(brew_step(self.c, {**self.s, 'tick': 1000}))
        self.assertEqual(len(wanted), 1)

    def test_orders_the_manager_never_approves_are_approved_directly(self):
        from fortress_skills import brew_step
        stock = {'plants': 0, 'growths': 0, 'drink': 50, 'empty_barrels': 5, 'blocks': 1, 'buckets': 2, 'citizens': 7,
                 'still': False, 'carpenter': True, 'pending': {'door': 1}, 'chains': 2, 'mechanisms': 1,
                 'orders': [{'id': 7, 'name': 'door', 'validated': False, 'active': False}], 'manager': True}
        calls = []
        def fake(steward, snapshot, orders=(), validate=False, recheck=False, activate=()):
            calls.append((validate, recheck, list(activate)))
            return {**stock, 'placed': []}
        with patch('fortress_skills.supply', side_effect=fake):
            brew_step(self.c, self.s)
            brew_step(self.c, {**self.s, 'tick': 1300})
        self.assertIn((True, True, []), calls)  # A day later: approved and rechecked.

    def test_quarry_starts_without_stone_and_races_through_an_aquifer(self):
        from fortress_skills import quarry_active, quarry_step
        self.c.a['skills'] = {'supply': {'last': {'hard_boulders': 0}},
                              'core': {'status': 'ready', 'plan': {'dig': [{'x': 5, 'y': 5, 'z': 160, 'dig': 'DownStair'},
                                                                           {'x': 6, 'y': 5, 'z': 159, 'dig': 'Default'}]}}}
        calls = []
        answers = iter([{'status': 'started', 'plan': {'phase': 'down', 'start': {'x': 6, 'y': 5, 'z': 159}}},
                        {'status': 'digging', 'plan': {'phase': 'down'}},
                        {'status': 'sealing', 'plan': {'phase': 'sealing'}}, {'status': 'sealed', 'plan': {'phase': 'down'}}])
        def fake(steward, snapshot, mode, plan=None, start=None, designate=False, candidates=None):
            calls.append((mode, start or (candidates or [None])[0]))
            return next(answers)
        with patch('fortress_skills.quarry', side_effect=fake), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            self.assertIsNone(quarry_step(self.c, {**self.s, 'tick': 0}))
            self.assertEqual(calls[0], ('start', {'x': 6, 'y': 5, 'z': 159}))
            self.assertIn('aquifer', quarry_step(self.c, {**self.s, 'tick': 400}))
            self.assertIsNone(quarry_step(self.c, {**self.s, 'tick': 500}))  # Too soon even while sealing.
            self.assertIn('sealed', quarry_step(self.c, {**self.s, 'tick': 560}))  # Sealing checks come quickly.
        self.assertTrue(quarry_active(self.c))

    def test_quarry_waits_for_a_whole_floor_of_wall_material(self):
        from fortress_skills import quarry_step
        self.c.a['skills'] = {'supply': {'last': {'hard_boulders': 0}},
                              'quarry': {'status': 'digging', 'plan': {'phase': 'down', 'start': {'x': 1, 'y': 1, 'z': 1}}}}
        waiting = {'status': 'waiting_material', 'material': 3, 'need': 8, 'plan': {'phase': 'down', 'start': {'x': 1, 'y': 1, 'z': 1}}}
        with patch('fortress_skills.quarry', return_value=waiting), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            message = quarry_step(self.c, {**self.s, 'tick': 0})
        self.assertIn('3 of 8', message)
        self.assertEqual(self.c.a['skills']['quarry']['last']['status'], 'waiting_material')

    def test_seal_watch_walls_a_whole_floor_with_any_material(self):
        from fortress_ai import ROOT
        watch = (ROOT / 'lua' / 'seal_watch.lua').read_text(encoding='utf-8')
        for kind in ('BLOCKS', 'WOOD', 'BOULDER', 'BAR'):
            self.assertIn(kind, watch)
        self.assertIn('#stock>=need', watch)  # The floor starts only with material for all of it.
        self.assertNotIn('todo[1]', watch)  # No more one-tile-at-a-time.
        quarry = (ROOT / 'lua' / 'quarry.lua').read_text(encoding='utf-8')
        self.assertIn("waiting_material", quarry)  # No new level without a floor of walls in hand.

    def test_trade_depot_then_caravan(self):
        from fortress_skills import trade_step
        self.c.a['skills'] = {'core': {'status': 'ready', 'plan': {'start': {'x': 1, 'y': 2, 'z': 3}}}}
        answers = iter([
            {'status': 'building', 'placed': {'x': 9, 'y': 9, 'z': 3}, 'caravans': [], 'active': False,
             'depot': {'id': 1, 'built': False}},
            {'status': 'ready', 'caravans': [], 'active': False, 'depot': {'id': 1, 'built': True, 'accessible': True},
             'goods': {'owned': 0}},
            {'status': 'caravan', 'caravans': [{'state': 'Approaching', 'race': 'ELF'}], 'active': True,
             'depot': {'id': 1, 'built': True, 'accessible': True}, 'goods': {'owned': 4}}])
        calls = []
        def fake(steward, snapshot, designate=False, avoid=(), refused=(), mark=0, spare=None):
            calls.append(avoid)
            return next(answers)
        with patch('fortress_skills.trade', side_effect=fake):
            self.assertIn('laid out', trade_step(self.c, {**self.s, 'tick': 0}))
            self.assertIsNone(trade_step(self.c, {**self.s, 'tick': 100}))  # Not yet due.
            self.assertIn('stands', trade_step(self.c, {**self.s, 'tick': 1300}))
            self.assertIn('caravan (elf)', trade_step(self.c, {**self.s, 'tick': 2600}))
        self.assertEqual(calls[0], [{'x': 1, 'y': 2, 'z': 3}])  # The core stair is kept clear.
        self.assertTrue(self.c.a['skills']['trade']['active'])

    def test_trade_screen_runs_once_merchants_broker_and_goods_are_at_the_depot(self):
        import tempfile
        from pathlib import Path
        from fortress_skills import trade_step
        self.c.a['skills'] = {'core': {'status': 'ready', 'plan': {}},
                              'trade': {'depot': {'built': True}, 'active': True, 'status': 'caravan'}}
        here = {'status': 'caravan', 'active': True, 'caravans': [{'state': 'AtDepot', 'race': 'DWARF'}],
                'depot': {'id': 1, 'built': True}, 'broker_working': True, 'goods': {'depot_items': 6}}
        screens = []
        ours = iter([28, 28, 20])  # Refused once, accepted after asking for less.
        def fake_screen(steward, snapshot, mode, **extra):
            screens.append((mode, extra.get('min_y')))
            return {'open': mode != 'scan' or len(screens) > 1, 'h': 60, 'status': {
                'open': 'sheet_shown', 'click': 'clicked', 'select': 'selected', 'close': 'closed',
                'reduce': 'reduced', 'confirm': 'confirmed'}.get(mode, 'ok'),
                'bought': [{'name': 'mechanism', 'value': 30}, {'name': 'leather', 'value': 5}], 'offered': 3,
                'dropped': 'leather', 'ours': next(ours) if mode == 'outcome' else None,
                'focus': ['dwarfmode/Default']}
        with tempfile.TemporaryDirectory() as folder, patch('fortress_skills.trade', return_value=here), \
                patch('fortress_skills.trade_screen', side_effect=fake_screen), patch('time.sleep'):
            self.c.loop.directory = Path(folder)
            message = trade_step(self.c, {**self.s, 'tick': 0})
            self.assertTrue((Path(folder) / 'trade-screens.jsonl').exists())
            self.assertIsNone(trade_step(self.c, {**self.s, 'tick': 300}))  # Traded this visit: not again.
        self.assertIn('accepted', message)
        self.assertIn('mechanism', message)
        self.assertNotIn('leather', message)  # Dropped from the request when refused.
        self.assertEqual([m for m, _ in screens],
                         ['scan', 'open', 'click', 'select', 'outcome', 'click', 'confirm', 'outcome', 'counter', 'reduce',
                          'click', 'confirm', 'outcome', 'close', 'scan'])
        self.assertEqual(screens[5][1], 36)  # The second Trade button is searched low on the screen.

    def test_a_shaft_that_meets_open_ground_or_stops_moving_is_moved(self):
        from fortress_skills import QUARRY_STUCK, quarry_step
        self.c.a['skills'] = {'supply': {'last': {'hard_boulders': 0}},
                              'quarry': {'status': 'digging', 'plan': {'phase': 'down', 'bottom': 140,
                                                                       'start': {'x': 1, 'y': 1, 'z': 141}}}}
        calls = []
        def fake(steward, snapshot, mode, plan=None, start=None, designate=False, starts=(), candidates=None):
            calls.append(mode)
            if mode == 'advance':
                return {'status': 'digging', 'plan': dict(plan)}
            return {'status': 'forgotten'}
        with patch('fortress_skills.quarry', side_effect=fake), \
                patch('fortress_skills.miners', return_value={'miners': 2, 'added': []}):
            self.assertIsNone(quarry_step(self.c, {**self.s, 'tick': 0}))
            self.assertIsNone(quarry_step(self.c, {**self.s, 'tick': QUARRY_STUCK}))
            message = quarry_step(self.c, {**self.s, 'tick': 2 * QUARRY_STUCK + 10})
        self.assertIn('nothing was dug', message)
        self.assertEqual(self.c.a['skills']['quarry']['status'], 'abandoned')
        self.assertIn('forget', calls)

    def test_defence_forms_a_squad_and_answers_threats(self):
        from fortress_skills import defence_step, squad_size
        self.assertEqual([squad_size(n) for n in (7, 10, 18, 80)], [0, 2, 3, 10])
        from fortress_skills import squad_count
        self.assertEqual([squad_count(n) for n in (7, 20, 66, 138, 400)], [0, 1, 2, 4, 12])   # A squad for every 33 (0.100.254: no ceiling).
        answers = iter([
            {'status': 'ready', 'appointed': 'Urist, Peasant', 'squad_made': True, 'added': ['Kol, Peasant'],
             'squad': {'members': 2, 'wanted': 3}, 'threats': [], 'threat_count': 0},
            {'status': 'under_threat', 'threats': [{'name': 'Snaga', 'kind': 'invader'}], 'threat_count': 1,
             'order_given': 1, 'added': [], 'squad': {'members': 2, 'wanted': 3}},
            {'status': 'ready', 'threats': [], 'threat_count': 0, 'added': [], 'squad': {'members': 2, 'wanted': 3}}])
        calls = []
        def fake(steward, snapshot, act=False, size=0, gate=None, barracks=None, iron=False, squads=1, count_kit=False, volunteers=0, rota=None, stand_down=False, keep_miners=None, mine_seal=None, depths_open=None):
            calls.append((act, size))
            return next(answers)
        snap = {**self.s, 'citizens': 18}
        with patch('fortress_skills.defence', side_effect=fake):
            first = defence_step(self.c, {**snap, 'tick': 0})
            self.assertIn('militia commander', first)
            self.assertIn('2 of 3', first)
            self.assertIsNone(defence_step(self.c, {**snap, 'tick': 200}))  # Every 300 ticks while quiet (0.100.262).
            self.assertIn('ordered to kill', defence_step(self.c, {**snap, 'tick': 700}))
            self.assertIn('stands down', defence_step(self.c, {**snap, 'tick': 850}))  # Fast while under threat.
        self.assertEqual(calls[0], (True, 3))

    def test_squad_kit_is_counted_once_a_season(self):
        from fortress_skills import defence_step
        counted = []
        def fake(steward, snapshot, act=False, size=0, gate=None, barracks=None, iron=False, squads=1, count_kit=False, volunteers=0, rota=None, stand_down=False, keep_miners=None, mine_seal=None, depths_open=None):
            counted.append(count_kit)
            state = {'status': 'ready', 'threats': [], 'threat_count': 0, 'added': [], 'squad': {'members': 10, 'wanted': 10}}
            if count_kit:
                state.update(in_iron=4, iron_ordered=10, kit_lacking={'iron_helm': 5}, kit_free={'iron_helm': 5})
            return state
        snap = {**self.s, 'citizens': 138}
        with patch('fortress_skills.defence', side_effect=fake):
            for tick in (0, 700, 1400, 100800 + 10):
                defence_step(self.c, {**snap, 'tick': tick})
        self.assertEqual(counted, [True, False, False, True])   # Once a season.
        self.assertEqual(self.c.a['skills']['defence']['last']['in_iron'], 4)   # The count stands between counts.

    def test_a_dwarf_bitten_by_a_werebeast_is_sent_away(self):
        from fortress_skills import defence_step
        base = {'status': 'ready', 'threats': [], 'threat_count': 0, 'added': [], 'squad': {'members': 2, 'wanted': 3}}
        answers = iter([dict(base, cursed=[{'name': 'Deduk Athelbal, Blacksmith', 'id': 7, 'sent_away': True}]),
                        dict(base, cursed=[{'name': 'Kol Rith, Miner', 'id': 8, 'sent_away': False, 'error': 'no'}]),
                        dict(base, cursed=[{'name': 'Kol Rith, Miner', 'id': 8, 'sent_away': False, 'error': 'no'}])])
        snap = {**self.s, 'citizens': 18}
        with patch('fortress_skills.defence', side_effect=lambda *a, **k: next(answers)):
            first = defence_step(self.c, {**snap, 'tick': 0})
            second = defence_step(self.c, {**snap, 'tick': 700})
            third = defence_step(self.c, {**snap, 'tick': 1400})
        self.assertIn('Deduk Athelbal was bitten by a werebeast', first)
        self.assertIn('sent away', first)
        self.assertIn('could not be sent away', second)
        self.assertIsNone(third)  # Said once, not every cycle.
        self.assertEqual(self.c.a['skills']['defence']['sent_away'], ['Deduk Athelbal, Blacksmith'])

    def test_thirst_emergency_speeds_the_well_and_adds_miners(self):
        from fortress_skills import well_step
        self.c.a['skills'] = {'water': {'status': 'unreachable', 'checked_at': 10 ** 9},
                              'well': {'status': 'exploring_down', 'approach': 'tunnel', 'started_at': 250 * 403200,
                                       'plan': {'kind': 'tunnel', 'explore': {}}, 'checked_at': 250 * 403200}}
        crew = {'miners': 1, 'added': [{'id': 3, 'name': 'Urist, Peasant'}]}
        with patch('fortress_skills.well', return_value={'status': 'exploring_down'}), \
                patch('fortress_skills.miners', return_value=crew) as call:
            message = well_step(self.c, {**self.s, 'tick': 250, 'supplies': {'DRINK': 0}})
        self.assertIn('more miners', message)
        self.assertEqual(call.call_args[0][2], 3)  # Three miners in an emergency.
        self.assertTrue(self.c.a['skills']['well']['emergency'])

    def test_automation_runs_once_and_never_in_dry_run(self):
        self.c.dry_run = True
        self.assertIsNone(automation_step(self.c, self.s))
        self.c.dry_run = False
        self.c.steward._run.reset_mock()
        self.assertIn('automation applied', automation_step(self.c, self.s))
        ran = [c.args for c in self.c.steward._run.call_args_list]
        self.assertEqual(ran[:len(AUTOMATION)], list(AUTOMATION))
        self.assertEqual(self.c.a['skills']['automation']['status'], 'applied_unverified')
        self.c.steward._run.reset_mock()
        self.assertIsNone(automation_step(self.c, self.s))
        self.c.steward._run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
