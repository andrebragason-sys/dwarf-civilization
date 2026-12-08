"""What the fort built and did since the chronicler's last page (0.96.3; the owner,
2026-12-08: "The chronicler is writing a lot of 'nothing new has reached me',
what is going on?").

The chronicler's pages are told from the saga's beats: deaths, births, moods,
arrivals and the game's own announcements. The fort's own work (a hall finished,
volunteers drilling, a memorial raised, a temple given to a god, the season's
reckoning) went only to the overseer's log, so in a quiet month the page had
nothing to tell: six of the year's pages began "nothing new has reached me"
while the guild floor, the second refuse pile and a great work were finished.
This reads those works from the event history, as plain sentences.
"""
import json
import re

KEEP = 14
TAIL_BYTES = 3_000_000  # The newest part of the history is enough.

ROOM_WORDS = [
    (r'^burial_hall$', 'the hall of the dead'), (r'^guild_streets$', "the guild floor's streets"),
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
    items = [short(n) for n in items if n][:most + 1]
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
        return '%s were given bedrooms of their own.' % names(get('given'))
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
    return None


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
