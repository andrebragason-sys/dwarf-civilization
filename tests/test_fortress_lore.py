import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_lore as lore
from fortress_lessons import Lessons
from fortress_scribe import Scribe
from fortress_story import Diary, Saga, WorldHistory

YEAR, SEASON = 403200, 100800

COUNCIL = {'expedition_leader': 'The dwarves want beds before anything else.',
           'militia_commander': 'A hatch over the stair first.',
           'bookkeeper': 'We have 40 drinks for 4 dwarves; brew.',
           'chief_mason': 'The quarry can wait a season.',
           'plan': 'Brew through the season and finish the beds.',
           'targets': {'drink_per_dwarf': 10, 'food_per_dwarf': 5, 'no_deaths': True, 'steps_to_finish': ['beds']}}


class Loop:
    def __init__(self, directory):
        self.directory, self.events = directory, []

    def event(self, kind, **fields):
        self.events.append((kind, fields))

    def save(self):
        pass


class Client:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(message=SimpleNamespace(content=answer if isinstance(answer, str) else json.dumps(answer)))


def person(unit_id, name, profession, age=40, first=(250, 0), **more):
    return {'id': unit_id, 'name': name, 'profession': profession, 'age': age, 'alive': True, 'beats': 0,
            'first_seen': list(first), 'traits': [], 'skills': [], 'kin': [], 'feelings': [], **more}


def snapshot(year=250, tick=100, citizens=4, drink=40, food=30):
    return {'save': 'region1', 'site': 7, 'year': year, 'tick': tick, 'citizens': citizens,
            'supplies': {'DRINK': drink, 'FOOD': food}, 'world_identity': {'world': 'Testworld'}}


class LoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        saga = Saga(self.directory)
        saga.data['fort_name'] = {'english': 'Testhold', 'native': 'Zon'}
        saga.data['cast'] = {
            '1': person(1, 'Urist Leader', 'Expedition Leader', age=61),
            '2': person(2, 'Sodel Books', 'Bookkeeper', age=80,
                        kin=[{'relation': 'SPOUSE', 'name': 'Urist Leader'}, {'relation': 'CHILD', 'name': 'Alath Small'}]),
            '3': person(3, 'Bembul Stone', 'Mason', traits=[{'name': 'ANGER_PROPENSITY', 'value': 99}]),
            '4': person(4, 'Alath Small', 'Dwarven Baby', age=0, first=(250, 150000))}
        saga.data['beats'] = [
            {'n': 1, 'kind': 'founding', 'year': 250, 'tick': 0, 'text': 'The overseer began watching 3 dwarves.', 'who': [1, 2, 3]},
            {'n': 2, 'kind': 'birth', 'year': 250, 'tick': 150000, 'text': 'Alath Small was born.', 'who': [4]}]
        saga.data['peak_citizens'] = 4
        self.client = Client([])
        self.c = SimpleNamespace(
            loop=Loop(self.directory), saga=saga, diary=Diary(self.directory), tell_story=True, dry_run=False,
            history=WorldHistory(self.directory / 'world-history.json'), lessons=Lessons(self.directory / 'lessons.json'),
            scribe=Scribe(self.directory), a={'skills': {}},
            steward=SimpleNamespace(model='test', client=lambda timeout=180: self.client))

    def test_the_charter_is_drawn_once_and_stays(self):
        first, new = lore.charter(self.c.saga, snapshot())
        again, newer = lore.charter(self.c.saga, snapshot(year=260))
        self.assertTrue(new and not newer)
        self.assertEqual(first, again)
        self.assertIn(first['name'], [c['name'] for c in lore.CHARTERS])
        self.assertIn(first['motto'], lore.charter_text(self.c.saga))

    def test_grudges_count_the_fallen_and_merge_repeated_lessons(self):
        history = {'fortresses': {
            'a': {'name': {'english': 'Archstone'}, 'fallen': True, 'first_year': 250, 'last_year': 250,
                  'epitaph': 'All 15 citizens died of thirst.'},
            'b': {'name': {'english': 'Aquagorges'}, 'fallen': True, 'first_year': 251, 'last_year': 251,
                  'epitaph': 'A mass death from thirst.'},
            'c': {'name': {'english': 'Phantomstandard'}, 'first_year': 251, 'last_year': 255}}}
        lessons = {'lessons': [
            {'text': 'Ensure at least one drink source is established before allowing dwarves to settle.', 'status': 'verified'},
            {'text': 'Secure at least one drink source before allowing dwarves to settle.', 'status': 'verified'},
            {'text': 'Start a quarry shaft only above solid ground.', 'status': 'verified'},
            {'text': 'Check every new room for ventilation.', 'status': 'unverified'}]}  # Held back (0.100.42).
        book = lore.book_of_grudges(history, lessons)
        self.assertEqual(book[0], '2 fortresses fell to thirst (Archstone, Aquagorges); none lasted more than 1 year.')
        self.assertEqual(book[1], 'Secure at least one drink source before allowing dwarves to settle. (learned 2 times)')
        self.assertEqual(len(book), 3)

    def test_followed_dwarves_are_officers_elders_and_the_first_child(self):
        added = lore.follow(self.c.saga, snapshot())
        reasons = {self.c.saga.data['cast'][key]['name']: note['why'] for key, note in self.c.saga.data['followed'].items()}
        self.assertEqual(reasons['Urist Leader'], 'leads the fortress')
        self.assertEqual(reasons['Sodel Books'], 'keeps the books and the stores')
        self.assertEqual(reasons['Alath Small'], 'the first child born here')
        self.assertEqual(reasons['Bembul Stone'], 'the strongest character in the hold')
        self.assertEqual(len(added), 4)
        self.assertEqual(lore.follow(self.c.saga, snapshot()), [])  # Nobody new to add.
        profile = [p for p in lore.followed_profiles(self.c.saga) if p['name'].startswith('Alath')][0]
        self.assertEqual(profile['their_story'], ['14 Malachite, year 250: Alath Small was born.'])

    def test_a_plan_is_graded_by_rule(self):
        plan = {'started': 250 * YEAR, 'targets': COUNCIL['targets']}
        good = lore.grade(plan, snapshot(drink=40, food=30), self.c.saga, {'beds': True})
        self.assertEqual((good['letter'], good['met'], good['of']), ('A', 4, 4))
        self.c.saga.data['cast']['3']['death'] = {'year': 250, 'tick': 500, 'cause': 'THIRST'}
        poor = lore.grade(plan, snapshot(tick=600, citizens=3, drink=3, food=30), self.c.saga, {'beds': False})
        self.assertEqual((poor['letter'], poor['met'], poor['of']), ('D', 1, 4))
        self.assertEqual(lore.grade(plan, snapshot(citizens=0), self.c.saga, {})['letter'], 'F')

    def test_council_each_season_then_grade_and_a_page_from_a_dwarf(self):
        lore.follow(self.c.saga, snapshot())
        self.client.answers = [COUNCIL, COUNCIL]
        message = lore.season_step(self.c, snapshot())
        self.assertIn('Council held', message)
        plan = self.c.a['lore']['plan']
        self.assertEqual(plan['targets']['steps_to_finish'], ['beds'])
        self.assertEqual(plan['council']['bookkeeper'], COUNCIL['bookkeeper'])
        self.assertEqual(self.client.calls[0]['messages'][1]['content'].count('Urist Leader'), 1)  # Officers are named.
        self.assertIsNone(lore.season_step(self.c, snapshot(tick=5000)))  # Same season: nothing to do.
        self.assertEqual(lore.planning_facts(self.c, snapshot(tick=5000))['season_plan'], COUNCIL['plan'])
        message = lore.season_step(self.c, snapshot(tick=SEASON + 10, drink=80))  # Summer begins.
        self.assertIn('earned a', message)
        graded = lore.plans(self.directory, 250, 0)
        self.assertEqual(len(graded), 1)
        self.assertEqual(graded[0]['grade']['letter'], 'B')  # Drink, food and no deaths met; beds not.
        self.assertEqual(self.c.a['lore']['last_grade']['grade'], 'B')
        pages = [r for r in self.c.scribe.waiting() if r['kind'] == 'voice']
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]['facts']['season_that_just_ended'], 'spring')
        # The writer gets the bookkeeper's reckoning, not the letter (fortress_inworld).
        self.assertNotIn('how_the_plan_was_graded', pages[0]['facts'])
        self.assertIn("bookkeeper's reckoning", pages[0]['facts']['how_the_plan_was_reckoned'])
        self.assertNotEqual(pages[0]['facts']['author']['name'], 'Alath Small the dwarven baby')  # Babies do not write.

    def test_a_council_that_fails_is_tried_once_more_and_never_blocks(self):
        self.client.answers = [RuntimeError('timed out'), 'not json', COUNCIL]
        self.assertIsNone(lore.season_step(self.c, snapshot()))
        self.assertIsNone(lore.season_step(self.c, snapshot(tick=1300)))
        self.assertIsNone(lore.season_step(self.c, snapshot(tick=2600)))  # Two tries a season, no more.
        self.assertEqual(len(self.client.calls), 2)
        self.assertIsNone(self.c.a['lore']['plan'])
        self.assertEqual([name for name, _ in self.c.loop.events], ['council_failed', 'council_failed'])

    def test_the_council_hears_a_reckoning_and_its_plan_keeps_no_numbers(self):
        self.client.answers = [{**COUNCIL, 'plan': 'Brew and finish the beds. Our targets are 5 drinks and 8 meals a dwarf.'}]
        self.c.a['lore'] = {'last_grade': {'season': 'winter of year 249', 'grade': 'F', 'plan_was': 'Dig.',
                                           'results': [{'met': True}, {'met': False}, {'met': False}, {'met': False}, {'met': False}]}}
        lore.season_step(self.c, snapshot())
        self.assertEqual(self.c.a['lore']['plan']['plan'], 'Brew and finish the beds.')
        facts = json.loads(self.client.calls[0]['messages'][1]['content'])
        self.assertNotIn('last_season_grade', facts)
        self.assertEqual(facts['last_season_reckoning']['reckoning'], "the bookkeeper's reckoning: one of the council's five promises kept")
        self.assertNotIn('grade', self.client.calls[0]['messages'][1]['content'].lower())

    def test_officers_who_only_give_their_names_are_not_a_council(self):
        self.client.answers = [{**COUNCIL, 'bookkeeper': 'Sodel Books'}]
        self.assertIsNone(lore.season_step(self.c, snapshot()))
        self.assertIsNone(self.c.a['lore']['plan'])
        self.assertEqual(self.c.loop.events[0][1]['error'], 'An officer said nothing')

    def test_a_dwarfs_facts_carry_their_dead_and_readable_feelings(self):
        cast = self.c.saga.data['cast']
        cast['4'].update(alive=False, death={'year': 250, 'tick': 151200, 'cause': 'BLEED'})
        cast['2']['feelings'] = [{'emotion': 'SELF_PITY', 'about': 'AdmireArrangedBuilding'}]
        profile = self.c.saga.profile(2)
        self.assertEqual(profile['kin'], ['spouse: Urist Leader', 'child: Alath Small (died 15 Malachite, year 250)'])
        cast['2']['kin'] = [{'relation': 'CHILD', 'name': 'Child %d' % i} for i in range(7)] + [{'relation': 'SPOUSE', 'name': 'Urist Leader'}]
        self.assertEqual(self.c.saga.profile(2)['kin'][0], 'spouse: Urist Leader')  # Never crowded out by children.
        cast['2']['kin'][-1]['relation'] = 'DECEASED_SPOUSE'
        self.assertEqual(self.c.saga.profile(2)['kin'][0], 'late spouse: Urist Leader')
        self.assertEqual(len(self.c.saga.profile(2)['kin']), 6)
        self.assertEqual(profile['recent_feelings'], ['self pity about admire arranged building'])
        import story_queue
        self.assertEqual(story_queue.feeling(profile['recent_feelings'][0]), 'self pity about admiring a well-arranged room')

    def test_scrolls_and_bound_books_are_written_works_not_artifacts(self):
        from fortress_story import MAJOR, artifact_beat
        scroll = artifact_beat({'name_english': 'Strange Models', 'description': '(«cuttlefish man parchment scroll»)'})
        codex = artifact_beat({'name_english': 'Study', 'description': '«Study (topazolite-bound codex)»'})
        totem = artifact_beat({'name_english': 'Feraldawn', 'description': 'dwarf skull totem'})
        self.assertEqual((scroll[0], codex[0], totem[0]), ('book', 'book', 'artifact'))
        self.assertNotIn('book', MAJOR)  # Told in the next diary entry, not in a dispatch of its own.
        self.assertEqual(totem[1], 'A new artifact appeared: Feraldawn (dwarf skull totem).')
        self.assertTrue(scroll[1].startswith('A new written work appeared: Strange Models'))

    def test_a_fight_is_one_beat_a_day_not_one_a_blow(self):
        from fortress_story import blow
        blows = ['The hunter strikes the dwarf mercenaries necromancer in the head with his iron pick and the injured part is cloven asunder!',
                 'The dwarf mercenaries necromancer misses the poet!', 'The dwarf mercenaries necromancer looks sick!',
                 'Thinir Atraistrul, Dwarf Mercenaries necromancer: This is my fight too.  This might require an answer.']
        for line in blows:
            self.assertTrue(blow(line), line)
        for line in ['An ambush!  Curse all friends of nature!', 'Thinir Atraistrul, Dwarf Mercenaries necromancer is visiting.',
                     'A vile force of darkness has arrived!', 'The dead walk.  Hide while you still can!']:
            self.assertFalse(blow(line), line)
        saga = self.c.saga
        cast = {'year': 250, 'tick': 3000, 'people': [dict(p) for p in saga.data['cast'].values()], 'artifacts': [], 'dead': []}
        reports = [{'year': 250, 'id': i, 'tick': 2000 + i, 'text': text} for i, text in enumerate(blows * 3)]
        reports.append({'year': 250, 'id': 99, 'tick': 2500, 'text': 'A necromancer has come with an army of the dead!'})
        new = saga.update(cast, {'reports': reports, 'supplies': {}})
        threats = [b['text'] for b in new if b['kind'] == 'threat']
        self.assertEqual(len(threats), 2)
        self.assertTrue(threats[0].startswith('Fighting in the fortress. The first report: The hunter strikes'))
        self.assertEqual(threats[1], 'A necromancer has come with an army of the dead!')

    def test_every_death_reaches_the_diary_and_a_plan_change_alone_waits_a_fortnight(self):
        from fortress_story import WEEK, YEAR as Y
        saga, diary = self.c.saga, self.c.diary
        snap = snapshot(tick=160000)
        saga.data['diary_cursor'] = saga.data['beats'][-1]['n']
        saga.data['last_entry_at'] = 250 * Y + 160000 - WEEK - 1
        self.assertIsNone(diary.due(saga, snap, True))  # Only the plan changed: not yet.
        saga.data['last_entry_at'] -= WEEK
        self.assertEqual(diary.due(saga, snap, True), 'entry')
        for i in range(15):
            saga.beat('threat', 250, 159000 + i, 'An ambush! %d' % i)
        saga.beat('death', 250, 158000, 'Bembul Stone the mason died.', [3])
        saga.data['beats'].sort(key=lambda b: b['tick'])
        for n, b in enumerate(saga.data['beats'], 1):
            b['n'] = n
        saga.data['diary_cursor'] = 2
        job = diary.prepare(saga, snap, 'dispatch', {})
        self.assertIn('Bembul Stone the mason died.', job['payload']['events_since_last_entry'])
        self.assertEqual(len(job['payload']['events_since_last_entry']), 11)

    def test_the_living_come_first_among_the_followed(self):
        lore.follow(self.c.saga, snapshot())
        self.c.saga.data['cast']['1'].update(alive=False, death={'year': 250, 'tick': 300000, 'cause': 'BLEED'})
        names = lambda rows: [p['name'].split(' the ')[0] for p in rows]
        self.assertEqual(names(lore.followed_profiles(self.c.saga))[-1], 'Urist Leader')  # The book: the dead last.
        diary = lore.story_extras(self.c, snapshot(tick=310000), 'entry')['followed_dwarves']
        self.assertNotIn('Urist Leader', names(diary))
        autumn = lore.story_extras(self.c, snapshot(), 'season', 250, 2)['followed_dwarves']
        self.assertIn('Urist Leader', names(autumn))  # Died that autumn: part of the chapter.
        spring = lore.story_extras(self.c, snapshot(), 'season', 250, 0)['followed_dwarves']
        self.assertNotIn('Urist Leader', names(spring))

    def test_a_moody_dwarf_says_what_he_is_making_and_waiting_for(self):
        from fortress_story import mood_words
        cast = self.c.saga.data['cast']
        cast['3'].update(mood='Secretive', mood_work={'started': True, 'job': 'StrangeMoodForge', 'gathered': 1, 'needs': []})
        self.assertEqual(self.c.saga.profile(3)['mood_work'], 'working at a forge, with everything gathered')
        cast['3']['mood_work']['needs'] = [{'item': 'BAR', 'material': 'IRON', 'quantity': 1}, {'item': 'SKIN_TANNED', 'quantity': 1}]
        self.assertEqual(self.c.saga.profile(3)['mood_work'], 'working at a forge; still waiting for: iron metal bars, leather')
        self.assertEqual(mood_words({'mood_work': {'started': False}}), 'has not yet claimed a workshop')
        self.assertNotIn('mood_work', self.c.saga.profile(1))  # Nobody else gets the field.

    def test_every_newcomer_in_an_entry_is_among_its_people(self):
        saga, diary = self.c.saga, self.c.diary
        for i in range(8):
            key = str(100 + i)
            saga.data['cast'][key] = person(100 + i, 'New %d' % i, 'Peasant')
            saga.beat('arrival', 250, 200000 + i, 'New %d the peasant joined the fortress.' % i, [100 + i])
        saga.data['diary_cursor'] = 2
        job = diary.prepare(saga, snapshot(tick=210000), 'entry', {})
        self.assertEqual(len(job['payload']['people_involved']), 8)

    def test_a_mood_that_has_ended_is_cleared(self):
        saga = self.c.saga
        saga.data['cast']['3'].update(mood='Secretive', mood_work={'started': True, 'job': 'StrangeMoodForge', 'needs': []})
        people = [{k: v for k, v in p.items() if k not in ('mood', 'mood_work')} for p in saga.data['cast'].values()]
        saga.update({'year': 250, 'tick': 5000, 'people': people, 'artifacts': [], 'dead': []}, {'supplies': {}})
        self.assertIsNone(saga.data['cast']['3']['mood'])
        self.assertNotIn('mood_work', saga.profile(3))

    def test_the_prophecy_is_made_once_and_judged_at_the_end(self):
        self.client.answers = [{'ending': 'thirst', 'years_from_now': 2, 'words': 'I expect the well to fail us.'}]
        self.c.saga.data['prophecy'] = lore.foretell(self.c, snapshot())
        self.assertEqual(self.c.saga.data['prophecy']['year'], 252)
        self.assertIsNone(lore.judge_prophecy(self.c.saga, snapshot(year=251)))
        for unit in self.c.saga.data['cast'].values():
            unit.update(alive=False, death={'year': 251, 'tick': 9, 'cause': 'THIRST'})
        outcome = lore.judge_prophecy(self.c.saga, snapshot(year=251, citizens=0))
        self.assertTrue(outcome['ending_right'])
        self.assertFalse(outcome['year_right'])
        self.assertIn('fell to thirst in year 251', outcome['text'])
        self.assertIsNone(lore.judge_prophecy(self.c.saga, snapshot(year=252, citizens=0)))  # Judged once.

    def test_a_fort_that_outlives_its_prophecy_is_told_so(self):
        self.c.saga.data['prophecy'] = {'ending': 'hunger', 'year': 251, 'words': '', 'made': [250, 0]}
        self.assertIn('outlived', lore.judge_prophecy(self.c.saga, snapshot(year=252))['text'])

    def test_every_death_gets_an_epitaph_and_a_place_on_the_wall(self):
        self.c.saga.data['cast']['3'].update(alive=False, death={'year': 250, 'tick': 2400, 'cause': 'THIRST', 'killer': None})
        self.assertEqual(lore.request_epitaphs(self.c), 1)
        self.assertEqual(lore.request_epitaphs(self.c), 0)  # Asked once.
        record = self.c.scribe.waiting()[0]
        self.assertEqual((record['id'], record['kind'], record['facts']['cause']), ('epitaph-3', 'epitaph', 'thirst'))
        lore.commit_story(self.c, record, 'He squared every block\n he was given.', 'Claude')
        wall = lore.obituaries(self.c.saga)
        self.assertEqual(wall[0]['epitaph'], 'He squared every block he was given.')
        self.assertEqual(wall[0]['died'], '3 Granite, year 250')

    def test_a_page_from_a_dwarf_joins_the_diary_under_their_name(self):
        record = {'kind': 'voice', 'job': {'kind': 'voice', 'year': 250, 'tick': 100900, 'author': 'Bembul Stone the mason',
                                           'payload': {'date': '1 Hematite, year 250'}}}
        self.assertIn('Bembul Stone', lore.commit_story(self.c, record, 'I cut stone all spring.', 'Claude'))
        entry = self.c.diary.entries()[0]
        self.assertEqual((entry['kind'], entry['author'], entry['text']), ('voice', 'Bembul Stone the mason', 'I cut stone all spring.'))

    def test_families_and_waves(self):
        family = lore.families(self.c.saga)
        self.assertEqual(len(family), 1)
        self.assertEqual([p['name'] for p in family[0]['couple']], ['Sodel Books', 'Urist Leader'])
        self.assertEqual((family[0]['bond'], [c['name'] for c in family[0]['children']]), ('married', ['Alath Small']))
        arrivals = lore.waves(self.c.saga)
        self.assertEqual([(w['when'], w['count']) for w in arrivals], [('spring of year 250', 3), ('summer of year 250', 1)])
        self.assertTrue(arrivals[0]['founders'])

    def test_story_extras_differ_for_diary_and_chapter(self):
        lore.charter(self.c.saga, snapshot())
        lore.follow(self.c.saga, snapshot())
        self.c.a['lore'] = {'plan': {'index': 250 * 4, 'council': COUNCIL, 'plan': COUNCIL['plan'], 'targets': COUNCIL['targets']}}
        diary = lore.story_extras(self.c, snapshot(), 'entry')
        self.assertEqual(len(diary['followed_dwarves']), 3)
        self.assertEqual(diary['council_this_season']['plan'], COUNCIL['plan'])
        self.assertNotIn('arrivals_this_period', diary)
        chapter = lore.story_extras(self.c, snapshot(), 'season', 250, 1)
        self.assertEqual(chapter['arrivals_this_period'][0]['names'], ['Alath Small'])
        self.assertEqual(len(chapter['followed_dwarves']), 4)

    def test_the_service_survives_a_failing_part_and_writes_the_book(self):
        self.client.answers = [RuntimeError('model busy'), COUNCIL]  # Prophecy fails; the council still meets.
        self.c.steward._run = lambda *args: 'no receipt here'  # The world observation fails too.
        message = lore.step(self.c, snapshot())
        self.assertIn('Charter adopted', message)
        self.assertIn('Council held', message)
        failed = [fields['part'] for name, fields in self.c.loop.events if name == 'lore_failed']
        self.assertEqual(failed, ['prophecy', 'world'])
        page = (self.directory / 'book.html').read_text(encoding='utf-8')
        for expected in ('The book of Testhold', 'leads the fortress', 'Brew through the season', 'Sodel Books &amp; Urist Leader'):
            self.assertIn(expected, page)
        calls = len(self.client.calls)
        lore.step(self.c, snapshot(tick=200))  # A failed part waits ten minutes before it is tried again.
        self.assertEqual(len(self.client.calls), calls)

    def test_world_observation_is_read_once_a_year_and_shown(self):
        receipts = {'legends': 'LORE_RESULT:' + json.dumps({
            'status': 'observed', 'world_name': 'The Testworld', 'failed_fields': {},
            'civilization': {'name': 'The Guilds of Testing', 'native': 'Zon Ber'}, 'rulers': {},
            'wars': [{'name': 'The War of Tests', 'started': 240, 'our_side': 'defender',
                      'attackers': ['The Bad Hand (goblins)'], 'defenders': ['The Guilds of Testing (dwarves)']}]}),
            'art': 'ART_RESULT:' + json.dumps({'status': 'observed', 'failed_fields': {}, 'engravings': [
                {'quality': 'masterful', 'artist': 'Bembul Stone', 'image': {'title': 'The Square Block', 'shows': ['dwarf', 'square']}}]})}
        ran = []

        def run(kind, code):
            ran.append('legends' if 'LORE_RESULT' in code else 'art')
            return receipts[ran[-1]]
        self.c.steward._run = run
        lore.observe_world(self.c, snapshot())
        lore.observe_world(self.c, snapshot(tick=5000))
        self.assertEqual(ran, ['legends', 'art'])
        lore.observe_world(self.c, snapshot(tick=SEASON + 1))
        self.assertEqual(ran, ['legends', 'art', 'art'])  # Engravings each season; history once a year.
        self.assertEqual(lore.world_lore(self.directory)['wars'][0]['name'], 'The War of Tests')
        self.assertNotIn('rulers', lore.world_lore(self.directory))  # An empty Lua table is nothing.
        from fortress_book import render
        self.c.saga.save()
        page = render(self.directory).read_text(encoding='utf-8')
        self.assertIn('The War of Tests', page)
        self.assertIn('a masterful engraving by Bembul Stone, showing dwarf, square', page)


if __name__ == '__main__':
    unittest.main()
