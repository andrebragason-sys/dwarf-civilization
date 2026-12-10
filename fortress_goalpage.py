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
.goals details.council-old{border-top:1px solid var(--line);padding:6px 0}
.goals details.council-old>summary{cursor:pointer;font:600 15px Georgia,serif}
.goals ul.promised{margin:4px 0 8px;padding-left:20px;font:14px system-ui,sans-serif}
.goals section.council-now{border-left:4px solid #6b3fa0}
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
    from fortress_moot import PRIORITIES, voices
    said = ''.join('<p class="said"><b>%s</b>%s</p>' % (esc(who), esc(text)) for who, text in voices(plan, ROLES))
    if plan.get('priorities'):
        said += '<p class="said"><b>The Moot\'s priorities</b>%s</p>' % esc('; '.join(PRIORITIES.get(p, p) for p in plan['priorities']))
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
            '<p>What the hold is aiming at and how it stands: the council&rsquo;s plan for this season and every one before it, '
            'the road to a civilization, the charter, and the race to each milestone.</p>%s</header>'
            '<h2 id="council">The council</h2>%s'
            '<h2 id="now">Right now</h2>%s%s'
            '<h2 id="promises">Promises</h2><div class="twocol">%s%s</div>%s'
            '<h2 id="milestones">The milestone race</h2>%s'
            '<footer>Written %s by fortress_goalpage.py.</footer></main>') % (
        nav, (councils(current) if current else '') or council(lore) or '<p>No council has met yet.</p>',
        status_card or '<p>No run is recorded yet.</p>', now_extra or '',
        charter(saga), prophecy(saga), reckoning(lore),
        race or '<p>No milestones yet.</p>', esc(written))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DF Chronicles: goals</title><style>%s</style></head><body>%s</body></html>') % (style + STYLE, body)



# ---------- every council, for the story and for this page (owner, 2026-12-10: "the council's plan goes
# into the live chronicle / front page blog when created and ... the most recent one is at the top of
# the goals page, with a list of the previous ones")

YEAR_TICKS = 403200


def plans(directory):
    """Every season's council, oldest first (<fort>/season-plans.jsonl, written by the harness)."""
    rows = []
    try:
        for line in (Path(directory) / 'season-plans.jsonl').read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    seen, out = set(), []
    for r in rows:  # A plan re-written for the same season replaces the earlier one.
        key = (r.get('year'), r.get('season'))
        if key in seen:
            out = [o for o in out if (o.get('year'), o.get('season')) != key]
        seen.add(key)
        out.append(r)
    return out


def when(plan):
    started = plan.get('started')
    if isinstance(started, (int, float)) and plan.get('year') is not None:
        return plan['year'], int(started) - int(plan['year']) * YEAR_TICKS
    return plan.get('year') or 0, (plan.get('season') or 0) * 100800


def promises(plan):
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
    return words


def plan_body(plan, open_words=True):
    from fortress_moot import PRIORITIES, voices
    said = ''.join('<p class="said"><b>%s</b>%s</p>' % (esc(who), esc(text)) for who, text in voices(plan, ROLES))
    if plan.get('priorities'):
        said += '<p class="said"><b>The Moot\'s priorities</b>%s</p>' % esc('; '.join(PRIORITIES.get(p, p) for p in plan['priorities']))
    kept = ''
    grade = plan.get('grade') or {}
    if grade.get('results'):
        rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            esc(r.get('target')), esc(r.get('actual')), '<span class="kept">kept</span>' if r.get('met') else '<span class="broken">broken</span>')
            for r in grade['results'])
        kept = ('<h4>How it went: %d of %d promises kept</h4><table class="promises">%s</table>' % (
            grade.get('met', 0), grade.get('of', len(grade['results'])), rows))
    promised = ''.join('<li>%s</li>' % esc(w) for w in promises(plan))
    return ('%s%s%s%s') % (
        ('<p>%s</p>' % esc(plan.get('plan'))) if isinstance(plan.get('plan'), str) else '', said,
        ('<h4>What the council promised</h4><ul class="promised">%s</ul>' % promised) if promised else '', kept)


def plan_title(plan):
    return 'The council\u2019s plan for %s of year %s' % (SEASONS[(plan.get('season') or 0) % 4], plan.get('year'))


def council_cards(directory):
    """[((year, tick), html)] for the story stream: each council where it met."""
    out = []
    for plan in plans(directory):
        out.append((when(plan), '<article class="story" data-council="1"><p class="meta"><span class="kind">The council&rsquo;s plan</span>%s</p>'
                                '<h4>%s</h4>%s</article>' % (esc(plan.get('date') or ''), esc(plan_title(plan)), plan_body(plan))))
    return out


def councils(directory):
    """The goals page: the newest council in full at the top, every earlier one below, newest first."""
    rows = plans(directory)
    if not rows:
        return ''
    newest = rows[-1]
    top = ('<section class="goal council-now"><h3>%s</h3><p class="meta">Met on %s.</p>%s</section>' % (
        esc(plan_title(newest)), esc(newest.get('date')), plan_body(newest)))
    older = ''.join('<details class="council-old"><summary>%s <span class="meta">met %s%s</span></summary>%s</details>' % (
        esc(plan_title(p)), esc(p.get('date')),
        (' · %d of %d kept' % ((p.get('grade') or {}).get('met', 0), (p.get('grade') or {}).get('of', 0))) if (p.get('grade') or {}).get('of') else '',
        plan_body(p)) for p in reversed(rows[:-1]))
    return top + ('<section class="goal"><h3>Earlier councils (%d)</h3>%s</section>' % (len(rows) - 1, older) if older else '')
