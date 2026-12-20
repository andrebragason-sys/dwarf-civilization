"""What the fort built and did since the chronicler's last page (0.96.3; the owner,
2026-12-08: "The chronicler is writing a lot of 'nothing new has reached me',
what is going on?").

The chronicler's pages are told from the saga's beats: deaths, births, moods,
arrivals and the game's own announcements. The fort's own work (a hall finished,
volunteers drilling, a memorial raised, a temple given to a god, the season's
reckoning) went only to the overseer's log, so in a quiet month the page had
nothing to tell: six of the year's pages began "nothing new has reached me"
while the guild floor, the second refuse pile and a great work were finished.
This reads those works from the event history, as plain sentences; since
0.97.0 `fortress_reports` turns them into beats every two minutes, so they reach
every page (the diary, the season's chapter, the year's chronicle).
"""
import json
import re

KEEP = 14
TAIL_BYTES = 3_000_000  # The newest part of the history is enough.

ROOM_WORDS = [
    (r'^burial_hall$', 'the hall of the dead'), (r'^drill_hall$', 'the drill hall'),
    (r'^cavern_way$', "the way down to the cavern's floor"), (r'^guild_streets$', "the guild floor's streets"),
    (r'^civic_streets$', "the civic floor's streets"), (r'^civic_jail$', 'the jail'),
    (r'^civic_dump\d*$', 'a refuse stockpile'), (r'^civic_guild\d+$', 'a guildhall'),
    (r'^city_streets\d+$', 'streets of the grand city'), (r'^city_homes\d+$', 'homes in the grand city'),
    (r'^city_store\d+$', 'storerooms in the grand city'), (r'^city_shops\d+$', 'workshops in the grand city'),
    (r'^city_rulers\d+$', "rooms for the city's rulers"), (r'^city_(library|tavern|temple|hospital)$', "the city's \\1"),
    (r'^great_streets$', "the great works' streets"), (r'^great\d+$', 'a great work'),
    (r'^homes\d+$', 'homes'), (r'^farm\d+$', 'a farm plot'), (r'^mine\d+$', 'a mine level'),
    (r'^dorm\d*$', 'a dormitory'), (r'^hall\d+$', 'a hall'), (r'^lower\w*$', 'a deep hall'),
    (r'^deep\w*$', 'a deep shaft'), (r'^prospect_\w$', "a prospector's tunnel"), (r'^array\d+$', 'a workshop row'),
]


def room_words(name):
    for pattern, words in ROOM_WORDS:
        if re.match(pattern, name or ''):
            return re.sub(pattern, words, name)
    return (name or 'a room').replace('_', ' ').rstrip('0123456789 ')


def short(name):
    """'Tobul Sashasbomrek "Rushedwhip", Planter' -> 'Tobul Sashasbomrek'."""
    return re.split(r' "|,', str(name))[0].strip()


def names(items, most=4):
    # Names written before 0.96.3 lost their accents to the wrong encoding ('\ufffd'):
    # such a name is left out rather than told misspelt.
    items = [short(n) for n in items if n and '\ufffd' not in str(n)][:most + 1] or ['some dwarves']
    if len(items) > most:
        return ', '.join(items[:most]) + ' and others'
    return ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else (items[0] if items else '')


def sentence(row):
    """One event as a plain sentence, or None for the ones a page does not need."""
    kind, get = row.get('event'), row.get
    if kind == 'room_progress' and get('status') == 'done':
        return 'Finished: %s.' % room_words(get('room'))
    if kind == 'room_progress' and get('status') == 'furnishing':
        return 'Dug out and now being furnished: %s.' % room_words(get('room'))
    if kind == 'suspects_noted' and isinstance(get('suspects'), list) and get('suspects'):
        # The sheriff's ledger (0.100.5): only what anyone could see, never who they truly are.
        rows = [s_ for s_ in get('suspects') if isinstance(s_, dict) and s_.get('name')][:4]
        return 'The sheriff\'s ledger noted ' + '; '.join(
            '%s, %s: %s%s' % (s_['name'].split(',')[0], (s_.get('profession') or 'a visitor').lower(), ', '.join(s_.get('tells') or []),
                              (' (noticed by %s)' % ' and '.join(s_['noticed_by'][:2])) if s_.get('noticed_by') else '')
            for s_ in rows) + '.'
    if kind == 'interrogation_report' and get('subject'):
        said = ' '.join(get('details') or [])
        return '%s questioned %s. %s' % ((get('officer') or 'The captain of the guard').split(',')[0], get('subject'), said)
    if kind == 'jail_floor_chosen' and get('z'):
        return 'The jail was given a floor of its own, away from every other hall.'
    if kind == 'volunteers_joined' and get('names'):
        return '%s joined the volunteers to drill, longing for training or a fight.' % names(get('names'))
    if kind == 'reserve_called_up' and get('names'):
        return '%s, who had drilled with the volunteers, joined the fighting squads.' % names(get('names'))
    if kind == 'rota_turn_over' and get('names'):
        return '%s went back to the picks and stills: their turn to drill was over.' % names(get('names'))
    if kind == 'soldiers_discharged' and get('names'):
        return '%s left the squads, too unhappy to drill.' % names(get('names'))
    if kind == 'memorial_placed' and get('name'):
        return 'A memorial slab to %s was set up in the hall of the dead.' % get('name')
    if kind == 'temple_dedicated' and get('god'):
        return 'The temple %s was given to %s, for %s worshippers.' % (get('temple'), get('god'), get('worshippers'))
    if kind == 'great_work_chosen' and get('label'):
        return 'The council chose a great work: %s.' % get('label')
    if kind == 'charter_renewed':
        new = get('charter') or {}
        return 'The charter %s was kept for five years; the council chose a new one, %s: "%s"' % (
            get('kept'), new.get('name'), new.get('motto'))
    if kind == 'season_graded' and isinstance(get('grade'), dict):
        g = get('grade')
        return 'The bookkeeper reckoned %s: %s of %s of the plan\'s targets met.' % (get('season'), g.get('met'), g.get('of'))
    if kind == 'council_held' and get('plan'):
        return 'The council met for the season. The plan: %s' % get('plan')
    if kind == 'caravan_arrived':
        return 'A caravan came to trade.'
    if kind == 'books_first' and get('what'):
        return 'The scribes have their first %s.' % str(get('what')).replace('_', ' ')
    if kind == 'books_season' and get('works'):
        return 'The libraries hold %s written works, with %s scholars.' % (get('works'), get('scholars'))
    if kind == 'housing' and get('given'):
        return '%s %s given a bedroom of their own.' % (names(get('given')), 'was' if len(get('given')) == 1 else 'were')
    if kind == 'squads_made' and get('count'):
        return '%s more squad%s formed.' % (get('count'), '' if get('count') == 1 else 's')
    if kind == 'militia_commander_appointed' and get('name'):
        return '%s became the militia commander.' % short(get('name'))
    if kind == 'miners_added' and get('added'):
        return '%s took up a pick.' % names([a.get('name') for a in get('added') if isinstance(a, dict)])
    if kind == 'squad_kit_counted' and get('in_iron') is not None:
        return '%s soldiers wore a full kit of iron.' % get('in_iron')
    if kind == 'dwarves_followed' and get('names'):
        return 'The chronicle began to follow %s.' % names(get('names'))
    # 0.97.0: everything else that could make a story.
    threats = get('threats') if isinstance(get('threats'), list) else []
    def foes(most=3):
        return listing_foes(threats, most)
    if kind == 'threat_seen' and threats:
        return 'Enemies were seen: %s.' % foes()
    if kind == 'threat_over':
        return 'The enemies were gone; the alarm was cleared.'
    if kind == 'threat_answered' and get('stance'):
        words = {'hold_inside': 'everyone stays inside behind the hatch', 'fight': 'the squads go out to meet them',
                 'fight_if_strong': 'the squads fight unless outnumbered'}.get(get('stance'), get('stance'))
        return 'The war council answered the threat: %s. %s' % (words, get('reason') or '')
    if kind == 'threat_shut_out' and threats:
        return '%s, where no dwarf can reach; the seal stays shut.' % ('Seen beyond the locked hatch: ' + foes())
    if kind == 'outnumbered':
        return 'The squads were outnumbered (%s ready against %s) and were called back inside.' % (get('ready'), get('threats'))
    if kind == 'squads_sent':
        return 'The squads went out to fight (%s ready against %s).' % (get('ready'), get('threats'))
    if kind == 'gate_locked':
        return 'The hatch over the entrance was locked.'
    if kind == 'captains_appointed' and get('names'):
        return '%s became militia captain%s.' % (names(get('names')), '' if len(get('names')) == 1 else 's')
    if kind == 'captains_relieved' and get('names'):
        return '%s %s relieved of the captaincy and kept as soldiers.' % (names(get('names')), 'was' if len(get('names')) == 1 else 'were')
    if kind == 'cursed_dwarf_sent_away' and get('name'):
        return '%s, carrying a were-beast\'s curse, was sent away from the fort.' % short(get('name'))
    if kind == 'petitions_accepted' and isinstance(get('accepted'), list) and get('accepted'):
        return '%d petition%s accepted (%s).' % (len(get('accepted')), ' was' if len(get('accepted')) == 1 else 's were', ', '.join(sorted({
            '%s to %s' % (str(a.get('kind')).lower(), str(a.get('reason')).replace('_', ' ')) for a in get('accepted')
            if isinstance(a, dict)}))[:200])
    if kind == 'halls_staffed' and isinstance(get('added'), list) and get('added'):
        return '%s took up posts in %s.' % (names([a.get('name') for a in get('added') if isinstance(a, dict)]),
                                            ', '.join(sorted({str(a.get('hall')) for a in get('added') if isinstance(a, dict)}))[:120])
    if kind == 'medical_staff' and isinstance(get('added'), list) and get('added'):
        return '%s began to work in the hospital.' % names([a.get('name') for a in get('added') if isinstance(a, dict)])
    if kind == 'medical_waiting' and isinstance(get('needs'), dict):
        return '%s wounded waited to be seen by a doctor.' % (get('needs').get('rq_diagnosis') or 0)
    if kind == 'brewers_added' and get('added'):
        return '%s took up brewing.' % names(get('added'))
    if kind == 'offices_filled' and isinstance(get('assigned'), list) and get('assigned'):
        return '%s took office.' % names([a.get('name') for a in get('assigned') if isinstance(a, dict)])
    if kind == 'character_followed' and isinstance(get('person'), dict):
        person = get('person')
        return 'The chronicle began to follow %s: %s.' % (short(person.get('name')), person.get('kind') or person.get('reason') or 'something out of the ordinary')
    if kind == 'followed_news' and get('person'):
        return 'News of %s: %s.' % (short(get('person')), get('reason') or get('news') or 'seen again')
    if kind == 'dwarves_miserable' and get('names'):
        return '%s %s miserable.' % (names(get('names')), 'was' if len(get('names')) == 1 else 'were')
    if kind == 'food_focus' and get('reason'):
        return 'The kitchens and farms: %s (%s).' % (str(get('mode')).replace('_', ' '), get('reason'))
    if kind == 'thirst_emergency' and get('active'):
        return 'Drink ran short: a thirst emergency was declared.'
    if kind == 'population_cap_set':
        return 'The fort opened its gates to more migrants.'
    if kind == 'city_site' and isinstance(get('site'), dict):
        return 'A site was chosen for the grand city, %s levels deep.' % len(get('site').get('levels') or [])
    if kind == 'city_style' and isinstance(get('style'), dict):
        return 'The plan of the grand city was set: a %s plan around its %s.' % (get('style').get('plan'), get('style').get('heart'))
    if kind == 'guildhall_planned' and get('guilds'):
        return 'Guildhalls were planned for the %s.' % listing_words([str(g).lower().replace('_', ' ') + 's' for g in get('guilds')])
    if kind == 'prophecy_made' and isinstance(get('prophecy'), dict):
        return 'The overseer foretold the end of the fort: %s.' % get('prophecy').get('words')
    if kind == 'charter_adopted' and isinstance(get('charter'), dict):
        return 'The fort took its charter, %s: "%s"' % (get('charter').get('name'), get('charter').get('motto'))
    if kind == 'charter_checked':
        return 'The charter %s %s at the season\'s turn (%s seasons in a row).' % (
            get('charter'), 'held' if get('held') else 'was broken', get('kept_seasons'))
    if kind == 'delve_campaign':
        return 'The dwarves were called to delve deeper: %s more level%s, after gems and ore.' % (
            get('levels'), '' if get('levels') == 1 else 's')
    if kind == 'cavern_floor_seen':
        return "The cavern's ground floor was seen at last, and a way down to it was planned."
    if kind == 'deep_shaft_moved':
        return 'The deep shaft met open ground; a new one was begun further off.'
    if kind == 'trade_screen' and isinstance(get('result'), dict) and get('result').get('traded'):
        return 'The broker traded with the caravan.'
    if kind == 'ladder_rung_passed' and get('rung'):
        return 'The fort passed a milestone: %s.' % str(get('rung')).replace('_', ' ')
    if kind in ('uniforms_issued', 'iron_uniform_issued') and get('count'):
        return '%s soldiers were given %s.' % (get('count'), 'iron to wear' if kind == 'iron_uniform_issued' else 'arms')
    if kind == 'squad_training_started':
        return 'The squads began to train in the barracks.'
    if kind == 'trade_depot_built':
        return 'The trade depot was built.'
    if kind == 'farm_plot_placed':
        return 'A farm plot was laid out underground.'
    if kind == 'quarry_started':
        return 'A quarry was begun.'
    if kind == 'lessons_review' and get('lessons'):
        return 'The overseer took a lesson from the year: %s' % get('lessons')[0]
    if kind == 'refuse_unforbidden' and (get('count') or 0) >= 100:
        return '%s things left on old battlefields were gathered in.' % get('count')
    if kind == 'workshop_array_planned':
        return 'A row of workshops was planned for when the fort grows.'
    if kind == 'well_progress' and get('status') == 'working':
        return 'The underground well began to give water.'
    if kind == 'faith_dedicated' and get('god'):
        return 'A temple was given to %s.' % get('god')
    if isinstance(kind, str) and ':' in kind and get('caption'):  # A picture taken (0.82.0).
        return 'A picture was made: %s' % get('caption')
    return None


def listing_foes(threats, most=3):
    counts = {}
    for t in threats:
        if isinstance(t, dict):
            name = short(t.get('name')) if t.get('kind') in ('great beast', 'night creature') else str(t.get('kind'))
            counts[name] = counts.get(name, 0) + 1
    words = ['%d %ss' % (n, k) if n > 1 and k in ('invader', 'undead') else k for k, n in counts.items()]
    return listing_words(words[:most] + (['and others'] if len(words) > most else []))


def listing_words(items):
    items = [i for i in items if i]
    return ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else (items[0] if items else '')


def read_tail(path):
    try:
        with path.open('rb') as handle:
            handle.seek(0, 2)
            size = handle.tell()
            handle.seek(max(0, size - TAIL_BYTES))
            data = handle.read().decode('utf-8', 'replace')
    except OSError:
        return []
    rows = []
    for line in data.splitlines()[1:] if size > TAIL_BYTES else data.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def last_page_time(directory):
    """When the chronicler last wrote a page (real time), or 0."""
    try:
        with (directory / 'diary.jsonl').open('rb') as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - 200_000))
            lines = handle.read().decode('utf-8', 'replace').splitlines()
        for line in reversed(lines):
            try:
                return float(json.loads(line).get('written_at') or 0)
            except ValueError:
                continue
    except OSError:
        pass
    return 0


def works(directory, since=None, keep=KEEP):
    """The fort's works since `since` (real time; the last page when None), as sentences."""
    since = last_page_time(directory) if since is None else since
    out = []
    for row in read_tail(directory / 'history.jsonl'):
        if (row.get('time') or 0) <= since:
            continue
        try:
            text = sentence(row)
        except Exception:
            text = None
        if text and text not in out:
            out.append(text)
    return out[-keep:]
