"""The site's ways around the story, its links from each dwarf to their stories, and the year in review.

Owner, 2026-12-08 22:26: "for the website, do number 3, 4, the yearly digest serves the purpose of 5,
anything important storyline wise should be mentioned there".

- `navigation(page)`: the story pages get a year index to jump to, a search box for any name or word,
  and the older years folded away until asked for (the page holds every story ever told).
- `story_index(page, page_name)` / `write_story_links(directories, articles)`: every story with its link,
  and for each dwarf the stories that name them (<fort>/story-links.json, read by the dwarf pages).
- `year_in_review(directories, articles)`: one page, a section for each year: the council's minutes,
  everything that mattered to the story (grave moments, deaths, new leaders, beasts, births, arrivals,
  works of art, moods), the pictures, and links to that year's stories.
"""
import html
import json
import re
import unicodedata
from pathlib import Path

REVIEW_PAGE = 'Dwarf Civilization Year in Review.html'
YEAR, SEASON = 403200, 100800
SEASONS = ('spring', 'summer', 'autumn', 'winter')
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian')


def esc(v):
    return html.escape(str(v if v is not None else ''), quote=True)


def fold(text):
    text = unicodedata.normalize('NFKD', str(text or ''))
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def read_jsonl(path):
    rows = []
    try:
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return rows


def game_date(year, tick):
    if year is None or tick is None:
        return ''
    month = int(tick) // 33600
    return '%d %s, year %d' % (int(tick) % 33600 // 1200 + 1, MONTHS[min(11, month)], int(year))


# ---------------------------------------------------------------- finding your way

NAV_STYLE = '''
.findbar{margin:0 0 12px;display:flex;flex-direction:column;gap:6px}
.findbar input{font:14px system-ui,sans-serif;padding:6px 9px;border:1px solid var(--line);border-radius:8px;
 background:var(--card,#fff);color:inherit;width:100%;box-sizing:border-box}
.findbar .found{font:12px system-ui,sans-serif;color:var(--muted)}
.yearjump{display:flex;flex-wrap:wrap;gap:4px;margin:0 0 12px;font:12px system-ui,sans-serif}
.yearjump .lbl{width:100%;color:var(--muted)}
.yearjump a{padding:2px 7px;border:1px solid var(--line);border-radius:10px;text-decoration:none;color:inherit}
.yearjump a:hover{background:var(--line)}
.yearmark{display:flex;align-items:center;gap:10px;margin:18px 0 8px;font:700 15px Georgia,serif;color:var(--muted)}
.yearmark::after{content:"";flex:1;border-top:1px solid var(--line)}
.yearmark button{font:12px system-ui,sans-serif;padding:3px 9px;border:1px solid var(--line);border-radius:10px;
 background:transparent;color:inherit;cursor:pointer;order:2}
.yr-hide{display:none!important}
body.searching .yr-hide{display:revert!important}
body.searching .yr-hide.srch-miss,body.searching .srch-miss{display:none!important}
body.searching .yearmark button{display:none}
'''

NAV_SCRIPT = r'''<script>
/* Finding your way (fortress_site.py): years to jump to, a search, the older years folded away. */
(function(){
  function fold(s){ return (s||'').normalize('NFKD').replace(/[̀-ͯ]/g,'').toLowerCase(); }
  function ready(f){ if(document.readyState!=='loading') f(); else document.addEventListener('DOMContentLoaded',f); }
  ready(function(){
    var main=document.querySelector('.streammain'); if(!main) return;
    var side=document.querySelector('.streamside')||main;
    var groups=[], byKey={}, cur=null, fort='', forts={};
    [].slice.call(main.children).forEach(function(el){
      if(el.classList.contains('fort')){ fort=((el.querySelector('h3')||{}).textContent||'').trim(); cur=null; return; }
      var head=el.querySelector('.meta, summary'); var t=(head?head.textContent:'');
      var y=/year (\d{3,4})/.exec(t);
      if(y){ var key=fort+'|'+y[1]; cur=byKey[key];
        if(!cur){ cur=byKey[key]={key:key,year:+y[1],fort:fort,els:[]}; groups.push(cur); } }
      if(cur) cur.els.push(el); });
    /* The newest two years of each fort stay open. */
    var years={}; groups.forEach(function(g){ (years[g.fort]=years[g.fort]||[]).push(g.year); });
    groups.forEach(function(g){ var ys=years[g.fort].slice().sort(function(a,b){return b-a;}); g.n=ys.indexOf(g.year)+1; forts[g.fort]=1; });
    if(!groups.length) return;
    var slug=function(s){ return fold(s).replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,''); };
    groups.forEach(function(g){
      g.id='year-'+(slug(g.fort)||'fort')+'-'+g.year;
      var mark=document.createElement('div'); mark.className='yearmark'; mark.id=g.id;
      mark.innerHTML='<span>'+(Object.keys(forts).length>1?g.fort+', ':'')+'year '+g.year+'</span>';
      var stories=g.els.filter(function(e){ return e.tagName==='ARTICLE'; }).length;
      g.button=document.createElement('button'); g.button.type='button';
      g.mark=mark; mark.appendChild(g.button);
      g.els[0].parentNode.insertBefore(mark,g.els[0]);
      g.show=function(open){ g.open=open; g.els.forEach(function(e){ e.classList.toggle('yr-hide',!open); });
        g.button.textContent=open?'Fold this year away':'Show the '+stories+' entries of this year'; };
      g.button.addEventListener('click',function(){ g.show(!g.open); });
      g.show(g.n<=2);  /* The newest two years of each fort open; the rest on demand. */
    });
    /* Jump to a year. */
    var jump=document.createElement('div'); jump.className='yearjump';
    var label='<span class="lbl">Jump to a year</span>';
    var sorted=groups.slice().sort(function(a,b){ return a.fort===b.fort?b.year-a.year:0; });
    jump.innerHTML=label+sorted.map(function(g){ return '<a href="#'+g.id+'">'+(Object.keys(forts).length>1?esc(g.fort.split(' ')[0])+' ':'')+g.year+'</a>'; }).join('');
    function esc(s){ return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];}); }
    /* Search for any name or word. */
    var find=document.createElement('div'); find.className='findbar';
    find.innerHTML='<input type="search" placeholder="Search the stories: a name, a beast, a word" aria-label="Search the stories"><span class="found"></span>';
    side.insertBefore(jump,side.firstChild); side.insertBefore(find,side.firstChild);
    var input=find.querySelector('input'), found=find.querySelector('.found'), timer=null;
    function search(){ var q=fold(input.value.trim());
      if(q.length<2){ document.body.classList.remove('searching'); groups.forEach(function(g){ g.els.forEach(function(e){ e.classList.remove('srch-miss'); }); g.mark.classList.remove('srch-miss'); }); found.textContent=''; return; }
      document.body.classList.add('searching'); var n=0;
      groups.forEach(function(g){ var any=false;
        g.els.forEach(function(e){ var hit=fold(e.textContent).indexOf(q)>=0; e.classList.toggle('srch-miss',!hit); if(hit){ any=true; if(e.tagName==='ARTICLE') n++; } });
        g.mark.classList.toggle('srch-miss',!any); });
      found.textContent=n?n+' stories mention it':'No story mentions it'; }
    input.addEventListener('input',function(){ clearTimeout(timer); timer=setTimeout(search,220); });
    var q=/[?&]q=([^&]+)/.exec(location.search); if(q){ input.value=decodeURIComponent(q[1].replace(/\+/g,' ')); search(); }
    /* A link to a story in a folded year opens that year. */
    function reveal(){ var id=decodeURIComponent(location.hash.slice(1)); if(!id) return; var t=document.getElementById(id); if(!t) return;
      groups.forEach(function(g){ if(g.mark===t||g.els.some(function(e){ return e===t||e.contains(t); })){ if(!g.open) g.show(true); } });
      var d=t.querySelector&&t.querySelector('details'); if(d) d.open=true;
      setTimeout(function(){ t.scrollIntoView({block:'start'}); },30); }
    window.addEventListener('hashchange',reveal); reveal();
  });
})();
</script>'''


def navigation(page):
    """Year jumps, the search and the folded older years, on a page with a story stream."""
    if 'class="streammain"' not in page or 'fortress_site.py' in page:
        return page
    page = page.replace('</style>', NAV_STYLE + '</style>', 1)
    return page.replace('</body>', NAV_SCRIPT + '</body>', 1)


def review_link(page):
    """The year in review in the story page's menu."""
    if REVIEW_PAGE in page:
        return page
    return re.sub(r'(<nav class="topnav">.*?)(</nav>)', r'\1<a href="%s">The year in review</a>\2' % REVIEW_PAGE,
                  page, count=1, flags=re.S)


# ---------------------------------------------------------------- the stories and who is in them

def plain(fragment):
    text = re.sub(r'<(script|style|svg|button)\b.*?</\1>', ' ', fragment, flags=re.S)
    text = re.sub(r'<[^>]+>', ' ', text)
    return re.sub(r'\s+', ' ', html.unescape(text)).strip()


def story_index(page, page_name):
    """Every story on a page: [{id, page, kind, date, year, title, text}]."""
    rows = []
    for m in re.finditer(r'<article id="([^"]+)"([^>]*)>(.*?)</article>', page, re.S):
        aid, attrs, body = m.groups()
        if 'class="fort"' in attrs or 'diag' in attrs:
            continue
        kind = re.search(r'class="kind">(.*?)</span>(.*?)(?:·|<)', body, re.S)
        label = plain(kind.group(1)) if kind else 'Story'
        date = plain(kind.group(2)) if kind else ''
        title = re.search(r'<h4>(.*?)</h4>', body, re.S)
        year = re.search(r'year (\d{3,4})', plain(body[:600]))
        text = plain(re.sub(r'<details class="picprompt".*?</details>', ' ', body, flags=re.S))
        rows.append({'id': aid, 'page': page_name, 'kind': label, 'date': date, 'year': int(year.group(1)) if year else None,
                     'title': plain(title.group(1)) if title else '', 'text': text})
    return rows


def names_of(person):
    """The ways a story names a dwarf: the full name, and the first two words of it."""
    name = str(person.get('name') or '').strip()
    words = name.split(' ')
    out = [name]
    if len(words) >= 2:
        out.append(' '.join(words[:2]))
    return [fold(n) for n in out if len(n) > 4]


def write_story_links(directories, articles):
    """<fort>/story-links.json: {unit id: [{id, page, kind, date, title}]} for the dwarves' pages."""
    folded = [(a, fold(a['text'])) for a in articles]
    for directory in directories:
        saga = read_json(Path(directory) / 'saga.json', {}) or {}
        links = {}
        for person in (saga.get('cast') or {}).values():
            keys = names_of(person)
            if not keys:
                continue
            hits = [{k: a[k] for k in ('id', 'page', 'kind', 'date', 'title')} for a, text in folded
                    if any(k in text for k in keys)]
            if hits:
                links[str(person.get('id'))] = hits[:60]
        try:
            temp = Path(directory) / 'story-links.json.tmp'
            temp.write_text(json.dumps(links, ensure_ascii=False), encoding='utf-8')
            temp.replace(Path(directory) / 'story-links.json')
        except OSError as exc:
            print('story links not written for %s: %s' % (Path(directory).name, exc))


# ---------------------------------------------------------------- the year in review

REVIEW_STYLE = '''
.review section.year{background:var(--card,#fff);border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin:0 0 18px}
.review section.year>h2{margin:0 0 4px;font:700 24px Georgia,serif}
.review .numbers{color:var(--muted);font:13px system-ui,sans-serif;margin:0 0 10px}
.review h3{font:700 16px Georgia,serif;margin:14px 0 6px}
.review ul{margin:4px 0 8px;padding-left:20px}
.review li{margin:2px 0}
.review .minutes{font:15px/1.6 Georgia,serif;white-space:pre-wrap;border-left:4px solid #6b3fa0;padding:2px 12px;margin:6px 0}
.review details>summary{cursor:pointer;font:600 14px system-ui,sans-serif;color:#6b3fa0}
.review .grave{color:#8b1e2a;font-weight:600}
.review .pics{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.review .pics figure{margin:0}.review .pics img{width:100%;image-rendering:pixelated;border-radius:6px;border:1px solid var(--line)}
.review .pics figcaption{font:italic 13px Georgia,serif;color:var(--muted)}
.review .stories a{text-decoration:none}
.review .forthead{font:700 13px system-ui,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:22px 0 8px}
'''


def chronicle_text(directory, year):
    path = Path(directory) / 'chronicles' / ('year-%d.txt' % year)
    try:
        text = path.read_text(encoding='utf-8').strip()
    except OSError:
        return None, None
    lines = text.splitlines()
    if len(lines) > 1 and len(lines[0]) < 90:
        return lines[0].strip(), '\n'.join(lines[1:]).strip()
    return None, text


def citizens_over(directory, year):
    rows = [r for r in read_jsonl(Path(directory) / 'series.jsonl') if r.get('year') == year and r.get('citizens')]
    if not rows:
        return None
    return rows[0]['citizens'], rows[-1]['citizens'], max(r['citizens'] for r in rows)


def what_mattered(directory, year):
    """Everything storyline-wise of one year: [(heading, [lines], grave?)]."""
    from fortress_grave import fair
    directory = Path(directory)
    saga = read_json(directory / 'saga.json', {}) or {}
    beats = [b for b in saga.get('beats') or [] if b.get('year') == year]
    cast = saga.get('cast') or {}
    out = []
    try:  # The grave moments first: the heart of the year.
        from fortress_grave import moments
        grave = [m for m in moments(saga.get('beats') or []) if m.get('year') == year]
        if grave:
            out.append(('Grave moments', ['<span class="grave">%s</span> (%s): %s' % (
                esc(m['heading']), esc(m['date']), esc(fair('; '.join(m['lines'][:2])))) for m in grave], True))
    except Exception as exc:
        print('grave moments skipped in the review: %s' % exc)
    overseers = (read_json(directory / 'overseers.json', {}) or {}).get('leaders') or []
    changed = [l for l in overseers if (l.get('from') or [None])[0] == year]
    if changed:
        out.append(('The hold changed hands', ['%s took charge, %s.' % (esc(l.get('label') or l.get('name')),
                                                                        esc(game_date(*(l.get('from') or [None, None])[:2]))) for l in changed], False))
    dead = sorted([p for p in cast.values() if (p.get('death') or {}).get('year') == year],
                  key=lambda p: (p['death'].get('tick') or 0))
    if dead:
        lines = []
        for p in dead:
            d = p['death']
            cause = str(d.get('cause') or '').replace('_', ' ').lower()
            cause = {'drain blood': 'found drained of blood', 'suffocate': 'suffocated', 'bleed': 'bled to death',
                     'struck down': 'struck down', 'shot': 'shot', 'thirst': 'thirst', 'infection': 'infection',
                     'hunger': 'starved', 'drown': 'drowned', 'old age': 'old age'}.get(cause, cause)
            line = '%s, %s, %s%s' % (esc(p.get('name')), esc(str(p.get('profession') or '').lower()),
                                     esc(game_date(d.get('year'), d.get('tick'))),
                                     (' (' + esc(cause) + ')') if cause else '')
            if p.get('epitaph'):
                line += ': <i>%s</i>' % esc(p['epitaph'])
            lines.append(fair(line))
        out.append(('The dead (%d)' % len(dead), lines, True))
    try:
        beasts = (read_json(directory / 'beasts.json', {}) or {}).get('known') or {}
        seen = [b for b in beasts.values() if ((b.get('first_seen') or {}).get('year') == year)]
        if seen:
            lines = []
            for b in seen:
                text = b.get('description') or re.sub(r'^.*? has come!\s*', '', b.get('announced') or '')
                lines.append('%s, %s (%s)%s' % (esc(b.get('name') or b.get('race')), esc(b.get('kind')),
                                                esc((b.get('first_seen') or {}).get('date')),
                                                (': ' + esc(text)) if text and b.get('kind') != 'werebeast' else ''))
            out.append(('What came out of the dark', lines, True))
    except Exception as exc:
        print('beasts skipped in the review: %s' % exc)
    for kind, heading in (('birth', 'Born in the hold'), ('artifact', 'Works of legend'), ('mood', 'Strange moods')):
        rows = [b for b in beats if b.get('kind') == kind]
        if rows:
            out.append((heading, ['%s: %s' % (esc(game_date(b.get('year'), b.get('tick'))), esc(fair(b.get('text'))))
                                  for b in rows[:12]], False))
    arrived = {}
    for p in cast.values():
        first = p.get('first_seen') or []
        if first and first[0] == year:
            arrived.setdefault(SEASONS[min(3, (first[1] or 0) // SEASON)], []).append(p.get('name'))
    if arrived:
        out.append(('New faces', ['%s: %d (%s)' % (season, len(names), esc(', '.join(sorted(n for n in names if n)[:8])) +
                                                   (' and others' if len(names) > 8 else ''))
                                  for season, names in sorted(arrived.items(), key=lambda kv: SEASONS.index(kv[0]))], False))
    sieges = [b for b in beats if b.get('kind') in ('threat', 'announcement') and re.search(r'siege|ambush|has come', str(b.get('text')), re.I)]
    if sieges:
        out.append(('At the gates', ['%s: %s' % (esc(game_date(b.get('year'), b.get('tick'))), esc(fair(b.get('text'))))
                                     for b in sieges[:10]], True))
    return out


def year_in_review(directories, articles, style, title_of):
    """The year in review page: every fort's years, newest first."""
    from fortress_blog_extras import fair_picture, drained_names
    sections = []
    for directory in directories:
        directory = Path(directory)
        saga = read_json(directory / 'saga.json', {}) or {}
        years = sorted({b.get('year') for b in saga.get('beats') or [] if b.get('year') is not None}, reverse=True)
        if not years:
            continue
        fort = title_of(directory) if title_of else directory.name
        drained = drained_names(directory)
        pictures = [r for r in read_jsonl(directory / 'pictures.jsonl') if fair_picture(r, directory, drained)]
        parts = ['<p class="forthead">%s</p>' % esc(fort)]
        for year in years:
            head = ['<section class="year" id="review-%s-%d"><h2>Year %d</h2>' % (esc(directory.name), year, year)]
            people = citizens_over(directory, year)
            if people:
                head.append('<p class="numbers">%d dwarves at the start of the record of this year, %d at its end, %d at most.</p>' % people)
            title, minutes = chronicle_text(directory, year)
            if minutes:
                head.append('<h3>%s</h3><details%s><summary>The chronicle of the year%s</summary><div class="minutes">%s</div></details>' % (
                    esc(title or 'The chronicle'), ' open' if year == years[0] or year == years[min(1, len(years) - 1)] else '',
                    ', from the council\'s minutes' if re.search(r'\bminutes\b', minutes[:400], re.I) else '', esc(minutes)))
            else:
                head.append('<p class="numbers">The chronicle of this year is not written yet: it comes when the year turns.</p>')
            for heading, lines, grave in what_mattered(directory, year):
                head.append('<h3%s>%s</h3><ul>%s</ul>' % (' class="grave"' if grave else '', esc(heading),
                                                          ''.join('<li>%s</li>' % l for l in lines)))
            pics = [p for p in pictures if p.get('year') == year]
            if pics:
                head.append('<h3>Pictures</h3><div class="pics">%s</div>' % ''.join(
                    '<figure><img src="%s/%s" alt="%s" loading="lazy"><figcaption>%s</figcaption></figure>' % (
                        esc(directory.name), esc(p['file']), esc(p.get('caption')), esc(p.get('caption'))) for p in pics[:9]))
            told = [a for a in articles if a.get('year') == year and a.get('kind')]
            if told:
                head.append('<details class="stories"><summary>The %d stories of the year</summary><ul>%s</ul></details>' % (
                    len(told), ''.join('<li><a href="%s#%s">%s</a> <span class="numbers">%s, %s</span></li>' % (
                        esc(a['page']), esc(a['id']), esc(a['title'] or a['kind']), esc(a['kind']), esc(a['date']))
                        for a in reversed(told))))
            head.append('</section>')
            parts.append(''.join(head))
        sections.append(''.join(parts))
    body = ('<main class="review"><header><h1>DF Chronicles: the year in review</h1>'
            '<p>Each year of the hold on one page: the chronicle the council set down at the year\'s turning, '
            'and everything that mattered to the story, with the pictures and every story of the year.</p>'
            '<nav class="topnav"><a href="Dwarf Civilization Blog.html">&larr; Back to the story</a>'
            '<a href="Dwarf Civilization Older Forts.html">Older forts</a>'
            '<a href="Dwarf Civilization Goals.html">Goals</a><a href="Dwarf Civilization Charts.html">Charts</a></nav></header>%s'
            '<footer>Written by fortress_site.py.</footer></main>') % (''.join(sections) or '<p>No year is recorded yet.</p>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>DF Chronicles: the year in review</title><style>%s</style></head><body>%s</body></html>') % (
        style + REVIEW_STYLE, body)


UNMASK_STYLE = '.unmasked{border-bottom:1px dotted currentColor;cursor:help}'


def unmask_notes(page, root):
    """Old stories keep the name the hold knew then; once someone is found out, that name gets a
    note: 'Later found to be Own Name, a vampire (date)'. Only in text, never inside a tag."""
    try:
        import fortress_masks
        _, unmasked = fortress_masks.all_masks(root)
    except Exception:
        return page
    if not unmasked:
        return page
    names = sorted(unmasked, key=len, reverse=True)
    pattern = re.compile('|'.join(re.escape(n) for n in names))
    pieces = re.split(r'(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)', page, flags=re.S)
    for i in range(0, len(pieces), 2):
        if pattern.search(pieces[i]):
            pieces[i] = pattern.sub(lambda m: '<span class="unmasked" title="%s">%s</span>' % (
                esc('Later found to be %s, %s%s' % (unmasked[m.group(0)]['own'], unmasked[m.group(0)].get('role_words'),
                                                    (' (' + unmasked[m.group(0)]['date'] + ')') if unmasked[m.group(0)].get('date') else '')),
                m.group(0)), pieces[i])
    return ''.join(pieces).replace('</style>', UNMASK_STYLE + '</style>', 1)
