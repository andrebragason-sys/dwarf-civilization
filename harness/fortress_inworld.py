"""Story facts in the fortress's own terms.

The harness measures stores in exact counts and judges the council's season plan
with a school-style letter. Neither belongs in a dwarf's diary. Before a story
request reaches a writer (Claude or the local model), `in_world(facts)`:

  - replaces drink and food counts with how they would be spoken of in the fort
    ("enough to see out the season", "the larders are thin"), judged per dwarf;
  - adds the food stores wherever only drink was given, from the saga's latest count;
  - replaces the plan's letter grade with the bookkeeper's reckoning
    ("two of the council's four promises kept");
  - rewrites targets like "at least 5 drinks per dwarf" in the same words;
  - turns stocks_over_time into dated words and a direction (rising, falling).

Citizen counts stay as numbers: a dwarf knows how many share the halls.
It is safe to call more than once on the same facts.
"""
import json
from pathlib import Path
import re

YEAR_TICKS = 403200
MONTHS = ['Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
          'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian']
NUMBER_WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']

# Per dwarf. A dwarf drinks roughly every week or two and eats less often.
DRINK = [(0, 'the casks are dry'),
         (1, 'the last casks are nearly empty; not a mug apiece'),
         (3, 'drink is running low: a week or two at most'),
         (6, 'drink is thin: enough for a few weeks, not a season'),
         (12, 'enough drink to see out the season'),
         (25, 'the cellars are well stocked'),
         (None, 'the cellars are full: drink enough for the year')]
FOOD = [(0, 'the larders are bare'),
        (1, 'the larders are nearly bare; not a meal apiece'),
        (3, 'food is running low: a week or two of meals'),
        (6, 'the larders are thin: enough for some weeks, not a season'),
        (12, 'enough food to see out the season'),
        (25, 'the larders are well stocked'),
        (None, 'the larders are full: food enough for the year')]
RECKONING = {'A': "every one of the council's promises was kept",
             'B': "most of the council's promises were kept",
             'C': "the council kept some of its promises and broke others",
             'D': "most of the council's promises were broken",
             'F': "every one of the council's promises was broken"}
NOTE = ('Stores and the council\'s plan are given in the fort\'s own words; tell them that way. '
        'No letter grades and no exact drink or food counts in the story.')


def words(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else str(n)


def scale(table, amount, people):
    try:
        amount, people = float(amount), max(1.0, float(people or 1))
    except (TypeError, ValueError):
        return amount
    if amount <= 0:
        return table[0][1]
    share = amount / people
    for limit, phrase in table[1:]:
        if limit is None or share < limit:
            return phrase
    return table[-1][1]


def per_dwarf(table, share):
    return scale(table, share, 1)


def date(year, tick):
    try:
        tick = int(tick)
        return '%d %s, year %s' % (tick % 33600 // 1200 + 1, MONTHS[min(tick // 33600, 11)], year)
    except (TypeError, ValueError):
        return ''


def reckoning(letter, results=None):
    """The bookkeeper's reckoning of a season plan, instead of a letter grade."""
    if isinstance(results, list) and results:
        met = sum(1 for r in results if isinstance(r, dict) and r.get('met'))
        of = len(results)
        if met == of:
            return "the bookkeeper's reckoning: all %s of the council's promises kept" % words(of)
        if met == 0:
            return "the bookkeeper's reckoning: not one of the council's %s promises kept" % words(of)
        return "the bookkeeper's reckoning: %s of the council's %s promises kept" % (words(met), words(of))
    letter = str(letter or '').strip().upper()[:1]
    return "the bookkeeper's reckoning: " + RECKONING[letter] if letter in RECKONING else letter


def target(text):
    """'at least 5 drinks per dwarf' -> 'drink enough for every dwarf'."""
    if not isinstance(text, str):
        return text
    text = re.sub(r'at least [\d.]+ drinks? (?:per|a|for each) dwarf', 'drink laid by for every dwarf', text)
    text = re.sub(r'at least [\d.]+ (?:food|meals?) (?:per|a|for each) dwarf', 'food laid by for every dwarf', text)
    return text


def judged(rows):
    out = []
    for r in rows:
        if not isinstance(r, dict):
            out.append(r)
            continue
        r = dict(r)
        t = str(r.get('target') or '')
        if isinstance(r.get('actual'), (int, float)):
            if 'drink' in t:
                r['actual'] = per_dwarf(DRINK, r['actual'])
            elif 'food' in t or 'meal' in t:
                r['actual'] = per_dwarf(FOOD, r['actual'])
        r['target'] = target(r.get('target'))
        if 'met' in r:
            if r['met'] is False and isinstance(r.get('actual'), str) and ('drink' in t or 'food' in t or 'meal' in t):
                r['actual'] += ', short of what the council promised'
            r['met'] = 'kept' if r['met'] else 'broken'
        out.append(r)
    return out


def trend(rows, key, people_key='citizens'):
    vals = [(r.get(key), r.get(people_key)) for r in rows if isinstance(r.get(key), (int, float))]
    if len(vals) < 2:
        return None
    first = vals[0][0] / max(1, vals[0][1] or 1)
    last = vals[-1][0] / max(1, vals[-1][1] or 1)
    if last > first * 1.15:
        return 'rising'
    if last < first * 0.85:
        return 'falling'
    return 'holding steady'


def stores_over_time(rows):
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        row = {'when': date(r.get('year'), r.get('tick')) or r.get('when')}
        if r.get('citizens') is not None:
            row['citizens'] = r['citizens']
        if isinstance(r.get('drink'), (int, float)):
            row['drink'] = scale(DRINK, r['drink'], r.get('citizens'))
        elif r.get('drink'):
            row['drink'] = r['drink']
        if isinstance(r.get('food'), (int, float)):
            row['food'] = scale(FOOD, r['food'], r.get('citizens'))
        elif r.get('food'):
            row['food'] = r['food']
        out.append(row)
    summary = {'drink': trend(rows, 'drink'), 'food': trend(rows, 'food')}
    return out, {k: v for k, v in summary.items() if v}


def convert(value, people, latest, top=False):
    if isinstance(value, list):
        return [convert(v, people, latest) for v in value]
    if not isinstance(value, dict):
        return value
    people = value.get('citizens') if isinstance(value.get('citizens'), (int, float)) else people
    out = {}
    for key, v in value.items():
        if key in ('drink', 'drinks') and isinstance(v, (int, float)):
            out['drink'] = scale(DRINK, v, people)
        elif key == 'food' and isinstance(v, (int, float)):
            out['food'] = scale(FOOD, v, people)
        elif key in ('stocks_over_time', 'stock_log') and isinstance(v, list):
            rows, direction = stores_over_time(v)
            out['stores_over_time'] = rows
            if direction:
                out['stores_were'] = direction
        elif key in ('grade', 'how_the_plan_was_graded') and isinstance(v, str) and re.fullmatch(r'[A-F][+-]?', v.strip()):
            out['reckoning' if key == 'grade' else 'how_the_plan_was_reckoned'] = reckoning(v, value.get('how_it_was_judged'))
        elif key == 'grade' and isinstance(v, dict) and v.get('letter'):
            out['reckoning'] = reckoning(v.get('letter'), v.get('results'))
        elif key == 'last_season_grade' and isinstance(v, dict):
            g = v.get('grade')
            letter = g.get('letter') if isinstance(g, dict) else g
            out['last_season_reckoning'] = {'season': v.get('season'),
                                            'reckoning': reckoning(letter, v.get('results') or (g.get('results') if isinstance(g, dict) else None))}
        elif key in ('how_it_was_judged', 'results') and isinstance(v, list):
            out[key] = judged(v)
        elif key in ('target', 'targets') and isinstance(v, (str, list)):
            out[key] = [target(t) for t in v] if isinstance(v, list) else target(v)
        else:
            out[key] = convert(v, people, latest)
    if top and latest and 'drink' in out and 'food' not in out and isinstance(latest.get('food'), (int, float)):
        out['food'] = scale(FOOD, latest['food'], people or latest.get('citizens'))
    return out


def latest_stores(fort_folder):
    """The saga's newest stock count (drink, food, citizens) for a fort folder, or None."""
    try:
        saga = json.loads((Path(fort_folder) / 'saga.json').read_text(encoding='utf-8'))
        rows = [r for r in saga.get('stock_log') or [] if isinstance(r, dict)]
        return rows[-1] if rows else None
    except (OSError, ValueError):
        return None


def in_world(facts, fort_folder=None):
    if not isinstance(facts, dict) or facts.get('note_on_stores'):
        return facts
    people = facts.get('citizens') if isinstance(facts.get('citizens'), (int, float)) else None
    latest = latest_stores(fort_folder) if fort_folder else None
    if people is None and latest:
        people = latest.get('citizens')
    out = convert(facts, people, latest, top=True)
    out['note_on_stores'] = NOTE
    return out
