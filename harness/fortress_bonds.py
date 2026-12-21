"""Friends and grudges through the years (owner, 2026-12-19): the hold's web of friendships and
grudges as slices of a 3D stack, one slice a year. The current year sits in the middle of the view;
the year before and the year after show faded by a third, below and above; moving through the years
slides the slices down and up through the picture, so you see the web change.

Data: bonds_observe.lua (read only) gives every dwarf of the hold, living or dead, and how each feels
about the others, with the year they first met (the dead keep their bonds as they stood when they
died). A bond is drawn in a year when the two have met by then and both lived in the hold that year
(saga.json: arrival and death). Its strength is the last the game recorded, so the web shows who was
bound to whom, not how warm it was in each year.

Layout: one placement for all years, so the picture holds still while the years move. Anchors pin it:
the first seven (the founders), the long-lived dwarves who were closest to them, and leaders of the
hold who lived on a long while.
"""
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YEAR = 403200


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def store(directory, found):
    if not found or found.get('status') != 'observed':
        return None
    found['taken'] = time.time()
    path = Path(directory) / 'bonds.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(found, separators=(',', ':')), encoding='utf-8')
    temp.replace(path)
    return path


def refresh(fort):
    return store(fort.dir, fort.observe_script(fort.info, 'bonds_observe.lua', 'BONDS_RESULT:', timeout=150))


def build(directory):
    """{'years': [first, last], 'nodes': [...], 'edges': [...], 'anchors': {...}} or None."""
    directory = Path(directory)
    bonds = read_json(directory / 'bonds.json', {}) or {}
    saga = read_json(directory / 'saga.json', {}) or {}
    cast = {str(c.get('id')): c for c in (saga.get('cast') or {}).values()}
    if not bonds.get('edges') or not cast:
        return None
    now_year = bonds.get('year')
    nodes = {}
    for key, c in cast.items():
        first = c.get('first_seen') if isinstance(c.get('first_seen'), list) else None
        if not first:
            continue
        death = c.get('death') or {}
        end = death.get('year') if death else (None if c.get('alive', True) else (c.get('last_seen') or [None])[0])
        nodes[key] = {'id': key, 'name': c.get('name') or '?', 'job': str(c.get('profession') or '').lower(),
                      'from': first[0], 'to': end}
    # Undirected bonds: a grudge on either side makes it a grudge; else the warmer side's love.
    pairs = {}
    for e in bonds['edges']:
        a, b = str(e['a']), str(e['b'])
        if a not in nodes or b not in nodes:
            continue
        key = tuple(sorted((a, b)))
        grudge = (e.get('love') or 0) < 0 or (e.get('fear') or 0) >= 50  # The game's grudges: love below zero.
        warm = max(e.get('love') or 0, e.get('trust') or 0)
        if grudge or warm < 60:
            continue  # Grudges are not shown (owner, 2026-12-19); acquaintances left out, or the web is all lines.
        p = pairs.setdefault(key, {'a': key[0], 'b': key[1], 'g': 0, 'w': 0, 's': e.get('since') or 0})
        p['g'] = p['g'] or int(grudge)
        p['w'] = max(p['w'], warm)
        p['s'] = min(p['s'], e.get('since') or p['s']) if p['s'] else (e.get('since') or 0)
    # Each dwarf's three strongest friendships (and every grudge): the web's shape, not a hairball.
    best = {}
    for key, p in pairs.items():
        if p['g']:
            continue
        for k in key:
            best.setdefault(k, []).append((p['w'], key))
    keep = {key for key, p in pairs.items() if p['g']}
    for k, rows in best.items():
        keep.update(key for _, key in sorted(rows, reverse=True)[:3])
    pairs = {key: p for key, p in pairs.items() if key in keep}
    used = {k for p in pairs.values() for k in (p['a'], p['b'])}
    nodes = {k: v for k, v in nodes.items() if k in used}
    if not nodes:
        return None
    # Anchors: the first seven; the long-lived closest to them; long-lived leaders.
    beats = saga.get('beats') or []
    founding = next((b for b in beats if b.get('kind') == 'founding'), None)
    founders = [str(i) for i in (founding or {}).get('who') or [] if str(i) in nodes]
    if not founders:
        first_year = min(n['from'] for n in nodes.values())
        founders = sorted((k for k, n in nodes.items() if n['from'] == first_year), key=lambda k: int(k))
    founders = founders[:7]
    last = now_year or max(n['to'] or 0 for n in nodes.values())

    def span(k):
        n = nodes[k]
        return (n['to'] if n['to'] is not None else last) - n['from']
    close = {}
    for p in pairs.values():
        if p['g']:
            continue
        for x, y in ((p['a'], p['b']), (p['b'], p['a'])):
            if x in founders and y not in founders:
                close[y] = close.get(y, 0) + p['w']
    near = sorted((k for k in close if span(k) >= 4), key=lambda k: -(close[k] * span(k)))[:3]
    leaders = []
    for l in (read_json(directory / 'overseers.json', {}) or {}).get('leaders') or []:
        k = str(l.get('id'))
        if l.get('keeper') or k not in nodes or k in founders or k in near or k in leaders:
            continue
        if span(k) >= 4:
            leaders.append(k)
    leaders = leaders[:3]
    first = min(n['from'] for n in nodes.values())
    return {'years': [first, last], 'now': last,
            'nodes': list(nodes.values()), 'edges': list(pairs.values()),
            'anchors': {'founders': founders, 'near': near, 'leaders': leaders}}


STYLE = ('.bonds3d .bondswrap{max-width:900px;border:1px solid var(--line);border-radius:10px;background:var(--card);overflow:hidden;position:relative}'
         '.bonds3d canvas{width:100%;height:auto;display:block;cursor:grab;touch-action:none}'
         '.bonds3d .bondtip{position:absolute;pointer-events:none;background:var(--bg);border:1px solid var(--line);border-radius:6px;'
         'padding:.25rem .5rem;font-size:.8rem;display:none;white-space:nowrap}'
         '.bonds3d input{accent-color:var(--accent)}'
         '.bonds3d .stackctl{display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;margin:.6rem 0;font-size:.9rem;align-items:center}'
         '.bonds3d button{font:inherit;padding:.15rem .7rem;border:1px solid var(--line);border-radius:99px;background:var(--card);color:var(--accent);cursor:pointer}'
         '@media (min-width:900px){.bonds3d .stackrow{display:flex;gap:1.2rem;align-items:flex-start}.bonds3d .stackrow .bondswrap{flex:1;min-width:0}'
         '.bonds3d .stackctl{flex-direction:column;flex-wrap:nowrap;align-items:stretch;width:190px;margin:0;gap:1rem}'
         '.bonds3d .stackctl label{display:flex;flex-direction:column;gap:.3rem}}'
         '.bonds3d .legend{margin-top:.8rem}.bonds3d .legend span{display:inline-block;margin:0 .8rem .3rem 0;font-size:.85rem}'
         '.bonds3d .legend i{display:inline-block;width:1.1rem;height:3px;vertical-align:middle;margin-right:.3rem}')


def section(directory, fort_name=None):
    data = build(directory)
    if not data:
        return ''
    y0, y1 = data['years']
    legend = ('<span><i style="background:#3f7a2f"></i>close friends</span><span><i style="background:#8fae7a"></i>friends</span>'
              '<span><i style="background:#d2442f;height:9px;width:9px;border-radius:50%"></i>dies that year</span><span>Big dots: the founders and the anchors who hold the picture steady</span>')
    return ('<section id="bonds" class="bonds3d"><h2>Friends through the years</h2>'
            '<p class="note">%s, one slice a year from year %s to %s. The year shown is drawn in full, with the years before it stacked '
            'beneath, a couple of pixels apart and each a little fainter (the year before at two thirds; choose how many years back); years still to come stay hidden until they arrive. A red dot is a dwarf in the year they died. Each dwarf\'s three strongest friendships are drawn. Scroll or drag up and down to move through the years, drag sideways '
            'to turn it. A bond appears once the two have met and while both live in the hold; its strength is the '
            'last the game recorded. Hover a dwarf for who they are.</p>'
            '<div class="stackrow"><div class="bondswrap"><canvas id="bondcv" width="900" height="660" aria-label="The web of friends, year by year"></canvas>'
            '<div class="bondtip" id="bondtip"></div></div>'
            '<div class="stackctl"><label>Year <input type="range" id="bd-year" min="%s" max="%s" step="0.01" value="%s"> <span id="bd-yl"></span></label>'
            '<label>Turn <input type="range" id="bd-rot" min="0" max="359" value="0"></label>'
            '<label>Layer gap <input type="range" id="bd-gap" min="1" max="40" value="3"></label>'
            '<select id="bd-show" hidden><option value="f">friends</option></select>'
            '<label>Years back <input type="range" id="bd-back" min="0" max="20" value="12"> <span id="bd-backl"></span></label>'
            '<label>Play speed <input type="range" id="bd-speed" min="1" max="40" value="8"></label>'
            '<button type="button" id="bd-play">Play</button></div></div>'
            '<p class="legend">%s</p><script>var BONDS=%s;</script><script>%s</script></section>') % (
        esc(fort_name or 'The hold'), y0, y1, y0, y1, y1, legend, json.dumps(data, separators=(',', ':'), ensure_ascii=False), SCRIPT)


def esc(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


SCRIPT = r'''
(function(){
var cv=document.getElementById('bondcv'); if(!cv||!window.BONDS) return;
var ctx=cv.getContext('2d'), D=BONDS, N=D.nodes, E=D.edges, A=D.anchors, byId={};
N.forEach(function(n,i){ n.i=i; byId[n.id]=n; });
function cssv(k,f){ var v=getComputedStyle(cv).getPropertyValue(k).trim(); return v||f; }
var founders=A.founders, near=A.near, leaders=A.leaders;
// One placement for every year: anchors pinned, the rest settled by a small force layout.
var seed=7; function rnd(){ seed=(seed*16807)%2147483647; return seed/2147483647; }
N.forEach(function(n){ n.x=(rnd()-.5)*1.4; n.y=(rnd()-.5)*1.4; n.pin=false; });
founders.forEach(function(id,k){ var n=byId[id]; if(!n) return; var a=k/founders.length*Math.PI*2-Math.PI/2;
  n.x=Math.cos(a)*.78; n.y=Math.sin(a)*.78; n.pin=true; n.anchor='founder'; });
function angleOf(id){ var sx=0,sy=0; E.forEach(function(e){ if(e.g) return; var o=e.a===id?e.b:(e.b===id?e.a:null);
  if(o&&founders.indexOf(o)>=0){ var f=byId[o]; sx+=f.x*e.w; sy+=f.y*e.w; } }); return Math.atan2(sy,sx); }
near.forEach(function(id){ var n=byId[id]; if(!n) return; var a=angleOf(id); n.x=Math.cos(a)*.48; n.y=Math.sin(a)*.48; n.pin=true; n.anchor='near'; });
leaders.forEach(function(id,k){ var n=byId[id]; if(!n||n.pin) return; var a=k/Math.max(1,leaders.length)*Math.PI*2+.4;
  n.x=Math.cos(a)*.2; n.y=Math.sin(a)*.2; n.pin=true; n.anchor='leader'; });
for(var it=0;it<260;it++){
  var t=1-it/260, fx=new Float32Array(N.length), fy=new Float32Array(N.length);
  for(var i=0;i<N.length;i++){ for(var j=i+1;j<N.length;j++){ var dx=N[i].x-N[j].x, dy=N[i].y-N[j].y, d2=dx*dx+dy*dy+.002, f=.00018/d2;
    fx[i]+=dx*f; fy[i]+=dy*f; fx[j]-=dx*f; fy[j]-=dy*f; } }
  E.forEach(function(e){ var a=byId[e.a], b=byId[e.b], dx=b.x-a.x, dy=b.y-a.y, k=e.g?-.004:.03*(e.w/100);
    fx[a.i]+=dx*k; fy[a.i]+=dy*k; fx[b.i]-=dx*k; fy[b.i]-=dy*k; });
  N.forEach(function(n,i){ if(n.pin) return; fx[i]-=n.x*.03; fy[i]-=n.y*.03;
    var m=Math.sqrt(fx[i]*fx[i]+fy[i]*fy[i]), c=Math.min(m,.05*t+.002)/(m||1); n.x+=fx[i]*c; n.y+=fy[i]*c;
    var r=Math.sqrt(n.x*n.x+n.y*n.y); if(r>.95){ n.x*=.95/r; n.y*=.95/r; } });
}
var yr=document.getElementById('bd-year'), yl=document.getElementById('bd-yl'), show=document.getElementById('bd-show'),
    play=document.getElementById('bd-play'), tip=document.getElementById('bondtip');
var Y0=D.years[0], Y1=D.years[1], cur=+yr.value, SQ=.42, rot=document.getElementById('bd-rot'), gapc=document.getElementById('bd-gap'), angle=0;
function alive(n,y){ return n.from<=y && (n.to==null || n.to>=y); }
function project(n,dy){ var R=Math.min(cv.width*.42, 330), c=Math.cos(angle), s=Math.sin(angle), x=n.x*c-n.y*s, y=n.x*s+n.y*c;
  return [cv.width/2+x*R, cv.height/2+y*R*SQ+dy]; }
var drawn=[];
function layer(y,dy,alpha,full){
  if(y<Y0||y>Y1) return;
  var R=Math.min(cv.width*.42,330);
  ctx.globalAlpha=alpha*.55; ctx.fillStyle=cssv('--line','#ccc');
  ctx.beginPath(); ctx.ellipse(cv.width/2,cv.height/2+dy,R*1.04,R*SQ*1.04,0,0,Math.PI*2); ctx.lineWidth=1;
  ctx.strokeStyle=ctx.fillStyle; ctx.stroke(); ctx.globalAlpha=alpha*(full?.10:.05); ctx.fill();
  ctx.globalAlpha=alpha;
  var f=0,g=0, mode=show.value;
  E.forEach(function(e){ if(e.s>y) return; var a=byId[e.a], b=byId[e.b]; if(!alive(a,y)||!alive(b,y)) return;
    if(e.g){ g++; if(mode==='f') return; } else { f++; if(mode==='g') return; }
    var p=project(a,dy), q=project(b,dy);
    ctx.strokeStyle=e.g?'#b03a3a':(e.w>=90?'#3f7a2f':'#8fae7a'); ctx.lineWidth=e.g?1.4:(e.w>=90?1.5:.8);
    ctx.setLineDash(e.g?[4,3]:[]); ctx.beginPath(); ctx.moveTo(p[0],p[1]); ctx.lineTo(q[0],q[1]); ctx.stroke(); });
  ctx.setLineDash([]);
  var count=0, ink=cssv('--ink','#333');
  N.forEach(function(n){ if(!alive(n,y)) return; count++; var p=project(n,dy), big=!!n.anchor;
    var dies=n.to===y;  // The year a dwarf dies, their dot is red.
    ctx.fillStyle=dies?'#d2442f':(big?'#c58a3a':cssv('--muted','#888'));
    ctx.beginPath(); ctx.arc(p[0],p[1],big?5:(dies?3.6:2.4),0,Math.PI*2); ctx.fill();
    if(full){ drawn.push([p[0],p[1],n]); if(big){ ctx.fillStyle=ink; ctx.font='11px system-ui,sans-serif';
      ctx.fillText(n.name.split(' ')[0].replace(/[`'"]/g,''),p[0]+7,p[1]-5); } } });
  ctx.fillStyle=ink; ctx.font=(full?'600 14px':'12px')+' system-ui,sans-serif';
  if(full) ctx.fillText('Year '+y+'  ·  '+count+' dwarves, '+f+' friendships',12,24);

  ctx.globalAlpha=1;
}
function draw(){
  ctx.clearRect(0,0,cv.width,cv.height); drawn=[];
  // The year in the middle in full; the years before it stacked beneath, a couple of pixels apart,
  // each fainter (the one before at two thirds); years still to come are not shown.
  var GAP=+gapc.value, now=Math.round(cur), list=[];
  var back=+document.getElementById('bd-back').value; document.getElementById('bd-backl').textContent=back+(back===1?' year':' years');
  for(var y=now;y>=Math.max(Y0,now-back);y--){ var k=now-y, a=k===0?1:(2/3)*Math.pow(.8,k-1); list.push([k,y,k*GAP,a]); }
  list.sort(function(p,q){ return q[0]-p[0]; });
  list.forEach(function(l){ layer(l[1],l[2],l[3],l[0]===0); });
  yl.textContent='year '+Math.round(cur);
}
function setYear(v){ cur=Math.max(Y0,Math.min(Y1,v)); yr.value=cur; draw(); }
yr.addEventListener('input',function(){ cur=+yr.value; draw(); });
document.getElementById('bd-back').addEventListener('input',draw);
yr.step='1';
show.addEventListener('change',draw);
cv.addEventListener('wheel',function(e){ e.preventDefault(); setYear(cur+(e.deltaY>0?-.12:.12)); },{passive:false});
var dragging=false, lastY=0, lastX=0;
cv.addEventListener('pointerdown',function(e){ dragging=true; lastY=e.clientY; lastX=e.clientX; cv.setPointerCapture(e.pointerId); });
rot.addEventListener('input',function(){ angle=+rot.value*Math.PI/180; draw(); }); gapc.addEventListener('input',draw);
cv.addEventListener('pointerup',function(){ dragging=false; snap(); });
cv.addEventListener('pointermove',function(e){
  var r=cv.getBoundingClientRect(), sx=cv.width/r.width, mx=(e.clientX-r.left)*sx, my=(e.clientY-r.top)*sx;
  if(dragging){ var dx=e.clientX-lastX, dy=e.clientY-lastY;
    if(Math.abs(dx)>Math.abs(dy)){ angle+=dx*.01; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); }
    else setYear(cur+dy*sx/Math.max(30,+gapc.value)); lastX=e.clientX; lastY=e.clientY; tip.style.display='none'; return; }
  var best=null, bd=64; drawn.forEach(function(p){ var d=(p[0]-mx)*(p[0]-mx)+(p[1]-my)*(p[1]-my); if(d<bd){ bd=d; best=p; } });
  if(best){ var n=best[2], y=Math.round(cur), f=0, g=0;
    E.forEach(function(e){ if(e.s>y||(e.a!==n.id&&e.b!==n.id)) return; var o=byId[e.a===n.id?e.b:e.a]; if(!alive(o,y)) return; if(e.g) g++; else f++; });
    tip.innerHTML=n.name+(n.job?', '+n.job:'')+'<br>in the hold '+n.from+'–'+(n.to==null?'now':n.to)+' · year '+y+': '+f+' friends'+
      (n.anchor?'<br><i>'+({founder:'a founder',near:'close to the founders',leader:'a leader of the hold'})[n.anchor]+'</i>':'');
    tip.style.display='block'; tip.style.left=(best[0]/sx+12)+'px'; tip.style.top=(best[1]/sx+12)+'px'; }
  else tip.style.display='none'; });
cv.addEventListener('pointerleave',function(){ tip.style.display='none'; });
var anim=null;
function snap(){ var target=Math.round(cur), from=cur, t0=performance.now();
  (function step(now){ var k=Math.min(1,(now-t0)/250); cur=from+(target-from)*k; yr.value=cur; draw(); if(k<1) requestAnimationFrame(step); })(t0); }
var speed=document.getElementById('bd-speed');
// It plays by itself and loops, resting two seconds on the last year (owner, 2026-12-21 20:14); Stop, or moving
// through the years by hand, stops it. It only runs while on screen.
var hold=null, seen=true;
if('IntersectionObserver' in window) new IntersectionObserver(function(es){ seen=es[0].isIntersecting; }).observe(cv);
function stop(){ if(anim) cancelAnimationFrame(anim); if(hold) clearTimeout(hold); anim=hold=null; play.textContent='Play'; }
function run(){ play.textContent='Stop';
  (function step(){ if(!seen){ anim=requestAnimationFrame(step); return; }
    cur+=(+speed.value)*.01;
    if(cur>=Y1){ cur=Y1; yr.value=cur; draw(); anim=null;
      hold=setTimeout(function(){ hold=null; cur=Y0; yr.value=cur; draw(); run(); },2000); return; }
    yr.value=cur; draw(); anim=requestAnimationFrame(step); })(); }
play.addEventListener('click',function(){ if(anim||hold){ stop(); return; } if(cur>=Y1) cur=Y0; run(); });
yr.addEventListener('input',stop);
cv.addEventListener('wheel',stop,{passive:true});
cv.addEventListener('pointermove',function(e){ if(dragging&&Math.abs(e.movementY)>Math.abs(e.movementX)&&(anim||hold)) stop(); });
draw();
if(Y1>Y0){ cur=Y0; yr.value=cur; draw(); run(); }
})();
'''


def inject(page, directory, fort_name=None):
    """Put the web through the years on the charts page, after the 3D fort (or the header)."""
    if 'id="bonds"' in page:
        page = re.sub(r'<section id="bonds".*?</section>', '', page, flags=re.S)
    html = section(directory, fort_name)
    if not html:
        return page
    if STYLE not in page:
        page = page.replace('</style>', STYLE + '</style>', 1)
    end = page.find('</section>', page.find('id="fort3d"')) if 'id="fort3d"' in page else -1
    if end >= 0:
        page = page[:end + len('</section>')] + html + page[end + len('</section>'):]
    else:
        page = page.replace('</header>', '</header>' + html, 1)
    if '#bonds"' not in page:
        page = re.sub(r'(<nav class="topnav">.*?)(</nav>)', r'\1<a href="#bonds">Friends through the years</a>\2', page, count=1, flags=re.S)
    return page
