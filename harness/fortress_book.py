"""The fort's book: one page per fortress for the things that are not a timeline.

The charter and the overseer's prophecy, the dwarves the stories follow, the
council's minutes with each season's plan and its grade, the memorial wall,
families and waves of migrants, what the civilization remembers of the world,
the engravings, the ladder of milestones and the book of grudges.

Written to <state folder>/book.html beside live-history.html. Run this file to
rebuild the book of every fortress.
"""
import html
import json

from fortress_ai import ROOT
from fortress_lore import (SEASONS, artworks, book_of_grudges, families, followed_profiles, obituaries, plans,
                           read_json, waves, world_lore)
from fortress_readable import plain

CSS = '''
:root{--bg:#f6f3ec;--card:#fffdf8;--ink:#2a2622;--muted:#756c60;--line:#ddd5c6;--accent:#8a5a1c;--good:#3d7a43;--bad:#a4372d}
@media (prefers-color-scheme:dark){:root{--bg:#1b1916;--card:#24211d;--ink:#ece6da;--muted:#a39a8b;--line:#3a352e;--accent:#d9a55a;--good:#7cc084;--bad:#e2796d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Georgia,'Iowan Old Style',serif}
main{max-width:980px;margin:0 auto;padding:20px 18px 60px}a{color:var(--accent)}
h1{font-size:30px;margin:14px 0 2px}h2{font-size:21px;margin:34px 0 10px;padding-bottom:4px;border-bottom:1px solid var(--line)}
h3{font-size:17px;margin:0 0 4px}.top{font:13px system-ui,sans-serif;display:flex;gap:16px;flex-wrap:wrap}
.sub{color:var(--muted);margin:0 0 6px}.meta{color:var(--muted);font:13px system-ui,sans-serif;margin:2px 0 6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card p{margin:4px 0}.quote{font-style:italic}.tags span{display:inline-block;font:12px system-ui,sans-serif;padding:1px 8px;border:1px solid var(--line);border-radius:99px;margin:0 4px 4px 0}
ul{margin:4px 0;padding-left:20px}li{margin:2px 0}.grade{display:inline-block;font:700 20px system-ui,sans-serif;width:34px;height:34px;line-height:34px;text-align:center;border-radius:50%;border:2px solid var(--accent);color:var(--accent);margin-right:8px}
.met{color:var(--good)}.missed{color:var(--bad)}.dead{opacity:.72}.stone{text-align:center;border-radius:60px 60px 8px 8px;padding:18px 14px 12px}
.ladder{display:flex;flex-wrap:wrap;gap:6px;font:13px system-ui,sans-serif}.ladder span{padding:4px 10px;border-radius:99px;border:1px solid var(--line)}
.ladder .done{background:var(--good);color:#fff;border-color:var(--good)}.ladder .next{border-color:var(--accent);color:var(--accent);font-weight:600}
.empty{color:var(--muted);font-style:italic}details{margin:6px 0}summary{cursor:pointer}
'''


def esc(value):
    return html.escape(plain(str(value if value is not None else '')), quote=True)


def bullet(items):
    return '<ul>%s</ul>' % ''.join('<li>%s</li>' % esc(i) for i in items) if items else ''


def section(title, body, empty):
    return '<h2>%s</h2>%s' % (esc(title), body or '<p class="empty">%s</p>' % esc(empty))


def header(saga, history):
    data = saga.data
    name = data.get('fort_name') or {}
    title = (name.get('english') or name.get('native')) if isinstance(name, dict) else (name or 'An unnamed fortress')
    native = name.get('native') if isinstance(name, dict) else ''
    parts = ['<h1>The book of %s</h1><p class="sub">%s</p>' % (esc(title), esc(native))]
    charter = data.get('charter')
    if charter:
        parts.append('<div class="card"><h3>The charter: %s</h3><p class="quote">&ldquo;%s&rdquo;</p>'
                     '<p class="meta">Drawn when the fortress was first watched. It is advice to the overseer, '
                     'not a rule: survival always comes first.</p></div>' % (esc(charter['name']), esc(charter['motto'])))
    prophecy = data.get('prophecy')
    if prophecy:
        outcome = (prophecy.get('outcome') or {}).get('text')
        parts.append('<div class="card" style="margin-top:12px"><h3>The overseer&rsquo;s prophecy</h3>'
                     '<p>Foretold in year %s: <b>%s</b>, by year %s.</p><p class="quote">&ldquo;%s&rdquo;</p>%s</div>' % (
                         esc((prophecy.get('made') or ['?'])[0]), esc(prophecy.get('ending')), esc(prophecy.get('year')),
                         esc(prophecy.get('words')),
                         '<p><b>%s</b></p>' % esc(outcome) if outcome else '<p class="meta">Not yet put to the test.</p>'))
    return ''.join(parts), title


def followed_cards(saga):
    cards = []
    for person in followed_profiles(saga, 12):
        tags = ''.join('<span>%s</span>' % esc(t) for t in (person.get('traits') or []) + (person.get('best_skills') or []))
        death = person.get('death')
        cards.append('<div class="card%s"><h3>%s</h3><p class="meta">%s%s</p><div class="tags">%s</div>%s%s</div>' % (
            '' if person.get('alive') else ' dead', esc(person.get('name')), esc(person.get('why_followed')),
            '' if person.get('alive') else (' &middot; died' if death else ' &middot; no longer here'), tags,
            bullet(person.get('kin')), bullet(person.get('their_story'))))
    return '<div class="grid">%s</div>' % ''.join(cards) if cards else ''


def plan_card(plan, current=False):
    grade = plan.get('grade') or {}
    council = plan.get('council') or {}
    from fortress_moot import voices
    said = ''.join('<p><b>%s:</b> %s</p>' % (esc(who), esc(text)) for who, text in voices(plan))
    targets = plan.get('targets') or {}
    wanted = ['at least %s drinks per dwarf' % targets.get('drink_per_dwarf'),
              'at least %s food per dwarf' % targets.get('food_per_dwarf')]
    wanted += ['no deaths'] if targets.get('no_deaths') else []
    wanted += ['finish: ' + s.replace('_', ' ') for s in targets.get('steps_to_finish') or []]
    judged = ''.join('<li class="%s">%s &rarr; %s</li>' % ('met' if r.get('met') else 'missed', esc(r.get('target')),
                                                            esc(r.get('actual'))) for r in grade.get('results') or [])
    return ('<div class="card"><h3>%s%s of year %s</h3><p class="meta">%s</p>%s<p><b>The plan:</b> %s</p>%s</div>' % (
        '<span class="grade">%s</span>' % esc(grade['letter']) if grade.get('letter') else '',
        esc(SEASONS[plan.get('season', 0)].capitalize()), esc(plan.get('year')),
        'The season under way; graded when it ends.' if current else '%s of %s targets met' % (grade.get('met'), grade.get('of')),
        '<details%s><summary>What the officers said</summary>%s</details>' % (' open' if current else '', said) if said else '',
        esc(plan.get('plan')),
        '<ul>%s</ul>' % judged if judged else bullet(wanted)))


def council_section(directory, lore):
    cards = []
    if lore.get('plan'):
        cards.append(plan_card(lore['plan'], current=True))
    cards += [plan_card(p) for p in reversed(plans(directory))]
    return '<div class="grid">%s</div>' % ''.join(cards) if cards else ''


def memorial(saga):
    stones = []
    for dead in obituaries(saga):
        stones.append('<div class="card stone"><h3>%s</h3><p class="meta">%s%s &middot; %s%s</p>%s%s</div>' % (
            esc(dead.get('name')), 'aged %s &middot; ' % esc(dead['age']) if dead.get('age') is not None else '',
            esc(dead.get('died')), esc(dead.get('cause')),
            ', by %s' % esc(dead['killer']) if dead.get('killer') else '',
            '<p class="quote">%s</p>' % esc(dead['epitaph']) if dead.get('epitaph') else '',
            '<p class="meta">%s</p>' % esc('; '.join(dead.get('kin') or [])) if dead.get('kin') else ''))
    return '<div class="grid">%s</div>' % ''.join(stones) if stones else ''


def family_section(saga):
    def who(person):
        note = '' if person.get('here') else ' (elsewhere)'
        if person.get('here') and not person.get('alive'):
            note = ' (dead)'
        return esc(person.get('name')) + note

    cards = []
    for family in families(saga):
        cards.append('<div class="card"><h3>%s</h3><p class="meta">%s</p>%s</div>' % (
            ' &amp; '.join(who(p) for p in family['couple']), esc(family['bond']),
            '<ul>%s</ul>' % ''.join('<li>%s</li>' % who(c) for c in family['children']) if family['children'] else ''))
    arrivals = ''.join('<li><b>%s</b>: %s%s &mdash; %s</li>' % (
        esc(w['when'].capitalize()), 'the founders, ' if w.get('founders') else '', '%d dwarves' % w['count'] if w['count'] != 1 else 'one dwarf',
        esc(', '.join(w['names'][:14]) + (' and others' if len(w['names']) > 14 else ''))) for w in waves(saga))
    body = ('<div class="grid">%s</div>' % ''.join(cards) if cards else '')
    return body + ('<h3 style="margin-top:16px">Who came when</h3><ul>%s</ul>' % arrivals if arrivals else '')


def world_section(directory):
    lore = world_lore(directory)
    if not lore:
        return ''
    parts = []
    civ = lore.get('civilization') or {}
    if civ:
        parts.append('<p>The dwarves belong to <b>%s</b>%s, in the world of %s.</p>' % (
            esc(civ.get('name')), ' (%s)' % esc(civ['native']) if civ.get('native') else '', esc(lore.get('world_name') or 'no recorded name')))
    rulers = [r for r in lore.get('rulers') or [] if isinstance(r, dict)]
    if rulers:
        parts.append('<p>%s</p>' % esc('; '.join('%s: %s' % (r.get('title'), r.get('name_english') or r.get('name')) for r in rulers)))
    settlements = lore.get('settlements') or {}
    if isinstance(settlements, dict) and settlements.get('count'):
        some = [s for s in settlements.get('some') or [] if isinstance(s, dict)]
        parts.append('<p>The civilization holds %s settlements%s.</p>' % (
            esc(settlements['count']), ', among them ' + esc(', '.join('%s (%s)' % (s.get('name'), s.get('kind')) for s in some)) if some else ''))
    wars = [w for w in lore.get('wars') or [] if isinstance(w, dict)]
    if wars:
        rows = ''.join('<li><b>%s</b>, year %s%s: %s against %s</li>' % (
            esc(w.get('name')), esc(w.get('started')), ' to %s' % esc(w['ended']) if w.get('ended') is not None else ', not ended',
            esc(', '.join(w.get('attackers') or []) if isinstance(w.get('attackers'), list) else ''),
            esc(', '.join(w.get('defenders') or []) if isinstance(w.get('defenders'), list) else '')) for w in wars)
        parts.append('<h3>Wars the civilization remembers</h3><ul>%s</ul>' % rows)
    return ''.join(parts)


def art_section(directory):
    rows = []
    for work in artworks(directory, 12):
        image = work.get('image') if isinstance(work.get('image'), dict) else {}
        shows = image.get('shows') if isinstance(image.get('shows'), list) else []
        rows.append('<li>%s%s%s%s</li>' % (
            '<b>%s</b>, ' % esc(image['title']) if image.get('title') else '',
            'a %s engraving' % esc(work['quality']) if work.get('quality') else 'an engraving',
            ' by %s' % esc(work['artist']) if work.get('artist') else '',
            ', showing %s' % esc(', '.join(shows)) if shows else ''))
    return '<ul>%s</ul>' % ''.join(rows) if rows else ''


def ladder_section(autonomy):
    from fortress_ladder import RUNGS
    ladder = autonomy.get('ladder') or {}
    passed, current = ladder.get('passed') or {}, ladder.get('current')
    if not ladder:
        return ''
    return '<div class="ladder">%s</div>' % ''.join('<span class="%s">%s</span>' % (
        'done' if name in passed else ('next' if name == current else ''), esc(text)) for name, text in RUNGS)


def render(directory, autonomy=None):
    """Write book.html for one fortress folder; returns its path (None when the
    folder has no story yet)."""
    from fortress_story import Saga
    if not (directory / 'saga.json').exists():
        return None
    saga = Saga(directory)
    if autonomy is None:  # Not called by the running overseer: read what it last saved.
        autonomy = (read_json(directory / 'progress.json') or {}).get('autonomy') or {}
    lore = autonomy.get('lore') or {}
    history = read_json(ROOT / 'world-history.json') or {}
    head, title = header(saga, history)
    body = [
        '<div class="top"><a href="../Dwarf Civilization Blog.html">&larr; DF Chronicles</a>'
        '<a href="live-history.html">Live history</a><a href="live-history.html#map">Map</a>'
        '<a href="live-history.html#charts">Charts</a></div>', head,
        section('Milestones', ladder_section(autonomy), 'No milestones measured yet.'),
        section('The dwarves the stories follow', followed_cards(saga), 'Nobody is being followed yet.'),
        section('The council and the season plans', council_section(directory, lore),
                'No council has met yet. One is held as each season begins.'),
        section('The memorial wall', memorial(saga), 'Nobody has died here.'),
        section('Families and arrivals', family_section(saga), 'No families recorded yet.'),
        section('What the civilization remembers', world_section(directory), 'Not yet read from the game.'),
        section('Engravings', art_section(directory), 'No engravings seen yet.'),
        section('The book of grudges', bullet(book_of_grudges(history, read_json(ROOT / 'lessons.json') or {})),
                'No grudges yet.'),
    ]
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>The book of %s</title>'
            '<style>%s</style></head><body><main>%s</main></body></html>') % (esc(title), CSS, ''.join(body))
    path = directory / 'book.html'
    temp = path.with_suffix('.tmp')
    temp.write_text(page, encoding='utf-8')
    temp.replace(path)
    return path


def render_all():
    return [p for p in (render(d) for d in sorted(__import__('fortress_paths').glob2(ROOT, '*-progress'))) if p]


if __name__ == '__main__':
    for written in render_all():
        print('Wrote', written)
