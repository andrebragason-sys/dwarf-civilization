"""The goals page (owner, 2026-12-09: "Let's separate charts and goals into separate pages").

What the hold is aiming at, and how it stands: the current goal and the road to a civilization
(fortress_blog.status_card), the charter the hold swore to, the season council's plan and its
promises, the bookkeeper's reckoning of the last season, the overseer's prophecy, and the race to
each milestone across the forts. The charts live on their own page.
"""
import html
import json
from pathlib import Path

SEASONS = ('spring', 'summer', 'autumn', 'winter')
ROLES = {'expedition_leader': 'The leader', 'militia_commander': 'The militia commander', 'bookkeeper': 'The bookkeeper',
         'chief_mason': 'The chief mason'}
METRICS = {'drink_per_dwarf': 'drinks in store for each dwarf', 'food_per_dwarf': 'food in store for each dwarf'}

STYLE = '''
.goals section.goal{background:var(--card,#fff);border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin:0 0 16px}
.goals section.goal h3{margin:0 0 6px;font:700 19px Georgia,serif}
.goals .motto{font:italic 17px Georgia,serif;margin:2px 0 8px}
.goals .said{margin:6px 0;padding-left:10px;border-left:3px solid var(--line);font:15px/1.5 Georgia,serif}
.goals .said b{font:600 13px system-ui,sans-serif;color:var(--muted);display:block}
.goals table.promises{border-collapse:collapse;font:14px system-ui,sans-serif;margin:6px 0}
.goals table.promises td,.goals table.promises th{padding:4px 10px;border-bottom:1px solid var(--line);text-align:left}
.goals .kept{color:var(--good,#2f7d3a);font-weight:600}.goals .broken{color:var(--bad,#a33);font-weight:600}
.goals .twocol{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:16px}
'''


def esc(v):
    return html.escape(str(v if v is not None else ''), quote=True)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def goal_words(goal):
    if goal.get('metric'):
        return 'at least %s %s' % (goal.get('at_least'), METRICS.get(goal['metric'], goal['metric'].replace('_', ' ')))
    if goal.get('step'):
        return {'farm': 'an underground farm plot'}.get(goal['step'], 'the step "%s"' % goal['step'].replace('_', ' '))
    return json.dumps(goal)


def charter(saga):
    c = (saga or {}).get('charter') or {}
    if not c.get('name'):
        return ''
    check = c.get('last_check') or {}
    held = check.get('held')
    return ('<section class="goal"><h3>The charter: %s</h3><p class="motto">&ldquo;%s&rdquo;</p>'
            '<p>The hold swore to keep: %s.</p><p>Kept for <b>%s seasons</b>. At the last check (%s of year %s) it %s.</p></section>') % (
        esc(c['name']), esc(c.get('motto')), esc('; '.join(goal_words(g) for g in c.get('goals') or [])),
        esc(c.get('kept_seasons', 0)), esc(SEASONS[check.get('season', 0) % 4] if check else '?'), esc(check.get('year', '?')),
        '<span class="kept">held</span>' if held else '<span class="broken">was broken</span>' if held is False else 'was not checked')


def council(lore):
    plan = (lore or {}).get('plan') or {}
    if not plan:
        return ''
    said = ''.join('<p class="said"><b>%s</b>%s</p>' % (esc(ROLES.get(role, role.replace('_', ' ').capitalize())), esc(text))
                   for role, text in (plan.get('council') or {}).items() if text)
    targets = plan.get('targets') or {}
    words = []
    if isinstance(targets, dict):
        for key, value in targets.items():
            if key == 'drink_per_dwarf':
                words.append('at least %s drinks in store for each dwarf' % value)
            elif key == 'food_per_dwarf':
                words.append('at least %s food in store for each dwarf' % value)
            elif key == 'no_deaths' and value:
                words.append('no dwarf dies this season')
            elif key == 'steps_to_finish' and value:
                words.append('finish: ' + ', '.join(str(v).replace('_', ' ') for v in value))
            else:
                words.append('%s: %s' % (key.replace('_', ' '), value))
    else:
        words = [t if isinstance(t, str) else t.get('target') or json.dumps(t) for t in targets]
    rows = ''.join('<tr><td>%s</td></tr>' % esc(w) for w in words)
    return ('<section class="goal"><h3>The council&rsquo;s plan for %s of year %s</h3><p class="meta">Met on %s.</p>%s%s%s</section>') % (
        esc(SEASONS[plan.get('season', 0) % 4]), esc(plan.get('year')), esc(plan.get('date')),
        ('<p>%s</p>' % esc(plan.get('plan'))) if isinstance(plan.get('plan'), str) else '', said,
        ('<h4>What the council promised</h4><table class="promises">%s</table>' % rows) if rows else '')


def reckoning(lore):
    last = (lore or {}).get('last_grade') or {}
    results = last.get('results') or []
    if not results:
        return ''
    kept = sum(1 for r in results if r.get('met'))
    rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        esc(r.get('target')), esc(r.get('actual')), '<span class="kept">kept</span>' if r.get('met') else '<span class="broken">broken</span>')
        for r in results)
    return ('<section class="goal"><h3>The bookkeeper&rsquo;s reckoning: %s</h3><p><b>%d of %d promises kept.</b></p>'
            '<table class="promises"><tr><th>Promise</th><th>How it stood</th><th></th></tr>%s</table></section>') % (
        esc(last.get('season')), kept, len(results), rows)


def prophecy(saga):
    p = (saga or {}).get('prophecy') or {}
    if not p.get('words'):
        return ''
    return ('<section class="goal"><h3>The overseer&rsquo;s prophecy</h3><p class="said">%s</p>'
            '<p class="meta">Foretold: an end by %s, by year %s.</p></section>') % (
        esc(p['words']), esc(p.get('ending')), esc(p.get('year')))


def goals_page(directories, status_card, now_extra, race, nav, style, written):
    """The whole goals page."""
    current = directories[0] if directories else None
    saga = read_json(Path(current) / 'saga.json', {}) if current else {}
    lore = ((read_json(Path(current) / 'progress.json', {}) or {}).get('autonomy') or {}).get('lore') if current else {}
    body = ('<main class="goals"><header><h1>DF Chronicles: goals</h1>'
            '<p>What the hold is aiming at and how it stands: the road to a civilization, the charter, the council&rsquo;s '
            'promises and how they were kept, and the race to each milestone.</p>%s</header>'
            '<h2 id="now">Right now</h2>%s%s'
            '<h2 id="promises">Promises</h2><div class="twocol">%s%s</div>%s%s'
            '<h2 id="milestones">The milestone race</h2>%s'
            '<footer>Written %s by fortress_goalpage.py.</footer></main>') % (
        nav, status_card or '<p>No run is recorded yet.</p>', now_extra or '',
        charter(saga), prophecy(saga), council(lore), reckoning(lore),
        race or '<p>No milestones yet.</p>', esc(written))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DF Chronicles: goals</title><style>%s</style></head><body>%s</body></html>') % (style + STYLE, body)
