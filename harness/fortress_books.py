"""Books and scholars (0.77.0; owner, 2026-12-07 21:55: "make rules for books
and scholars, and make sure libraries get bookcases and chests").

What a library needs, from the game's own rules (Dwarf Fortress wiki, Library):
bookcases for the written works, chests for blank quires and scrolls, tables
and chairs to write at, and scholars (a scribe or two copies). Scholars write
only on blank quires or scrolls kept in the library's chests.

The fort had 86 books, no bookcases, no paper and no paper trade. Rules:

  - every library is planned with bookcases along its walls and chests for
    paper (fortress_rooms, fortress_city, the grand library); bookcases are
    made of stone at the mason's when a library waits for them;
  - paper: no stone here makes lime for parchment, so paper comes from plants:
    pig tails (an underground crop, also good for thread) are kept growing by
    autofarm, ground to slurry at the quern, pressed to sheets at a screw
    press (built beside the quern), and made into quires at the craftsdwarf's;
  - each library is told to keep `paper_for` blank quires and scrolls (two a
    scholar, at least five) and the quires are made to match;
  - two dwarves may make paper and two may bind books (not soldiers, nobles
    or miners);
  - the scholars and scribes themselves are placed by fortress_staff.

Once a game day; the log tells when the first bookcases stand, when the first
paper is made, and each season how many works the fort has written.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'books.lua').read_text(encoding='utf-8')
DAY = 1200
SEASON = 100800
PAPER_PLANTS = ['GRASS_TAIL_PIG', 'PAPYRUS_SEDGE', 'FLAX', 'JUTE', 'HEMP', 'COTTON', 'RAMIE', 'KENAF', 'REED_ROPE']
PIGTAIL_KEEP = 30  # Pig tails autofarm keeps in store (for paper and thread).
CREW = 2           # Dwarves who may make paper, and who may bind books.


def paper_for(state):
    """Blank quires and scrolls each library keeps: two a scholar, at least five."""
    libraries = state.get('libraries') or []
    scholars = max((l.get('scholars') or 0) for l in libraries) if libraries else 0
    return max(5, 2 * scholars)


def read(steward, snapshot, act, paper=None, pigtail=None):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'paper_plants': PAPER_PLANTS,
               'crew': CREW}
    if paper:
        payload['paper'] = paper
    if pigtail:
        payload['pigtail'] = pigtail
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'BOOKS_RESULT:' not in output:
        raise RuntimeError('No books receipt')
    result = json.JSONDecoder().raw_decode(output.split('BOOKS_RESULT:', 1)[1].lstrip())[0]
    for key in ('libraries', 'added'):
        if result.get(key) == {}:
            result[key] = []
    return result


def wants(controller):
    """Workshop jobs for the paper trade, from the last reading (direct_jobs names)."""
    state = ((controller.a.get('skills') or {}).get('books') or {}).get('last') or {}
    if not state.get('libraries'):
        return {}
    want = {}
    libraries = len(state['libraries'])
    from fortress_charter import factor  # A charter of learning keeps twice the paper (0.96.0).
    target = int(paper_for(state) * factor(controller, 'paper')) * libraries   # Blank quires the libraries should hold between them.
    blank = (state.get('blank_quires') or 0) + (state.get('blank_scrolls') or 0)
    sheets, slurry, plants = state.get('sheets') or 0, state.get('slurry') or 0, state.get('paper_plants') or 0
    if blank < target and sheets:
        want['quire'] = min(sheets, 3, target - blank)
    if slurry and state.get('screw_press'):
        want['paper'] = min(slurry, 3)
    if plants and state.get('quern') and blank + sheets + slurry < target:
        want['slurry'] = min(plants, 3)
    return want


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('books', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    last = memory.get('last') or {}
    pigtail = None if memory.get('pigtail_set') == PIGTAIL_KEEP else PIGTAIL_KEEP
    from fortress_charter import factor
    paper = int((paper_for(last) if last else 5) * factor(controller, 'paper'))
    try:
        state = read(controller.steward, snapshot, act=True, paper=paper, pigtail=pigtail)
    except Exception as exc:
        controller.loop.event('books_failed', error=str(exc))
        return None
    if state.get('pigtail_set'):
        memory['pigtail_set'] = state['pigtail_set']
    memory['last'] = state
    messages = []
    if state.get('added'):
        controller.loop.event('paper_crew', added=state['added'])
        messages.append('Books: %s may now %s.' % (
            ', '.join('%s (%s)' % (a['name'].split(',')[0], 'make paper' if a['labor'] == 'PAPERMAKING' else 'bind books')
                      for a in state['added'][:4]), 'make paper and bind books'))
    firsts = memory.setdefault('firsts', {})
    for key, text in (('bookcases', 'the first bookcases stand in the libraries'),
                      ('sheets', 'the first paper is pressed from pig tails'),
                      ('blank_quires', 'the first blank quires wait in the library chests')):
        if state.get(key) and not firsts.get(key):
            firsts[key] = now
            controller.loop.event('books_first', what=key)
            messages.append('Books: %s.' % text)
    season = now // SEASON
    if memory.get('season') != season:
        memory['season'] = season
        before = memory.get('works_at_season')
        memory['works_at_season'] = state.get('works', 0)
        controller.loop.event('books_season', works=state.get('works'), scholars=state.get('scholars'),
                              bookcases=state.get('bookcases'), blank=state.get('blank_quires'))
        if before is not None:
            messages.append('Books: %d written works in the fort (%+d this season), %d scholars, %d bookcases, '
                            '%d blank quires.' % (state.get('works', 0), state.get('works', 0) - before,
                                                   state.get('scholars', 0), state.get('bookcases', 0),
                                                   state.get('blank_quires', 0)))
    controller.loop.save()
    return ' '.join(messages) or None
