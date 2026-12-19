"""The front page's panels about the standing fort, in the dwarves' own terms.

First row, left to right as the hold's state of mind: Hopes of the hold (what the
leadership wants), The heart of the hold (how the dwarves feel now), Shadows over
the hold (what they fear and cannot explain, from fortress_grave). Then Dwarves to
watch: the five most interesting dwarves of the last game year, linked to their page
in the cast and to the stories they appear in. Then Pride of the hold, The book of
grudges and Lately in the hold.

Everything is read from the fort's folder (saga.json, progress.json, moods.jsonl,
beasts.json, diary.jsonl, chronicles). Read only; each panel fails on its own.
"""
import html
import json
import re
from pathlib import Path

YEAR = 403200
SEASON = YEAR // 4
MONTH = 33600
DAY = 1200
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
          'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian')
SEASONS = ('spring', 'summer', 'autumn', 'winter')
PASSIVE = {'SITUATIONAL_AWARENESS', 'DISCIPLINE', 'CONCENTRATION', 'KINESTHETIC_SENSE', 'SPATIAL_SENSE',
           'BALANCE', 'COORDINATION', 'ORGANIZATION', 'OBSERVATION', 'CLIMBING', 'SWIMMING', 'MILITARY_TACTICS'}
WRITTEN = re.compile(r'scroll|codex|quire|\bbook\b', re.I)

# The game's names for needs and thoughts, in words a reader knows.
THOUGHTS = {
    'NeedsUnfulfilled': 'needs left unmet', 'Death': 'deaths in the hold', 'SameBooze': 'the same drink every day',
    'SameFood': 'the same food every day', 'Trauma': 'what they saw in the fighting', 'Miasma': 'the stench of rot',
    'GhostHaunt': 'ghosts', 'CrowdedTables': 'crowded tables', 'Argument': 'arguments', 'SunNausea': 'the sun',
    'DrinkWithoutCup': 'drinking without a cup', 'Rain': 'rain', 'Snow': 'snow', 'Thirst': 'thirst', 'Hunger': 'hunger',
    'Drowsy': 'too little sleep', 'Uncomfortable': 'a hard bed', 'SleepNoise': 'noise in the night',
    'WatchPerform': 'watching the performers', 'SatisfiedAtWork': 'good work done', 'AdmireArrangedBuilding': 'fine rooms',
    'AdmireBuilding': 'fine buildings', 'ImproveSkill': 'getting better at their craft', 'DiningQuality': 'a good dining hall',
    'DiscussOthersProblems': "sharing each other's troubles", 'Complained': 'a good complaint', 'Talked': 'conversation',
    'Syndrome': 'strong drink', 'Pray': 'prayer', 'GoodMeal': 'a good meal', 'Bedroom': 'a good bedroom',
}
NEEDS = {
    'AcquireObject': 'to own something new', 'EatGoodMeal': 'a good meal', 'CraftObject': 'to make something',
    'MartialTraining': 'weapons practice', 'BeExtravagant': 'something extravagant', 'BeWithFriends': 'friends',
    'PrayOrMeditate': 'to pray', 'Excitement': 'excitement', 'ThinkAbstractly': 'to think about big things',
    'CauseTrouble': 'to cause trouble', 'DrinkAlcohol': 'a drink', 'Socialize': 'company', 'AdmireArt': 'art to admire',
    'LearnSomething': 'to learn something', 'StayOccupied': 'something to do', 'MakeMerry': 'to make merry',
    'PracticeSkill': 'to practise a skill', 'HelpSomebody': 'to help someone', 'BeWithFamily': 'family', 'Fight': 'a fight',
}
MILESTONES = (('season', 'lived through a first season'), ('caravan', 'traded with a caravan'),
              ('year', 'lasted a whole year'), ('well', 'dug a well'), ('fifty', 'grew to fifty dwarves'),
              ('baron', 'was raised to a barony'), ('siege', 'held against a siege'))
KIND_WEIGHT = {'artifact': 6, 'mood': 5, 'marriage': 4, 'birth': 3, 'returned': 3, 'death': 3, 'missing': 2,
               'threat': 1, 'announcement': 1, 'arrival': 0}


SKILL_WORDS = {'plant': 'growing plants', 'console': 'consoling the grieving', 'pacify': 'calming quarrels',
               'melee combat': 'close fighting', 'persuasion': 'persuading', 'intimidation': 'intimidating',
               'comedy': 'making others laugh', 'stonecraft': 'stonecrafting', 'mining': 'mining', 'wood cutting': 'woodcutting'}


def skill_words(name):
    return SKILL_WORDS.get(name, name)


def esc(value):
    return html.escape('' if value is None else str(value))


def words(code, table):
    if code in table:
        return table[code]
    return re.sub(r'(?<!^)(?=[A-Z])', ' ', str(code)).lower()


def read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def read_lines(path):
    rows = []
    try:
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    return rows


def game_date(year, tick):
    tick = int(tick or 0)
    return '%d %s, year %d' % (tick % MONTH // DAY + 1, MONTHS[min(11, tick // MONTH)], year)


def name_of(person):
    return str(person.get('name') or 'an unnamed dwarf').strip()


def label(person):
    profession = str(person.get('profession') or '').strip().lower()
    return name_of(person) + (' the ' + profession if profession else '')


def now_of(saga, moods):
    marks = [(b.get('year', 0), b.get('tick', 0)) for b in (saga.get('beats') or [])[-1:]]
    if moods:
        marks.append((moods[-1].get('year', 0), moods[-1].get('tick', 0)))
    year, tick = max(marks) if marks else (0, 0)
    return year * YEAR + (tick or 0), year, tick


def panel(cls, title, sub, body):
    return '<section class="hold %s"><h3>%s</h3>%s%s</section>' % (
        cls, esc(title), '<p class="sub">%s</p>' % esc(sub) if sub else '', body)


def first_sentences(text, limit=240):
    text = ' '.join(str(text or '').split())
    out = ''
    for sentence in re.split(r'(?<=[.!?])\s+', text):
        if out and len(out) + len(sentence) > limit:
            break
        out = (out + ' ' + sentence).strip()
    return out[:limit + 40]


# ---------- hopes ----------

def hopes(directory, saga, autonomy):
    lore = autonomy.get('lore') or {}
    items = []
    charter = saga.get('charter') or {}
    if charter.get('name'):
        items.append('<li><b>The charter: %s.</b> <q>%s</q></li>' % (esc(charter['name']), esc(charter.get('motto'))))
    plan = lore.get('plan') or {}
    if plan.get('plan'):
        season = SEASONS[plan.get('season', 0) % 4] if isinstance(plan.get('season'), int) else ''
        items.append('<li><b>The council\'s plan for %s:</b> %s</li>' % (
            esc(season or 'this season'), esc(first_sentences(re.sub(r'^The overseer states that\s*', '', plan['plan']), 220))))
        targets = plan.get('targets') or {}
        wishes = []
        if targets.get('drink_per_dwarf'):
            wishes.append('casks enough for every dwarf, and more')
        if targets.get('food_per_dwarf'):
            wishes.append('full larders')
        if targets.get('no_deaths'):
            wishes.append('a season with no one to bury')
        for step in targets.get('steps_to_finish') or []:
            wishes.append(str(step).replace('_', ' '))
        if wishes:
            items.append('<li><b>They hope for:</b> %s.</li>' % esc('; '.join(wishes)))
        voices = []
        if plan.get('priorities'):
            from fortress_moot import PRIORITIES
            items.append('<li><b>The Moot put first:</b> %s.</li>' % esc('; '.join(PRIORITIES.get(p, p) for p in plan['priorities'])))
        for m in plan.get('moot') or []:
            voices.append('<li class="voice"><b>%s</b> (%s): %s</li>' % (esc(m['name']), esc(m['post']), esc(first_sentences(m['said'], 150))))
        for role, said in ({} if plan.get('moot') else (plan.get('council') or {})).items():
            m = re.match(r"\s*([^,]+?) (?:says|warns|notes|reports|insists|urges|argues|asks)\b(?: that)?\s*(.*)", str(said))
            if m:
                voices.append('<li class="voice"><b>%s</b> (%s): %s</li>' % (
                    esc(m.group(1)), esc(role.replace('_', ' ')), esc(first_sentences(m.group(2), 150))))
        items += voices[:7]
    grade = lore.get('last_grade') or {}
    results = [r for r in grade.get('results') or [] if isinstance(r, dict)]
    if results:
        kept = sum(1 for r in results if r.get('met'))
        items.append('<li class="reckon">Last season the bookkeeper reckoned <b>%d of %d</b> promises kept.</li>' % (kept, len(results)))
    prophecy = saga.get('prophecy') or {}
    if prophecy.get('ending') and prophecy.get('year'):
        items.append('<li class="prophecy">The overseer once foretold an end by <b>%s</b> before year %s. The hold means to prove it wrong.</li>' % (
            esc(prophecy['ending']), esc(prophecy['year'])))
    if not items:
        return ''
    return panel('hopes', 'Hopes of the hold', 'What the leadership wants for the hold', '<ul>%s</ul>' % ''.join(items))


# ---------- heart ----------

def heart(directory, moods):
    if not moods:
        return ''
    last = moods[-1]
    bands = last.get('bands') or {}
    total = sum(bands.get(k, 0) for k in ('content', 'getting_by', 'unhappy', 'miserable')) or 1
    bar = ''.join('<span class="b %s" style="flex:%d" title="%s: %d"></span>' % (k, bands.get(k, 0), label_, bands.get(k, 0))
                  for k, label_ in (('content', 'content'), ('getting_by', 'getting by'), ('unhappy', 'unhappy'),
                                    ('miserable', 'miserable')) if bands.get(k))
    legend = ' · '.join('%d %s' % (bands.get(k, 0), w) for k, w in (('content', 'content'), ('getting_by', 'getting by'),
                                                                   ('unhappy', 'unhappy'), ('miserable', 'miserable')))
    trend = ''
    earlier = [m for m in moods if (last['year'] * YEAR + last['tick']) - (m['year'] * YEAR + m['tick']) >= SEASON]
    if earlier:
        before = earlier[-1].get('bands') or {}
        then = sum(before.values()) or 1
        low_now = (bands.get('unhappy', 0) + bands.get('miserable', 0)) / total
        low_then = (before.get('unhappy', 0) + before.get('miserable', 0)) / then
        good_now, good_then = bands.get('content', 0) / total, before.get('content', 0) / then
        if good_now - good_then > 0.05 or low_then - low_now > 0.03:
            trend = 'Spirits are rising since last season.'
        elif good_then - good_now > 0.05 or low_now - low_then > 0.03:
            trend = 'Spirits are falling since last season.'
        else:
            trend = 'Much as they were last season.'
    bad = [words(k, THOUGHTS) for k, _ in (last.get('bad_thoughts') or [])
           if k not in ('NeedsUnfulfilled', 'Syndrome', 'Complained')][:4]
    good = [words(k, THOUGHTS) for k, _ in (last.get('good_thoughts') or [])
            if k not in ('Syndrome', 'Complained')][:3]
    needs = [words(k, NEEDS) for k, _ in (last.get('needs') or [])][:3]
    low = [m for m in last.get('most_stressed') or [] if m.get('band') in ('unhappy', 'miserable')][:3]
    rows = ['<div class="moodbar">%s</div><p class="legend">%s of %d dwarves. %s</p>' % (
        bar, esc(legend), total, esc(trend))]
    if bad:
        rows.append('<p><b>What weighs on them:</b> %s.</p>' % esc(', '.join(bad)))
    if needs:
        rows.append('<p><b>What they long for:</b> %s.</p>' % esc(', '.join(needs)))
    if good:
        rows.append('<p><b>What lifts them:</b> %s.</p>' % esc(', '.join(good)))
    if low:
        rows.append('<p><b>Most troubled:</b> %s.</p>' % esc('; '.join(
            '%s (%s)' % (re.sub(r'\s*"[^"]*"', '', str(m.get('name'))), m.get('band')) for m in low)))
    return panel('heart', 'The heart of the hold', 'How the dwarves feel, as of %s' % game_date(last['year'], last['tick']),
                 ''.join(rows))


# ---------- shadows (fortress_grave) ----------

def shadows_html(directory, saga):
    from fortress_grave import shadows
    rows = shadows(Path(directory), saga)
    if not rows:
        return panel('shadows', 'Shadows over the hold', 'What the dwarves fear and cannot explain',
                     '<p class="quiet">Nothing the dwarves cannot explain. For now.</p>')
    items = []
    for row in rows:
        dead = row.get('the_dead') or row.get('citizens_it_killed') or []
        items.append('<li class="%s"><b>%s</b> %s%s</li>' % (
            esc(row.get('status') or row['thread'].split('-')[0]), esc(row['heading']), esc(row['summary']),
            '<span class="dead">%s</span>' % esc('; '.join(dead)) if dead else ''))
    return panel('shadows', 'Shadows over the hold', 'What the dwarves fear and cannot explain', '<ul>%s</ul>' % ''.join(items))


# ---------- dwarves to watch ----------

def story_texts(directory, since):
    """(year, tick, text, author) of every story told in the last year."""
    out = []
    for e in read_lines(Path(directory) / 'diary.jsonl'):
        if (e.get('year', 0) * YEAR + (e.get('tick') or 0)) >= since:
            out.append((e.get('text') or '') + ' ' + (e.get('title') or ''))
    return out


def watch(directory, saga, moods, folder):
    now, year, _ = now_of(saga, moods)
    since = now - YEAR
    cast = saga.get('cast') or {}
    scores, reasons = {}, {}

    def add(key, points, why=None):
        scores[key] = scores.get(key, 0) + points
        if why:
            reasons.setdefault(key, [])
            if why not in reasons[key]:
                reasons[key].append(why)

    for b in saga.get('beats') or []:
        if b.get('year', 0) * YEAR + (b.get('tick') or 0) < since:
            continue
        weight = KIND_WEIGHT.get(b.get('kind'), 1)
        for unit in b.get('who') or []:
            key = str(unit)
            if key not in cast:
                continue
            why = {'artifact': 'made an artifact', 'mood': 'was taken by a mood', 'marriage': 'married',
                   'birth': None, 'returned': 'came back to the roll', 'death': 'died this year',
                   'missing': 'went missing'}.get(b.get('kind'))
            add(key, weight, why)
    texts = story_texts(directory, since)
    for key, person in cast.items():
        name = name_of(person)
        if len(name) < 5:
            continue
        told = sum(1 for t in texts if name in t)
        if told:
            add(key, 2 * told, 'in %d stor%s' % (told, 'y' if told == 1 else 'ies'))
        for k in person.get('kin') or []:
            if k.get('relation') == 'DECEASED_SPOUSE':
                death = next((p.get('death') for p in cast.values() if name_of(p) == k.get('name')), None)
                if death and death.get('year', 0) * YEAR + (death.get('tick') or 0) >= since:
                    add(key, 3, 'lost a spouse')
        if str(key) in (saga.get('followed') or {}):
            add(key, 2, (saga['followed'][str(key)].get('why') or '').strip() or None)
    for e in read_lines(Path(directory) / 'diary.jsonl'):
        if e.get('kind') == 'voice' and (e.get('year', 0) * YEAR + (e.get('tick') or 0)) >= since:
            for key, person in cast.items():
                if name_of(person) and name_of(person) in str(e.get('author') or ''):
                    add(key, 3, 'wrote a page for the book')
    if moods:
        for m in moods[-1].get('most_stressed') or []:
            if m.get('band') in ('unhappy', 'miserable'):
                for key, person in cast.items():
                    if name_of(person) and str(m.get('name') or '').startswith(name_of(person)):
                        add(key, 2, 'is %s' % m['band'])
    ranked = sorted((k for k in scores if scores[k] > 0), key=lambda k: -scores[k])
    top, dead = [], 0
    for key in ranked:  # The living first: at most two of the five are the dead.
        if not cast[key].get('alive'):
            if dead >= 2:
                continue
            dead += 1
        top.append(key)
        if len(top) == 5:
            break
    if not top:
        return ''
    cards = []
    for key in top:
        p = cast[key]
        facts = []
        if p.get('age') is not None:
            facts.append('age %s' % p['age'])
        if not p.get('alive'):
            death = p.get('death') or {}
            facts.append('died %s' % game_date(death.get('year', 0), death.get('tick', 0)) if death else 'no longer on the roll')
        skills = [skill_words(str(s.get('name') or '').replace('_', ' ').lower()) for s in p.get('skills') or []
                  if str(s.get('name') or '').upper() not in PASSIVE][:2]
        cards.append(
            '<li class="dwarf%s" data-name="%s"><a class="who" href="%s/live-history.html#cast-%s">%s</a>'
            '<span class="prof">%s%s</span><span class="why">%s</span>%s<span class="tales"></span></li>' % (
                '' if p.get('alive') else ' gone', esc(name_of(p)), esc(folder), esc(key), esc(name_of(p)),
                esc(str(p.get('profession') or '').strip()), esc(' · ' + ', '.join(facts) if facts else ''),
                esc('; '.join(reasons.get(key, [])[:3])),
                '<span class="skills">Best at %s</span>' % esc(', '.join(skills)) if skills else ''))
    return ('<section class="hold watch"><h3>Dwarves to watch</h3><p class="sub">The five who mattered most in the last '
            'year. The name opens their page in the cast; below are the stories they appear in.</p>'
            '<ol>%s</ol></section>' % ''.join(cards))


WATCH_SCRIPT = '''<script>
/* Dwarves to watch: link each to the stories on this page that name them. */
document.addEventListener('DOMContentLoaded',function(){
  var stories=[].slice.call(document.querySelectorAll('main article.story[id]'));
  [].forEach.call(document.querySelectorAll('.hold.watch li[data-name]'),function(li){
    var name=li.getAttribute('data-name'), out=li.querySelector('.tales'), found=[];
    stories.forEach(function(a){ if(found.length<4 && a.textContent.indexOf(name)>=0) found.push(a); });
    if(!found.length){ out.textContent='Not named in a story yet.'; return; }
    out.innerHTML='In: '+found.map(function(a){
      var k=a.querySelector('.kind'), t=a.querySelector('.etitle')||a.querySelector('h4');
      var date=(a.querySelector('.meta')||{}).textContent||'';
      var kt=k?k.textContent.trim():'Story';
      var label=(t&&t.textContent.trim())||(/^chronicle/i.test(kt)?kt:(kt+' · '+date.replace(k?k.textContent:'','').split('·')[0].trim()));
      return '<a href="#'+a.id+'">'+label.replace(/[<>&]/g,'')+'</a>'; }).join(' · ');
  });
  document.addEventListener('click',function(e){
    var a=e.target.closest('.hold.watch .tales a'); if(!a) return;
    var all=document.querySelector('#storyfilter button[data-show="all"]'); if(all&&!all.classList.contains('on')) all.click();
    var t=document.getElementById(a.getAttribute('href').slice(1)); var d=t&&t.querySelector('details'); if(d) d.open=true;
  });
});
</script>'''


# ---------- pride ----------

def pride(directory, saga, autonomy):
    cast = saga.get('cast') or {}
    items = []
    arts = [a for a in (saga.get('artifacts') or {}).values() if not WRITTEN.search(str(a.get('description') or ''))
            and str(a.get('name_english') or a.get('name') or '').strip('() ').lower() not in ('', 'untitled')]
    books = [a for a in (saga.get('artifacts') or {}).values() if WRITTEN.search(str(a.get('description') or ''))]
    if arts:
        arts.sort(key=lambda a: tuple(a.get('first_seen') or (0, 0)))
        shown = ', '.join('%s%s' % (a.get('name_english') or a.get('name'),
                                    ' (%s)' % re.sub(r'[«»{}☼*≡()+-]', '', str(a.get('description') or '')).strip()
                                    if a.get('description') else '') for a in arts[-4:][::-1])
        items.append('<li><b>%d treasures made.</b> Newest: %s.</li>' % (len(arts), esc(shown)))
    if books:
        items.append('<li><b>%d written works</b> on the shelves, the newest <i>%s</i>.</li>' % (
            len(books), esc(sorted(books, key=lambda a: tuple(a.get('first_seen') or (0, 0)))[-1].get('name_english'))))
    masters = []
    for p in cast.values():
        if not p.get('alive'):
            continue
        # Skills every dwarf grows by living (awareness, discipline) are no boast.
        best = sorted(((s.get('rating') or 0, str(s.get('name')).replace('_', ' ').lower()) for s in p.get('skills') or []
                       if (s.get('rating') or 0) >= 15 and str(s.get('name')).upper() not in PASSIVE), reverse=True)
        if best:
            masters.append((best[0][0], name_of(p), skill_words(best[0][1])))
    if masters:
        masters.sort(reverse=True)
        items.append('<li><b>%d legendary dwarves.</b> %s.</li>' % (len(masters), esc('; '.join(
            '%s, %s' % (n, s) for _, n, s in masters[:3]))))
    passed = ((autonomy.get('ladder') or {}).get('passed') or {})
    done = [w for k, w in MILESTONES if k in passed]
    if done:
        items.append('<li><b>The hold has</b> %s.</li>' % esc(', '.join(done[:-1]) + (' and ' if len(done) > 1 else '') + done[-1]))
    slain = ((read(Path(directory) / 'beasts.json') or {}).get('invaders_now') or {})
    plural = lambda race: {'elf': 'elves', 'dwarf': 'dwarves', 'wolf': 'wolves', 'man': 'men'}.get(race, race if race.endswith('s') else race + 's')
    paid = ['%d %s' % (row.get('slain', 0), plural(race)) for race, row in
            sorted(slain.items(), key=lambda kv: -kv[1].get('slain', 0)) if row.get('slain')]
    if paid:
        items.append('<li><b>Slain at the gates:</b> %s.</li>' % esc(', '.join(paid)))
    if saga.get('peak_citizens'):
        items.append('<li><b>At its greatest</b> the hold has numbered %s dwarves.</li>' % esc(saga['peak_citizens']))
    if not items:
        return ''
    return panel('pride', 'Pride of the hold', 'What the dwarves would boast of', '<ul>%s</ul>' % ''.join(items))


# ---------- grudges ----------

def enemy(killer, texts):
    """The enemy a killer belongs to, as the hold would name it."""
    killer = str(killer)
    descriptor = killer.rsplit(',', 1)[-1].strip() if ',' in killer else killer
    low = descriptor.lower()
    if re.search(r'skeleton|corpse|zombie|undead', low):
        return 'The walking dead', None
    if low.startswith('elf') or low.startswith('elven'):
        return 'The elves', None
    if low.startswith('goblin'):
        home = next((m.group(1) for t in texts for m in [re.search(r'goblin fortress of (\w+)', t)] if m), None)
        return 'The goblins', None
    if low.startswith('were') or re.search(r'titan|forgotten beast|dragon', low):
        return re.sub(r'\s*"[^"]*"', '', killer.split(',')[0]).strip() + ', ' + descriptor.lower(), None
    name = re.sub(r'\s*"[^"]*"', '', killer.split(',')[0]).strip()
    return name + (', ' + descriptor.lower() if descriptor != killer else ''), 'one'


def grudges(directory, saga):
    texts = [str(b.get('text') or '') for b in saga.get('beats') or [] if b.get('kind') in ('threat', 'announcement')]
    groups = {}
    for p in (saga.get('cast') or {}).values():
        death = p.get('death') or {}
        killer = death.get('killer')
        if str(death.get('cause') or '').upper() == 'DRAIN_BLOOD':
            key, who = 'Whatever drains the blood', None  # Fair play: never a name.
        elif killer:
            key, who = enemy(killer, texts)
        else:
            continue
        groups.setdefault(key, []).append((death.get('year', 0), death.get('tick', 0), label(p)))
    if not groups:
        return ''
    items = []
    for key, dead in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        dead.sort()
        items.append('<li><b>%s:</b> %d li%s owed. %s.</li>' % (
            esc(key), len(dead), 'fe' if len(dead) == 1 else 'ves', esc('; '.join(
                '%s (%s)' % (n, game_date(y, t)) for y, t, n in dead[-6:])) + (' and more' if len(dead) > 6 else '')))
    return panel('grudges', 'The book of grudges', 'Every death the hold has not forgiven', '<ul>%s</ul>' % ''.join(items[:8]))


# ---------- lately ----------

def lately(directory, saga, moods):
    now, _, _ = now_of(saga, moods)
    cast = saga.get('cast') or {}
    rows, arrivals = [], {}
    for b in reversed(saga.get('beats') or []):
        when = b.get('year', 0) * YEAR + (b.get('tick') or 0)
        if now - when > SEASON + MONTH or len(rows) >= 10:
            break
        kind, text = b.get('kind'), ' '.join(str(b.get('text') or '').split())
        date = game_date(b.get('year', 0), b.get('tick'))
        if kind == 'arrival':
            seen = arrivals.setdefault(date, [when, 0])
            seen[1] += 1
            continue
        if kind == 'death':
            person = cast.get(str((b.get('who') or [None])[0])) or {}
            epitaph = person.get('epitaph')
            text = re.sub(r', killed by .*$', '.', text)
            rows.append((when, 'death', date, esc(text) + (' <i>%s</i>' % esc(epitaph) if epitaph else '')))
        elif kind in ('birth', 'marriage', 'returned', 'mood') or (kind == 'artifact' and not WRITTEN.search(text)):
            text = re.sub(r'\(+\{?[☼«*≡]*([^()☼»*≡}]+)[☼»*≡]*\}?\)+', r'(\1)', text).replace('A new artifact appeared:', 'A treasure was made:')
            rows.append((when, kind, date, esc(text)))
    for date, (when, count) in arrivals.items():
        rows.append((when, 'arrival', date, esc('%d newcomer%s joined the hold.' % (count, '' if count == 1 else 's'))))
    rows.sort(key=lambda r: -r[0])
    if not rows:
        return panel('lately', 'Lately in the hold', None, '<p class="quiet">A quiet season.</p>')
    items = ''.join('<li class="%s"><span class="when">%s</span> %s</li>' % (k, esc(d), t) for _, k, d, t in rows[:10])
    return panel('lately', 'Lately in the hold', 'Births, deaths, comings and makings this season', '<ul>%s</ul>' % items)


STYLE = '''
.holdwrap{margin:14px 0;border:1px solid var(--line);border-radius:10px;background:var(--card)}
.holdwrap>summary{cursor:pointer;list-style:none;padding:10px 16px;display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px}
.holdwrap>summary::-webkit-details-marker{display:none}
.holdwrap>summary::before{content:"\\25B8";color:var(--accent);transition:transform .15s}
.holdwrap[open]>summary::before{transform:rotate(90deg)}
.holdwrap>summary .t{font:700 17px Georgia,serif}
.holdwrap>summary .s{font:13px system-ui,sans-serif;color:var(--muted)}
.holdwrap[open]{background:transparent;border-color:transparent}
.holdwrap[open]>summary{padding-left:0}
.holdgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}
@media (max-width:820px){.holdgrid{grid-template-columns:1fr}}
.hold{background:var(--card);border:1px solid var(--line);border-top:4px solid var(--accent);border-radius:10px;padding:12px 16px;
 font-size:15px;line-height:1.45;min-width:0}
.hold h3{margin:0;font:700 17px Georgia,serif}
.hold .sub{margin:2px 0 8px;color:var(--muted);font:13px system-ui,sans-serif}
.hold ul,.hold ol{margin:0;padding-left:18px}.hold li{margin:5px 0}
.hold .quiet{color:var(--muted);font-style:italic}
.hold.hopes{border-top-color:#2f7d4a}.hold.hopes h3{color:#2f7d4a}
.hold.hopes li.voice{font-size:.92em;color:var(--muted)}.hold.hopes li.voice b{color:var(--ink,inherit)}
.hold.hopes q{font-style:italic}
.hold.heart{border-top-color:#b5652b}.hold.heart h3{color:#b5652b}
.moodbar{display:flex;height:14px;border-radius:7px;overflow:hidden;margin:4px 0 4px;background:var(--line)}
.moodbar .b.content{background:#3f9a5b}.moodbar .b.getting_by{background:#c9b458}.moodbar .b.unhappy{background:#d07a3a}
.moodbar .b.miserable{background:#9b2c2c}
.hold.heart .legend{margin:0 0 6px;font-size:13px;color:var(--muted)}.hold.heart p{margin:5px 0}
.hold.shadows{border-top-color:#7a1515}.hold.shadows h3{color:#7a1515}
.hold.shadows li .dead{display:block;font-size:.88em;color:var(--muted)}
.hold.shadows li.slain b{text-decoration:line-through}
.hold.watch{margin:0 0 12px;border-top-color:#5b4a8b}.hold.watch h3{color:#5b4a8b}
.hold.watch ol{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;padding:0;list-style:none;counter-reset:w}
@media (max-width:820px){.hold.watch ol{grid-template-columns:1fr}}
.hold.watch li.dwarf{margin:0;padding:8px 10px;border:1px solid var(--line);border-radius:8px;counter-increment:w;display:flex;flex-direction:column;gap:3px}
.hold.watch li.dwarf::before{content:counter(w);font:700 12px system-ui,sans-serif;color:#5b4a8b}
.hold.watch li.gone{opacity:.8}.hold.watch li.gone .who::after{content:" \\2020"}
.hold.watch .who{font:700 15px Georgia,serif;color:var(--accent)}
.hold.watch .prof,.hold.watch .skills{font-size:12.5px;color:var(--muted)}
.hold.watch .why{font-size:13.5px}
.hold.watch .tales{font-size:12.5px}.hold.watch .tales a{color:var(--accent)}
.hold.pride{border-top-color:#a8862b}.hold.pride h3{color:#8a6d1c}
.hold.grudges{border-top-color:#4b4b4b}.hold.grudges h3{color:#4b4b4b}
.hold.lately{border-top-color:#3e6f8e}.hold.lately h3{color:#3e6f8e}
.hold.lately .when{display:block;font:12px system-ui,sans-serif;color:var(--muted)}
.hold.lately li.death{color:#7a1515}
@media (prefers-color-scheme:dark){.hold.hopes h3{color:#7cc794}.hold.heart h3{color:#e6a06a}.hold.shadows h3{color:#e7a39a}
 .hold.watch h3,.hold.watch li.dwarf::before{color:#b6a6e6}.hold.pride h3{color:#d9bb5f}.hold.grudges h3{color:#bdbdbd}
 .hold.lately h3{color:#8fc0e0}.hold.lately li.death{color:#e7a39a}}
'''


def panels(directory, folder):
    """All the panels for one standing fort, as HTML. Each panel fails on its own."""
    directory = Path(directory)
    saga = read(directory / 'saga.json') or {}
    autonomy = (read(directory / 'progress.json') or {}).get('autonomy') or {}
    moods = read_lines(directory / 'moods.jsonl')

    def safe(work, *args):
        try:
            return work(*args) or ''
        except Exception as exc:
            print('hold panel %s skipped: %s' % (getattr(work, '__name__', work), exc))
            return ''
    top = [safe(hopes, directory, saga, autonomy), safe(heart, directory, moods), safe(shadows_html, directory, saga)]
    lower = [safe(pride, directory, saga, autonomy), safe(lately, directory, saga, moods)]  # No book of grudges (owner, 2026-12-19: grudges off the site).
    out = ''
    if any(top):
        out += '<div class="holdgrid">%s</div>' % ''.join(top)
    out += safe(watch, directory, saga, moods, folder)
    if any(lower):
        out += '<div class="holdgrid">%s</div>' % ''.join(lower)
    if not out:
        return ''
    # All the panels fold together, closed until the reader opens them.
    return ('<style>%s</style><details class="holdwrap"><summary><span class="t">The state of the hold</span>'
            '<span class="s">Hopes, heart and shadows · dwarves to watch · pride and lately</span></summary>'
            '%s</details>%s' % (STYLE, out, WATCH_SCRIPT))
