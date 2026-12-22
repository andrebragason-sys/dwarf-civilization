"""Four views of the hold for the charts page (owner, 2026-12-22: "go with the first four ... they need to look much
more beautiful than the current examples, and be examples of good design").

  The hold in motion        the footsteps set flowing: sparks run along the tiles the dwarves walk most, floor by floor
                            (steps.json heat; stack.json for the floor plan).
  Where life moved          one ridge a month, rising where the dwarves spent their time, shallow to deep (steps.json
                            heat_m): when the peaks drift right, the hold was moving deeper.
  The hold's lifeline       after Minard's march on Moscow: one band whose width is the hold's people, layered by how
                            they felt; threads joining from above are arrivals, threads falling away below the dead;
                            beneath, the drink in the stores (series.jsonl, saga.json cast).
  What the hold is doing    every dwarf a dot, gathered with the others doing the same thing, season by season
                            (steps.json days, series.jsonl for how many lived here).

Read-only: everything comes from files the syncer and the harness already write. Fair play: deaths are counted by
cause in plain words; no names, no killers.
"""
import json
import math
from pathlib import Path

TICKS_YEAR = 403200
SEASONS = ('Spring', 'Summer', 'Autumn', 'Winter')
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian')
CAUSES = {'THIRST': 'of thirst', 'SUFFOCATE': 'suffocated', 'BLEED': 'bled to death', 'STRUCK_DOWN': 'struck down',
          'DRAIN_BLOOD': 'drained of blood', 'INFECTION': 'of infection', 'CAVEIN': 'in a cave-in', 'COLLISION': 'in a fall',
          'STARVE': 'of hunger', 'OLD_AGE': 'of old age', 'DROWN': 'drowned', 'MELT': 'of heat', 'BURN': 'burned',
          'EXEC': 'executed', 'FALLING_OBJECT': 'under a falling object', 'EXHAUSTION': 'of exhaustion'}
# What the dwarves were doing, as fortress_almanac counts it, in the order the groups stand round the view:
# rest on the left, the hall's life below, work on the right, the soldiers above.
DOING = (('idle', 'Idle', '#9a9085'), ('soldiering', 'Soldiering', '#b23a2e'), ('other work', 'Other work', '#a07cb0'),
         ('working the stone', 'Working the stone', '#7d90a6'), ('building and making', 'Building and crafts', '#b8683a'),
         ('hauling', 'Hauling', '#a8895a'), ('food and farming', 'Farming and food', '#7f9a3e'),
         ('eating and drinking', 'Eating and drinking', '#d0913f'), ('socialising', 'Socialising', '#c8697f'),
         ('healing and resting', 'Healing', '#4f9a8c'), ('sleeping', 'Sleeping', '#6f74b8'))


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    out = []
    try:
        with Path(path).open(encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def esc(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def median(values):
    s = sorted(values)
    return s[len(s) // 2] if s else 0


def section(sid, title, note, body):
    return '<section id="%s" class="survey vista"><h2>%s</h2><p class="note">%s</p>%s</section>' % (sid, esc(title), note, body)


# ----------------------------------------------------------------------------------------------- the hold in motion

def flow_payload(directory, most=24):
    """Every floor walked on (its share of all footsteps at least half a percent, at most 24), cropped to where the
    feet go: each floor's footsteps as [x, y, count] and its plan (f floor, w built wall) run-length coded."""
    steps = read_json(Path(directory) / 'steps.json', {}) or {}
    heat = steps.get('heat') or {}
    off = steps.get('offset')
    total = {}
    for zs in heat.values():
        for z, tiles in (zs or {}).items():
            t = total.setdefault(int(z), {})
            for key, n in tiles.items():
                t[key] = t.get(key, 0) + n
    if not total:
        return None
    sums = {z: sum(t.values()) for z, t in total.items()}
    whole = sum(sums.values()) or 1
    keep = sorted(sorted((z for z in sums if sums[z] >= whole * 0.005), key=lambda z: -sums[z])[:most])
    if not keep:
        return None
    pts = {z: [(int(k.split(',')[0]), int(k.split(',')[1]), n) for k, n in total[z].items()] for z in keep}
    xs = [p[0] for z in keep for p in pts[z]]
    ys = [p[1] for z in keep for p in pts[z]]
    x0, x1, y0, y1 = min(xs) - 4, max(xs) + 4, min(ys) - 4, max(ys) + 4
    w, h = x1 - x0 + 1, y1 - y0 + 1
    stack = read_json(Path(directory) / 'stack.json', {}) or {}
    plans = {}
    try:
        from fortress_stack import unrle, rle
        for level in stack.get('levels') or []:
            if int(level['z']) in keep:
                plans[int(level['z'])] = [unrle(r) for r in level['rows']]
    except Exception:
        plans, rle = {}, None
    sx0, sy0 = int(stack.get('x0') or 0), int(stack.get('y0') or 0)
    floors = []
    for z in keep:
        rows = plans.get(z) or []
        plan = []
        for y in range(y0, y1 + 1):
            line = []
            for x in range(x0, x1 + 1):
                ry, rx = y - sy0, x - sx0
                ch = rows[ry][rx] if 0 <= ry < len(rows) and 0 <= rx < len(rows[ry]) else '?'
                line.append('w' if ch in '=|' else 'f' if ch in '.+<>X^vWFbtcdO' else 'n')  # Grass, trees, water: not the plan.
            plan.append(rle(''.join(line)) if rle else ''.join(line))
        floors.append({'z': z, 'name': ('Elevation %d' % (z + off)) if isinstance(off, int) else 'level %d' % z,
                       'steps': sums[z], 't': [[x - x0, y - y0, n] for x, y, n in pts[z]], 'plan': plan})
    return {'w': w, 'h': h, 'floors': floors}


def flow_section(directory):
    data = flow_payload(directory)
    if not data:
        return ''
    body = ('<div class="steprow vflow"><div class="stepwrap"><canvas id="vf-cv" role="img" '
            'aria-label="Every floor the dwarves walk, stacked, with their foot traffic flowing as sparks"></canvas>'
            '<div class="zoomctl"><button type="button" id="vf-zin" title="Zoom in" aria-label="Zoom in">+</button>'
            '<button type="button" id="vf-zout" title="Zoom out" aria-label="Zoom out">&minus;</button>'
            '<button type="button" id="vf-zfit" title="Fit" aria-label="Fit">&#10530;</button></div></div>'
            '<div class="stepctl"><label class="chk"><input type="checkbox" id="vf-3d" checked> 3D</label>'
            '<label id="vf-floorrow">Floor <select id="vf-floor"></select></label>'
            '<label id="vf-rotrow">Turn <input type="range" id="vf-rot" min="0" max="359" value="35"></label>'
            '<label id="vf-gaprow">Floor height <input type="range" id="vf-gap" min="2" max="40" value="22"></label>'
            '<label class="chk" id="vf-spinrow"><input type="checkbox" id="vf-spin" checked> Spin</label>'
            '<p class="note" id="vf-info"></p></div></div>'
            '<p class="heatkey"><span>Few feet</span><em class="heatbar"></em><span>Many feet</span></p>'
            '<script>window.VISTA_FLOW=%s;</script><script>%s</script>') % (dumps(data), FLOW_JS)
    return section('vista-flow', 'The hold in motion',
                   'Every footstep counted since the dwarves were first watched, set flowing again on every floor they '
                   'walk, stacked as in the 3D fort: each spark runs along the tiles the dwarves walk most, gold where '
                   'hundreds of feet have passed and violet where few have, and the faint lines are each floor\'s halls '
                   'and walls. Drag to turn it; untick 3D to look down on one floor.', body)


FLOW_JS = r'''
(function(){
var D=window.VISTA_FLOW, cv=document.getElementById('vf-cv'); if(!D||!cv||!D.floors.length) return;
var ctx=cv.getContext('2d'), F=D.floors, W=D.w, H=D.h, R=4, NF=F.length, dpr=Math.min(2,window.devicePixelRatio||1);
var $=function(id){ return document.getElementById(id); };
var d3=$('vf-3d'), fl=$('vf-floor'), rot=$('vf-rot'), gap=$('vf-gap'), spin=$('vf-spin'), info=$('vf-info');
var still=matchMedia('(prefers-reduced-motion: reduce)').matches, seen=true;
if(still) spin.checked=false;
if('IntersectionObserver' in window) new IntersectionObserver(function(es){ seen=es[0].isIntersecting; }).observe(cv);
function unrle(r){ return r.replace(/(\D)(\d*)/g,function(m,c,n){ return c.repeat(n?+n:1); }); }
var MAX=1, TOT=0; F.forEach(function(f){ f.g=new Float32Array(W*H); f.t.forEach(function(p){ f.g[p[1]*W+p[0]]=p[2]; if(p[2]>MAX) MAX=p[2]; }); TOT+=f.steps; });
var LM=Math.log(1+MAX); function lv(n){ return n>0?Math.log(1+n)/LM:0; }
function ramp(t){ var c=[[60,40,140],[150,45,150],[215,70,90],[245,130,50],[255,205,90],[255,245,200]], k=Math.min(4.999,Math.max(0,t)*5), i=k|0, f=k-i, a=c[i], b=c[i+1];
  return [a[0]+(b[0]-a[0])*f|0, a[1]+(b[1]-a[1])*f|0, a[2]+(b[2]-a[2])*f|0]; }
F.forEach(function(f){
  var base=document.createElement('canvas'); base.width=W*R; base.height=H*R; var bx=base.getContext('2d'), rows=f.plan.map(unrle);
  var near=new Uint8Array(W*H); f.t.forEach(function(p){ for(var b=-2;b<=2;b++) for(var a=-2;a<=2;a++){ var i=p[0]+a, j=p[1]+b; if(i>=0&&j>=0&&i<W&&j<H) near[j*W+i]=1; } });
  for(var j=0;j<H;j++){ var r=rows[j]||''; for(var i=0;i<W;i++){ if(!near[j*W+i]) continue; var c=r.charAt(i);
    if(c==='f'){ bx.fillStyle='rgba(70,120,210,0.14)'; bx.fillRect(i*R,j*R,R,R); } else if(c==='w'){ bx.fillStyle='rgba(110,160,240,0.26)'; bx.fillRect(i*R,j*R,R,R); } } }
  var g=document.createElement('canvas'); g.width=W; g.height=H; var gx=g.getContext('2d'), im=gx.createImageData(W,H);
  for(var q=0;q<f.g.length;q++){ if(!f.g[q]) continue; var l=lv(f.g[q]), c2=ramp(l); im.data[q*4]=c2[0]; im.data[q*4+1]=c2[1]; im.data[q*4+2]=c2[2]; im.data[q*4+3]=Math.round(50+150*l); }
  gx.putImageData(im,0,0); bx.globalAlpha=0.5; bx.imageSmoothingEnabled=true; bx.drawImage(g,0,0,W*R,H*R); bx.globalAlpha=1;
  f.base=base; f.sp=document.createElement('canvas'); f.sp.width=W*R; f.sp.height=H*R; f.sx=f.sp.getContext('2d');
  f.cells=[]; var ws=0; for(var q=0;q<f.g.length;q++) if(f.g[q]){ ws+=Math.pow(f.g[q],0.8); f.cells.push([q,ws]); } f.ws=ws;
  var n=Math.round(Math.max(10,Math.min(f.cells.length*1.2,1500*f.steps/TOT)));
  f.P=[]; for(var k=0;k<n;k++){ var p={}; spawn(f,p); p.life=Math.random()*p.life; f.P.push(p); } });
function spawn(f,p){ var r=Math.random()*f.ws, lo=0, hi=f.cells.length-1; while(lo<hi){ var m=(lo+hi)>>1; if(f.cells[m][1]<r) lo=m+1; else hi=m; }
  var q=f.cells[lo][0]; p.i=q%W; p.j=(q/W)|0; p.x=p.i+.5; p.y=p.j+.5; p.ti=p.i; p.tj=p.j; p.di=0; p.dj=0; p.life=80+Math.random()*220; p.v=0.05+Math.random()*0.07; }
function at(f,i,j){ return (i<0||j<0||i>=W||j>=H)?0:f.g[j*W+i]; }
function next(f,p){ var best=[], tot=0;
  for(var dj=-1;dj<=1;dj++) for(var di=-1;di<=1;di++){ if(!di&&!dj) continue; var h=at(f,p.i+di,p.j+dj); if(!h) continue;
    var keep=(p.di||p.dj)?(di*p.di+dj*p.dj)/(Math.hypot(di,dj)*Math.hypot(p.di,p.dj)):0; if(keep<0) continue;
    var w=Math.pow(lv(h)+0.05,2)*(0.3+4*keep*keep)/(di&&dj?1.4:1); tot+=w; best.push([di,dj,w]); }
  if(!best.length){ if(p.di||p.dj){ p.di=0; p.dj=0; next(f,p); return; } spawn(f,p); return; }
  var r=Math.random()*tot, k=0; for(;k<best.length;k++){ r-=best[k][2]; if(r<=0) break; }
  var b=best[Math.min(k,best.length-1)]; p.di=b[0]; p.dj=b[1]; p.ti=p.i+b[0]; p.tj=p.j+b[1]; }
function step(){ F.forEach(function(f){ var x=f.sx;
  x.globalCompositeOperation='destination-out'; x.fillStyle='rgba(0,0,0,0.13)'; x.fillRect(0,0,W*R,H*R); x.globalCompositeOperation='lighter';
  for(var k=0;k<f.P.length;k++){ var p=f.P[k], tx=p.ti+.5, ty=p.tj+.5, dx=tx-p.x, dy=ty-p.y, d=Math.hypot(dx,dy);
    if(d<p.v){ p.i=p.ti; p.j=p.tj; p.x=tx; p.y=ty; next(f,p); } else { p.x+=dx/d*p.v; p.y+=dy/d*p.v; }
    if(--p.life<0){ spawn(f,p); continue; }
    var l=lv(at(f,p.i,p.j)), c=ramp(0.25+0.75*l), a=Math.min(1,p.life/40);
    x.fillStyle='rgba('+c[0]+','+c[1]+','+c[2]+','+((0.18+0.3*l-0.12*l*l)*a).toFixed(3)+')';
    x.beginPath(); x.arc(p.x*R,p.y*R,R*(0.2+0.18*l),0,6.283); x.fill(); }
  x.globalCompositeOperation='source-over'; }); }
// The centre and fit: where the feet are, the middle 80% (stray walks do not pull it), as in the heatmap.
var CORE=(function(){ var pts=[], tot=0; F.forEach(function(f,fi){ f.t.forEach(function(p){ pts.push([p[0],p[1],fi,p[2]]); tot+=p[2]; }); });
  function q(k,fr){ var s=pts.slice().sort(function(a,b){ return a[k]-b[k]; }), acc=0; for(var i=0;i<s.length;i++){ acc+=s[i][3]; if(acc>=fr*tot) return s[i][k]; } return s[s.length-1][k]; }
  var x0=q(0,.1),x1=q(0,.9),y0=q(1,.1),y1=q(1,.9); return {x:(x0+x1)/2+.5,y:(y0+y1)/2+.5,span:Math.max(16,(x1-x0)*1.6,(y1-y0)*1.6),f0:q(2,.1),f1:q(2,.9)}; })();
F.slice().reverse().forEach(function(f){ var o=document.createElement('option'); o.value=F.indexOf(f); o.textContent=f.name+' ('+f.steps.toLocaleString()+')'; fl.appendChild(o); });
fl.value=F.reduce(function(a,f,i){ return f.steps>F[a].steps?i:a; },0);
info.textContent=TOT.toLocaleString()+' footsteps on '+NF+' floors, '+F[0].name.replace('Elevation ','Elevation ')+' to '+F[NF-1].name.replace('Elevation ','')+'.';
var ZOOM=1, angle=+rot.value*Math.PI/180, CW=0, CH=0;
function layout(){ var w=cv.clientWidth||900; CW=Math.round(w*dpr); CH=Math.round(Math.min(720,Math.max(340,w*0.8))*dpr); cv.width=CW; cv.height=CH; cv.style.height=(CH/dpr)+'px'; }
function draw(){ ctx.setTransform(1,0,0,1,0,0); ctx.globalCompositeOperation='source-over'; ctx.fillStyle='#07080f'; ctx.fillRect(0,0,CW,CH); ctx.imageSmoothingEnabled=true;
  if(!d3.checked){ var f=F[+fl.value], s=Math.min(CW/(CORE.span*1.1),CH/(CORE.span*1.1))*ZOOM;
    ctx.setTransform(s/R,0,0,s/R,CW/2-CORE.x*s,CH/2-CORE.y*s); ctx.drawImage(f.base,0,0); ctx.globalCompositeOperation='lighter'; ctx.drawImage(f.sp,0,0); ctx.globalCompositeOperation='source-over'; return; }
  var g=+gap.value*dpr*Math.min(1,CW/dpr/700), G=g*ZOOM, depth=CORE.f1-CORE.f0, mid=(CORE.f0+CORE.f1)/2;
  var scale=Math.max(1,Math.min(CW*0.92/(CORE.span*1.45),Math.max(CH*0.3,CH*0.9-depth*g)/(CORE.span*0.75)))*ZOOM, base=CH/2+mid*G;
  for(var i=0;i<NF;i++){ ctx.setTransform(1,0,0,1,CW/2,base-i*G); ctx.scale(scale/R,scale*0.5/R); ctx.rotate(angle);
    ctx.globalCompositeOperation='source-over'; ctx.globalAlpha=0.5+0.5*(NF>1?i/(NF-1):1); ctx.drawImage(F[i].base,-CORE.x*R,-CORE.y*R); ctx.globalAlpha=1;
    ctx.globalCompositeOperation='lighter'; ctx.drawImage(F[i].sp,-CORE.x*R,-CORE.y*R); }
  ctx.globalCompositeOperation='source-over'; }
function mode(){ var on=d3.checked; ['vf-rotrow','vf-gaprow','vf-spinrow'].forEach(function(id){ $(id).style.display=on?'':'none'; }); $('vf-floorrow').style.display=on?'none':''; draw(); }
var dragging=false, lastX=0;
cv.addEventListener('pointerdown',function(e){ if(!d3.checked) return; dragging=true; lastX=e.clientX; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove',function(e){ if(!dragging) return; angle+=(e.clientX-lastX)*0.01; lastX=e.clientX; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); if(still) draw(); });
cv.addEventListener('pointerup',function(){ dragging=false; });
rot.addEventListener('input',function(){ angle=+rot.value*Math.PI/180; draw(); }); gap.addEventListener('input',draw);
fl.addEventListener('change',draw); d3.addEventListener('change',mode);
function zoom(f){ ZOOM=f?Math.max(0.3,Math.min(8,ZOOM*f)):1; draw(); }
$('vf-zin').addEventListener('click',function(){ zoom(1.25); }); $('vf-zout').addEventListener('click',function(){ zoom(0.8); }); $('vf-zfit').addEventListener('click',function(){ zoom(0); });
var lastW=0; function fit(){ var w=cv.clientWidth; if(w&&w!==lastW){ lastW=w; layout(); draw(); } }
if('ResizeObserver' in window) new ResizeObserver(fit).observe(cv.parentNode); else window.addEventListener('resize',fit);
if(still){ for(var s=0;s<160;s++) step(); }
function loop(){ if(seen&&!still){ step(); if(spin.checked&&d3.checked&&!dragging){ angle+=0.0016; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); } draw(); } requestAnimationFrame(loop); }
layout(); mode(); fit(); requestAnimationFrame(loop);
})();
'''


# ----------------------------------------------------------------------------------------------- where life moved

def ridges_payload(directory):
    steps = read_json(Path(directory) / 'steps.json', {}) or {}
    months = steps.get('heat_m') or {}
    off = steps.get('offset') if isinstance(steps.get('offset'), int) else 0
    if len(months) < 3:
        return None
    per = []
    whole = {}
    for key in sorted(months, key=lambda k: tuple(int(v) for v in k.split('-'))):
        year, month = (int(v) for v in key.split('-'))
        counts = {int(z): sum(t.values()) for z, t in (months[key] or {}).items()}
        n = sum(counts.values())
        if n < 50:
            continue
        for z, c in counts.items():
            whole[z] = whole.get(z, 0) + c
        per.append((year, month, counts, n))
    if len(per) < 3:
        return None
    total = sum(whole.values())
    used = sorted(z for z, c in whole.items() if c >= total * 0.002)
    if not used:
        return None
    top, bottom = max(used) + 1, min(used) - 1   # Shallow on the left, deep on the right.
    zs = list(range(top, bottom - 1, -1))
    rows = []
    for year, month, counts, n in per:
        rows.append({'label': '%s %d' % (MONTHS[month % 12], year), 'y': year, 'm': month,
                     's': [round(counts.get(z, 0) / n, 4) for z in zs]})
    return {'zs': [z + off for z in zs], 'rows': rows}


def ridges_section(directory):
    data = ridges_payload(directory)
    if not data:
        return ''
    body = ('<div class="vridges"><div id="vr-svg"></div><p class="vreadout" id="vr-read" aria-live="polite" aria-atomic="true">&nbsp;</p></div>'
            '<script>window.VISTA_RIDGES=%s;</script><script>%s</script>') % (dumps(data), RIDGES_JS)
    return section('vista-ridges', 'Where life moved, month by month',
                   'Each line is one month of the hold\'s life, the first month the dwarves were watched at the top and '
                   'this month at the bottom. A line rises where the dwarves spent their time, from the shallow floors on '
                   'the left to the deep ones on the right: where the peaks drift right, the hold was moving deeper; where '
                   'they split, life was spread over several halls. Point at a line to read its month.', body)


RIDGES_JS = r'''
(function(){
var D=window.VISTA_RIDGES, box=document.getElementById('vr-svg'), read=document.getElementById('vr-read'); if(!D||!box) return;
var Z=D.zs, R=D.rows, n=R.length, drawnW=0;
function render(){ var W=Math.max(320,Math.round(box.clientWidth||900)); if(W===drawnW) return; drawnW=W;
var narrow=W<600, L=narrow?44:96, Rt=narrow?10:24, gap=narrow?Math.max(5,Math.min(9,420/n)):Math.max(7,Math.min(12,560/n)), amp=Math.max(narrow?34:48,gap*6.5), T=amp+44;
var H=T+gap*(n-1)+46, PW=W-L-Rt, step=PW/(Z.length-1), SM=0.55, SAMP=Math.round(PW/3);
var peak=0; R.forEach(function(r){ r.s.forEach(function(v){ if(v>peak) peak=v; }); });
function dens(s,u){ var t=0; for(var k=0;k<s.length;k++){ if(!s[k]) continue; var d=u-k; if(d>4||d<-4) continue; t+=s[k]*Math.exp(-d*d/(2*SM*SM)); } return t; }
var top=0; R.forEach(function(r){ r.pts=[]; for(var q=0;q<=SAMP;q++){ var u=q/SAMP*(Z.length-1), v=dens(r.s,u); r.pts.push(v); if(v>top) top=v; } });
var out='', lab='', ink='var(--ink)', bg='var(--bg)';
var every=narrow?10:5; for(var e=Math.ceil(Z[Z.length-1]/every)*every; e<=Z[0]; e+=every){ var xi=L+(Z[0]-e)*step;
  out+='<line x1="'+xi+'" y1="'+(T-amp-6)+'" x2="'+xi+'" y2="'+(H-30)+'" stroke="var(--line)" stroke-width="1"/>';
  lab+='<text x="'+xi+'" y="'+(H-12)+'" text-anchor="middle" class="vt">'+e+'</text>'; }
lab+='<text x="'+L+'" y="'+(H-12)+'" text-anchor="end" class="vt" dx="'+(narrow?-6:-14)+'">'+(narrow?'Elev.':'Elevation')+'</text>';
lab+='<text x="'+L+'" y="'+(T-amp-16)+'" class="vt">\u2190 shallower</text><text x="'+(W-Rt)+'" y="'+(T-amp-16)+'" text-anchor="end" class="vt">deeper \u2192</text>';
R.forEach(function(r,i){ var y0=T+i*gap, d='M'+L+' '+y0;
  r.pts.forEach(function(v,q){ d+=' L'+(L+q/SAMP*PW).toFixed(1)+' '+(y0-v/top*amp).toFixed(1); });
  var last=i===n-1;
  out+='<path class="vrow" data-i="'+i+'" d="'+d+' L'+(W-Rt)+' '+y0+' Z" fill="'+bg+'" stroke="'+(last?'var(--accent)':ink)+'" stroke-width="'+(last?1.6:1)+'" stroke-linejoin="round"/>';
  if(r.m===0||i===0) out+='<text x="'+(L-(narrow?6:14))+'" y="'+(y0+4)+'" text-anchor="end" class="vy">'+r.y+'</text>';
});
box.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" width="100%" role="img" aria-label="Ridgelines, one per month from '+R[0].label+' to '+R[n-1].label+', showing at which depths the dwarves spent their time">'+out+lab+
  '<path id="vr-hi" d="" fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linejoin="round" pointer-events="none"/></svg>';
var svg=box.firstChild, hi=document.getElementById('vr-hi'), paths=[].slice.call(svg.querySelectorAll('.vrow'));
function show(i){ if(i<0||i>=n){ hi.setAttribute('d',''); read.innerHTML='&nbsp;'; return; }
  var r=R[i], best=0; r.s.forEach(function(v,k){ if(v>r.s[best]) best=k; });
  hi.setAttribute('d',paths[i].getAttribute('d').replace(/ Z$/,''));
  read.textContent=r.label+': busiest at Elevation '+Z[best]+' ('+Math.round(r.s[best]*100)+'% of the footsteps)'; }
svg.addEventListener('pointermove',function(e){ var b=svg.getBoundingClientRect(), y=(e.clientY-b.top)*H/b.height;
  show(Math.max(0,Math.min(n-1,Math.round((y-T+amp*0.25)/gap)))); });
svg.addEventListener('pointerleave',function(){ show(n-1); });
show(n-1);
}
render(); var rt; window.addEventListener('resize',function(){ clearTimeout(rt); rt=setTimeout(render,150); });
})();
'''


# ----------------------------------------------------------------------------------------------- the hold's lifeline

def lifeline_payload(directory):
    rows = read_jsonl(Path(directory) / 'series.jsonl')
    rows = [r for r in rows if isinstance(r.get('year'), int) and isinstance(r.get('tick'), int) and r.get('citizens') is not None]
    if len(rows) < 10:
        return None
    months = {}
    for r in rows:
        key = r['year'] * 12 + r['tick'] // (TICKS_YEAR // 12)
        months.setdefault(key, []).append(r)
    pts = []
    for key in sorted(months):
        group = months[key]
        pop = median([r['citizens'] for r in group])
        drink = median([r.get('drink') or 0 for r in group])
        mood = [0.0, 0.0, 0.0, 0.0]
        for r in group:
            m = r.get('mood') or {}
            vals = [m.get('content', 0), m.get('getting_by', 0), m.get('unhappy', 0), m.get('miserable', 0)]
            tot = sum(vals) or 1
            for i, v in enumerate(vals):
                mood[i] += v / tot / len(group)
        pts.append([round(key / 12 + 1 / 24, 3), pop, drink] + [round(v, 3) for v in mood])
    saga = read_json(Path(directory) / 'saga.json', {}) or {}
    cast = (saga.get('cast') or {}).values()
    deaths, arrivals = {}, {}
    first = min((tuple(c.get('first_seen') or (9999, 0)) for c in cast), default=(0, 0))
    for c in cast:
        seen = c.get('first_seen')
        if isinstance(seen, list) and len(seen) == 2 and tuple(seen) != first and (seen[0], seen[1] // (TICKS_YEAR // 4)) != (first[0], first[1] // (TICKS_YEAR // 4)):
            k = seen[0] * 4 + seen[1] // (TICKS_YEAR // 4)
            arrivals[k] = arrivals.get(k, 0) + 1
        death = c.get('death') if not c.get('alive', True) else None
        if isinstance(death, dict) and isinstance(death.get('year'), int):
            k = death['year'] * 4 + int(death.get('tick') or 0) // (TICKS_YEAR // 4)
            cause = CAUSES.get(str(death.get('cause') or '').upper(), 'of causes unknown')
            deaths.setdefault(k, {})
            deaths[k][cause] = deaths[k].get(cause, 0) + 1
    season = lambda k: '%s %d' % (SEASONS[k % 4], k // 4)
    return {'pts': pts,
            'deaths': [[round(k / 4 + 1 / 8, 3), season(k), sum(v.values()), v] for k, v in sorted(deaths.items())],
            'arrivals': [[round(k / 4 + 1 / 8, 3), season(k), v] for k, v in sorted(arrivals.items())],
            'founders': pts[0][1], 'start': rows[0]['year']}


def lifeline_section(directory, fort_name=None):
    data = lifeline_payload(directory)
    if not data:
        return ''
    legend = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, n) for n, c in (
        ('Content', '#d9a441'), ('Getting by', '#cdb894'), ('Unhappy', '#b8743f'), ('Miserable', '#8e3b2a')))
    body = ('<div class="vlife"><div class="vlife-stage" id="vl-svg"></div><div class="vtip" id="vl-tip" hidden></div>'
            '<p class="vlegend">%s<span class="vthread up">Arrivals</span><span class="vthread down">The dead</span>'
            '<span class="vthread drink">Drink in the stores</span></p></div>'
            '<script>window.VISTA_LIFE=%s;</script><script>%s</script>') % (legend, dumps(data), LIFE_JS)
    return section('vista-life', "The hold's lifeline",
                   'After Charles Minard\'s famous map of Napoleon\'s march on Moscow. The band is the hold itself: its '
                   'width is how many dwarves lived here, from the %d founders in %d to today, and its colours are how '
                   'they felt. Threads joining from above are migrants and newborns arriving; threads falling away below '
                   'are the dead, the thicker the more. Beneath it runs the hold\'s other lifeline, the drink in the '
                   'stores, with the worst losses dotted down to it. Point anywhere along it to read that season.'
                   % (data['founders'], data['start']), body)


LIFE_JS = r'''
(function(){
var D=window.VISTA_LIFE, box=document.getElementById('vl-svg'), tip=document.getElementById('vl-tip'); if(!D||!box) return;
var P=D.pts, drawnW=0;
function render(){ var W=Math.max(320,Math.round(box.clientWidth||900)); if(W===drawnW) return; drawnW=W;
var narrow=W<640, L=narrow?6:36, Rt=narrow?46:78, BAND=narrow?120:180, CY=(narrow?40:56)+BAND*0.72, DT=CY+BAND/2+(narrow?110:150), DB=DT+(narrow?56:80), H=DB+40;
var t0=P[0][0]-0.1, t1=P[P.length-1][0]+0.1, maxp=0, maxd=1;
P.forEach(function(p){ if(p[1]>maxp) maxp=p[1]; if(p[2]>maxd) maxd=p[2]; });
var K=BAND/maxp; function X(t){ return L+(t-t0)/(t1-t0)*(W-L-Rt); }
var sm=P.map(function(p,i){ var a=P[Math.max(0,i-1)], b=P[Math.min(P.length-1,i+1)]; return [p[0],(a[1]+2*p[1]+b[1])/4]; });
function half(t){ var lo=0,hi=sm.length-1; while(hi-lo>1){ var m=(lo+hi)>>1; if(sm[m][0]<t) lo=m; else hi=m; }
  var a=sm[lo],b=sm[hi],f=b[0]===a[0]?0:Math.max(0,Math.min(1,(t-a[0])/(b[0]-a[0]))); return (a[1]+(b[1]-a[1])*f)*K/2; }
function byYear(arr){ var m={}; arr.forEach(function(a){ var y=Math.floor(a[0]), v=m[y]||(m[y]={t:0,n:0,c:{}}); v.n+=a[2]; v.t+=a[0]*a[2];
    if(a[3]) for(var k in a[3]) v.c[k]=(v.c[k]||0)+a[3][k]; });
  return Object.keys(m).map(function(y){ var v=m[y]; return {t:v.t/v.n, y:+y, n:v.n, c:v.c}; }); }
var COLS=['#d9a441','#cdb894','#b8743f','#8e3b2a'], out='', sx0=narrow?0.7:1;
var every=narrow?10:5; for(var e=Math.ceil(t0/every)*every;e<=t1;e+=every){ var xe=X(e); out+='<line x1="'+xe.toFixed(1)+'" y1="56" x2="'+xe.toFixed(1)+'" y2="'+DB+'" stroke="var(--line)" stroke-width="1"/><text x="'+xe.toFixed(1)+'" y="'+(DB+24)+'" text-anchor="middle" class="vt">'+e+'</text>'; }
var AR=byYear(D.arrivals), DE=byYear(D.deaths);
AR.forEach(function(a){ var x=X(a.t), y=CY-half(a.t), s=Math.sqrt(a.n)*sx0, dx=-14-s*4.5, dy=-22-s*6;
  out+='<path d="M'+(x+dx).toFixed(1)+' '+(y+dy).toFixed(1)+' C'+(x+dx*0.15).toFixed(1)+' '+(y+dy).toFixed(1)+' '+x.toFixed(1)+' '+(y+dy*0.45).toFixed(1)+' '+x.toFixed(1)+' '+(y+1).toFixed(1)+'" fill="none" stroke="var(--good)" stroke-opacity="0.45" stroke-width="'+Math.max(0.7,s*0.42).toFixed(2)+'" stroke-linecap="round"/>'; });
for(var c=0;c<4;c++){ var up='', dn='';
  P.forEach(function(p,i){ var x=X(p[0]), h=sm[i][1]*K, top=CY-h/2, a=0; for(var q=0;q<c;q++) a+=p[3+q]; var b=a+p[3+c];
    up+=(i?' L':'M')+x.toFixed(1)+' '+(top+a*h).toFixed(1); dn=' L'+x.toFixed(1)+' '+(top+b*h).toFixed(1)+dn; });
  out+='<path d="'+up+dn+' Z" fill="'+COLS[c]+'"/>'; }
var e1='', e2=''; P.forEach(function(p,i){ var x=X(p[0]), h=sm[i][1]*K/2; e1+=(i?' L':'M')+x.toFixed(1)+' '+(CY-h).toFixed(1); e2+=(i?' L':'M')+x.toFixed(1)+' '+(CY+h).toFixed(1); });
out+='<path d="'+e1+'" fill="none" stroke="var(--ink)" stroke-opacity="0.4" stroke-width="0.8"/><path d="'+e2+'" fill="none" stroke="var(--ink)" stroke-opacity="0.4" stroke-width="0.8"/>';
var floor=Math.max(20,(DE.slice().sort(function(a,b){ return b.n-a.n; })[3]||{n:0}).n), notes=[];
DE.forEach(function(d){ var x=X(d.t), y=CY+half(d.t)-1, s=Math.sqrt(d.n)*sx0, dx=12+s*3.6, dy=20+s*5.2, ex=x+dx, ey=y+dy;
  out+='<path d="M'+x.toFixed(1)+' '+y.toFixed(1)+' C'+x.toFixed(1)+' '+(y+dy*0.55).toFixed(1)+' '+(x+dx*0.25).toFixed(1)+' '+ey.toFixed(1)+' '+ex.toFixed(1)+' '+ey.toFixed(1)+'" fill="none" stroke="var(--ink)" stroke-opacity="0.5" stroke-width="'+Math.min(6,Math.max(0.7,s*0.48)).toFixed(2)+'" stroke-linecap="round"/>';
  if(d.n>=floor){ var top=Object.keys(d.c).sort(function(a,b){ return d.c[b]-d.c[a]; })[0]; notes.push({x:ex,y:ey,n:d.n,yr:d.y,why:top}); } });
var lanes=[]; notes.sort(function(a,b){ return b.n-a.n; }).forEach(function(nt){
  var txt=narrow?(nt.n+' died, '+nt.yr):(nt.n+' died in '+nt.yr+(nt.why?', most '+nt.why:'')), wd=txt.length*6.6;
  var crosses=function(a0,a1){ return notes.some(function(o){ return o!==nt&&o.x>a0-4&&o.x<a1+4; }); };
  var right=nt.x+8+wd>W-6||(crosses(nt.x+8,nt.x+8+wd)&&nt.x-8-wd>4&&!crosses(nt.x-8-wd,nt.x-8)), tx=right?nt.x-8:nt.x+8, anchor=right?'end':'start';
  var a0=right?tx-wd:tx, a1=right?tx:tx+wd, lane=0;
  while(lanes.some(function(o){ return o.lane===lane&&a0<o.a1+12&&a1>o.a0-12; })) lane++;
  var ty=DT-(narrow?52:66)+lane*17; lanes.push({a0:a0,a1:a1,lane:lane}); nt.txt=txt;
  out+='<line x1="'+nt.x.toFixed(1)+'" y1="'+(nt.y+5).toFixed(1)+'" x2="'+nt.x.toFixed(1)+'" y2="'+(DT-2)+'" stroke="var(--muted)" stroke-dasharray="1 4" stroke-linecap="round" stroke-width="1.3"/>';
  out+='<text x="'+tx.toFixed(1)+'" y="'+ty.toFixed(1)+'" text-anchor="'+anchor+'" class="vnote">'+nt.txt+'</text>'; });
var dl=''; P.forEach(function(p,i){ dl+=(i?' L':'M')+X(p[0]).toFixed(1)+' '+(DB-(p[2]/maxd)*(DB-DT)).toFixed(1); });
out+='<path d="'+dl+' L'+X(P[P.length-1][0]).toFixed(1)+' '+DB+' L'+X(P[0][0]).toFixed(1)+' '+DB+' Z" fill="var(--diag-edge)" fill-opacity="0.13"/><path d="'+dl+'" fill="none" stroke="var(--diag-edge)" stroke-width="1.6" stroke-linejoin="round"/>';
out+='<line x1="'+L+'" y1="'+DB+'" x2="'+(W-Rt)+'" y2="'+DB+'" stroke="var(--muted)" stroke-width="0.8"/>';
out+='<text x="'+(W-Rt+8)+'" y="'+(DT+4)+'" class="vt">'+Math.round(maxd).toLocaleString()+'</text><text x="'+(W-Rt+8)+'" y="'+(DB+4)+'" class="vt">0</text>';
out+='<text x="'+(W-Rt+8)+'" y="'+((DT+DB)/2+4)+'" class="vt">drink</text>';
var p0=P[0], pl=P[P.length-1], xl=X(pl[0]);
out+='<text x="'+(X(p0[0])+2)+'" y="'+(CY-half(p0[0])-14)+'" class="vnote">'+D.founders+' founders'+(narrow?'':', '+D.start)+'</text>';
out+='<text x="'+(xl+10)+'" y="'+(CY-2)+'" class="vbig">'+pl[1]+'</text><text x="'+(xl+10)+'" y="'+(CY+15)+'" class="vt">today</text>';
out+='<line id="vl-cur" x1="0" y1="56" x2="0" y2="'+DB+'" stroke="var(--accent)" stroke-width="1" opacity="0"/>';
out+='<rect id="vl-hit" x="'+L+'" y="40" width="'+(W-L-Rt)+'" height="'+(DB-40)+'" fill="transparent"/>';
box.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" width="100%" role="img" aria-label="The hold\'s people from '+D.founders+' founders in '+D.start+' to '+pl[1]+' today, with arrivals joining, the dead falling away and the drink in the stores beneath">'+out+'</svg>';
var svg=box.firstChild, cur=document.getElementById('vl-cur'), NAMES=['content','getting by','unhappy','miserable'];
function near(arr,t){ var b=null,bd=1e9; arr.forEach(function(a){ var d=Math.abs(a[0]-t); if(d<bd){ bd=d; b=a; } }); return bd<0.13?b:null; }
svg.addEventListener('pointermove',function(e){ var r=svg.getBoundingClientRect(), sx=(e.clientX-r.left)*W/r.width, t=t0+(sx-L)/(W-L-Rt)*(t1-t0);
  if(t<P[0][0]-0.05||t>pl[0]+0.05){ tip.hidden=true; cur.setAttribute('opacity',0); return; }
  var p=P.reduce(function(b,q){ return Math.abs(q[0]-t)<Math.abs(b[0]-t)?q:b; }), s=Math.floor(t*4), sn=['Spring','Summer','Autumn','Winter'][((s%4)+4)%4]+' '+Math.floor(s/4);
  var dd=near(D.deaths,t), aa=near(D.arrivals,t), mood=NAMES.map(function(nm,i){ return [Math.round(p[3+i]*100),nm]; }).filter(function(v){ return v[0]>0; }).map(function(v){ return v[0]+'% '+v[1]; }).join(', ');
  var html='<b>'+sn+'</b><br>'+p[1]+' dwarves: '+mood+'<br>Drink in the stores: '+Math.round(p[2]).toLocaleString();
  if(aa) html+='<br>Arrived this season: '+aa[2];
  if(dd) html+='<br>Died this season: '+dd[2]+' ('+Object.keys(dd[3]).sort(function(a,b){ return dd[3][b]-dd[3][a]; }).map(function(k){ return dd[3][k]+' '+k; }).join(', ')+')';
  tip.innerHTML=html; tip.hidden=false;
  var px=(X(p[0])/W)*r.width; tip.style.left=Math.min(r.width-tip.offsetWidth-4,Math.max(4,px+12))+'px'; tip.style.top=Math.max(4,(e.clientY-r.top)-tip.offsetHeight-14)+'px';
  cur.setAttribute('x1',X(p[0])); cur.setAttribute('x2',X(p[0])); cur.setAttribute('opacity',0.7); });
svg.addEventListener('pointerleave',function(){ tip.hidden=true; cur.setAttribute('opacity',0); });
}
render(); var rt; window.addEventListener('resize',function(){ clearTimeout(rt); rt=setTimeout(render,150); });
})();
'''


# ----------------------------------------------------------------------------------------------- what the hold is doing

def doing_payload(directory):
    steps = read_json(Path(directory) / 'steps.json', {}) or {}
    days = steps.get('days') or {}
    if len(days) < 2:
        return None
    rows = read_jsonl(Path(directory) / 'series.jsonl')
    pop = {}
    for r in rows:
        if isinstance(r.get('year'), int) and isinstance(r.get('tick'), int) and r.get('citizens') is not None:
            pop.setdefault((r['year'], r['tick'] // (TICKS_YEAR // 4)), []).append(r['citizens'])
    keys = [k for k, _, _ in DOING]
    seasons = []
    for key in sorted(days, key=lambda k: tuple(int(v) for v in k.split('-'))):
        year, s = (int(v) for v in key.split('-'))
        counts = [int((days[key] or {}).get(k, 0)) for k in keys]
        if sum(counts) < 30:
            continue
        n = median(pop.get((year, s)) or []) or 0
        if not n:
            continue
        seasons.append({'label': '%s %d' % (SEASONS[s % 4], year), 'n': int(n), 'c': counts})
    if len(seasons) < 2:
        return None
    return {'cats': [label for _, label, _ in DOING], 'colors': [c for _, _, c in DOING], 'seasons': seasons}


def doing_section(directory):
    data = doing_payload(directory)
    if not data:
        return ''
    body = ('<div class="vdoing"><div class="vdoing-head"><span class="vwhen" id="vd-when"></span>'
            '<span class="vsum" id="vd-sum" aria-live="polite" aria-atomic="true"></span></div>'
            '<canvas id="vd-cv" role="img" aria-label="Every dwarf as a dot, gathered by what they were doing"></canvas>'
            '<div class="vctl"><button type="button" id="vd-play">Pause</button>'
            '<label for="vd-season" class="vsr">Season</label><input type="range" id="vd-season" min="0" max="%d" value="0" step="1"></div></div>'
            '<script>window.VISTA_DOING=%s;</script><script>%s</script>') % (len(data['seasons']) - 1, dumps(data), DOING_JS)
    return section('vista-doing', 'What the hold is doing',
                   'Every dot is one dwarf, gathered with the others doing the same thing that season, as the dwarves '
                   'were seen every two minutes: resting on the left, under arms at the top, at work on the right, at '
                   'table and in the tavern below. Watch the hold swell with each migrant wave and the soldiers gather '
                   'when danger came; the slider and Pause hold any season still.', body)


DOING_JS = r'''
(function(){
var D=window.VISTA_DOING, cv=document.getElementById('vd-cv'); if(!D||!cv) return;
var x=cv.getContext('2d'), dpr=Math.min(2,window.devicePixelRatio||1), S=D.seasons, C=D.cats, COL=D.colors, NC=C.length;
var still=matchMedia('(prefers-reduced-motion: reduce)').matches, seen=true;
if('IntersectionObserver' in window) new IntersectionObserver(function(es){ seen=es[0].isIntersecting; }).observe(cv);
var N=0; S.forEach(function(s){ if(s.n>N) N=s.n;
  var tot=s.c.reduce(function(a,b){ return a+b; },0)||1, raw=s.c.map(function(v){ return v*s.n/tot; }), fl=raw.map(Math.floor), left=s.n-fl.reduce(function(a,b){ return a+b; },0);
  raw.map(function(v,i){ return [v-fl[i],i]; }).sort(function(a,b){ return b[0]-a[0]; }).slice(0,left).forEach(function(p){ fl[p[1]]++; }); s.k=fl; s.pct=raw.map(function(v){ return v/s.n; }); });
var ASG=[], SLOT=[], prev=null;
S.forEach(function(s){ var cap=s.k.slice(), a=[]; for(var d=0;d<N;d++) a.push(-1);
  if(prev) for(var d=0;d<s.n;d++){ var c=prev[d]; if(c>=0&&cap[c]>0){ a[d]=c; cap[c]--; } }
  for(var d=0;d<s.n;d++) if(a[d]<0){ var c=-1,b=0; for(var q=0;q<NC;q++) if(cap[q]>b){ b=cap[q]; c=q; } if(c<0) break; a[d]=c; cap[c]--; }
  var cnt=[], sl=[]; for(var q=0;q<NC;q++) cnt.push(0); for(var d=0;d<N;d++){ sl.push(a[d]>=0?cnt[a[d]]++:0); }
  ASG.push(a); SLOT.push(sl); prev=a; });
var W,H,CX=[],CY=[],SP,DOT,RX,RY,OCX,OCY; var dots=[]; for(var d=0;d<N;d++) dots.push({x:0,y:0,a:0,c:0,sp:0.05+Math.random()*0.06,ph:Math.random()*6.28});
var ink, muted;
var NARROW=false; function layout(){ W=cv.clientWidth; NARROW=W<600; H=Math.round(NARROW?W*1.25:Math.max(380,Math.min(600,W*0.62)));
  cv.width=W*dpr; cv.height=H*dpr; cv.style.height=H+'px'; x.setTransform(dpr,0,0,dpr,0,0);
  SP=NARROW?Math.max(4.2,W/80):Math.max(5,Math.min(10.5,W/92)); DOT=SP*0.42;
  var rx=W*(NARROW?0.31:0.34), ry=H*(NARROW?0.35:0.31), cx=W/2, cy=H/2+2; RX=rx; RY=ry; OCX=cx; OCY=cy;
  var smp=[], acc=[0], M=720; for(var q=0;q<=M;q++){ var a=Math.PI+q/M*Math.PI*2; smp.push([cx+Math.cos(a)*rx,cy+Math.sin(a)*ry]); if(q) acc.push(acc[q-1]+Math.hypot(smp[q][0]-smp[q-1][0],smp[q][1]-smp[q-1][1])); }
  for(var i=0;i<NC;i++){ var want=(i+0.5)/NC*acc[M], q=0; while(q<M&&acc[q]<want) q++; CX[i]=smp[q][0]; CY[i]=smp[q][1]; }
  var cs=getComputedStyle(document.documentElement); ink=cs.getPropertyValue('--ink').trim()||'#333'; muted=cs.getPropertyValue('--muted').trim()||'#888'; }
function target(si,d){ var c=ASG[si][d]; if(c<0) return null; var k=SLOT[si][d], r=SP*0.62*Math.sqrt(k+0.5)*1.05, t=k*2.39996;
  return [CX[c]+Math.cos(t)*r, CY[c]+Math.sin(t)*r, c]; }
var si=0, slider=document.getElementById('vd-season'), when=document.getElementById('vd-when'), sum=document.getElementById('vd-sum'), play=document.getElementById('vd-play');
function setSeason(k,jump){ si=k; slider.value=k; var s=S[k]; when.textContent=s.label;
  var top=0; for(var q=1;q<NC;q++) if(s.k[q]>s.k[top]) top=q;
  sum.textContent=s.n+' dwarves \u00b7 most of them '+C[top].toLowerCase();
  cv.setAttribute('aria-label',s.label+': '+s.n+' dwarves; '+C.map(function(c,q){ return Math.round(s.pct[q]*100)+'% '+c.toLowerCase(); }).join(', '));
  for(var d=0;d<N;d++){ var t=target(k,d), o=dots[d]; if(t){ if(o.a<0.05||jump){ o.x=t[0]+(jump?0:(Math.random()-.5)*8); o.y=t[1]+(jump?0:(Math.random()-.5)*8); } o.tx=t[0]; o.ty=t[1]; o.c=t[2]; o.ta=1; } else o.ta=0; } }
function draw(ts){ x.clearRect(0,0,W,H); var s=S[si];
  x.save(); x.strokeStyle=muted; x.globalAlpha=0.28; x.setLineDash([2,5]); x.lineWidth=1; x.beginPath(); x.ellipse(OCX,OCY,RX,RY,0,0,6.283); x.stroke(); x.restore();
  x.save(); x.font='italic 14px Georgia,serif'; x.fillStyle=muted; x.globalAlpha=0.9; x.textAlign='center';
  if(!NARROW) [['rest',-1,0],['under arms',0,-1],['work',1,0],['the hall',0,1]].forEach(function(g){ var gx=OCX+g[1]*RX*0.42, gy=OCY+g[2]*RY*0.36+5; x.fillText(g[0],gx,gy); }); x.restore();
  for(var q=0;q<NC;q++){ if(!s.k[q]) continue; var r=SP*0.62*Math.sqrt(s.k[q]+0.5)*1.05+SP*1.1;
    x.globalAlpha=0.09; x.fillStyle=COL[q]; x.beginPath(); x.arc(CX[q],CY[q],r,0,6.283); x.fill(); }
  x.globalAlpha=1;
  for(var d=0;d<N;d++){ var o=dots[d]; if(o.tx===undefined) continue;
    if(!still){ o.x+=(o.tx-o.x)*o.sp; o.y+=(o.ty-o.y)*o.sp; o.a+=(o.ta-o.a)*0.08; } else { o.x=o.tx; o.y=o.ty; o.a=o.ta; }
    if(o.a<0.02) continue; var bx=still?0:Math.sin(ts*0.0012+o.ph)*0.35, by=still?0:Math.cos(ts*0.0011+o.ph)*0.35;
    x.globalAlpha=o.a; x.fillStyle=COL[o.c]; x.beginPath(); x.arc(o.x+bx,o.y+by,DOT,0,6.283); x.fill(); }
  x.globalAlpha=1; x.textAlign='center';
  for(var q=0;q<NC;q++){ var r=SP*0.62*Math.sqrt(Math.max(1,s.k[q])+0.5)*1.05+SP*1.1, ly=CY[q]+r+15; if(ly>H-18) ly=CY[q]-r-20;
    x.fillStyle=s.k[q]?ink:muted; x.font='500 '+(NARROW?11:12.5)+'px system-ui,sans-serif'; x.fillText(C[q],CX[q],ly);
    x.fillStyle=muted; x.font=(NARROW?11:12)+'px system-ui,sans-serif'; x.fillText(s.k[q]?Math.round(s.pct[q]*100)+'%':'none',CX[q],ly+15); } }
var playing=!still, hold=0, last=0, STEP=1700, REST=2000;
play.textContent=playing?'Pause':'Play';
play.addEventListener('click',function(){ playing=!playing; play.textContent=playing?'Pause':'Play'; last=performance.now(); if(playing&&si>=S.length-1){ setSeason(0); } });
slider.addEventListener('input',function(){ playing=false; play.textContent='Play'; setSeason(+slider.value); });
function loop(ts){ if(seen){ if(playing&&ts-last>(si>=S.length-1?REST:STEP)){ last=ts; setSeason(si>=S.length-1?0:si+1); } draw(ts); } requestAnimationFrame(loop); }
layout(); setSeason(still?S.length-1:0,true); window.addEventListener('resize',function(){ layout(); setSeason(si,true); });
last=performance.now(); requestAnimationFrame(loop);
})();
'''


STYLE = ('.vista .note{max-width:720px}.vflow canvas{width:100%;display:block;cursor:grab;touch-action:pan-y}'
         '.vridges svg,.vlife svg{display:block;overflow:visible}'
         '.vt{font:12px system-ui,sans-serif;fill:var(--muted)}.vy{font:12px system-ui,sans-serif;fill:var(--ink)}'
         '.vbig{font:22px Georgia,"Iowan Old Style",serif;fill:var(--ink)}.vnote{font:italic 13px Georgia,"Iowan Old Style",serif;fill:var(--ink)}'
         '.vreadout{font:13px system-ui,sans-serif;color:var(--muted);margin:4px 0 0;min-height:1.4em}'
         '.vlife{position:relative}.vtip{position:absolute;z-index:2;max-width:300px;background:var(--card);border:1px solid var(--line);'
         'border-radius:8px;padding:8px 11px;font:13px/1.45 system-ui,sans-serif;color:var(--ink);pointer-events:none;box-shadow:0 4px 14px rgba(0,0,0,.12)}'
         '.vtip[hidden]{display:none}'
         '.vlegend{display:flex;flex-wrap:wrap;gap:6px 16px;font:12.5px system-ui,sans-serif;color:var(--muted);margin:6px 0 0}'
         '.vlegend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}'
         '.vthread::before{content:"";display:inline-block;width:18px;height:0;border-top:2px solid var(--ink);opacity:.65;margin-right:6px;vertical-align:3px}'
         '.vthread.up::before{border-color:var(--good)}.vthread.drink::before{border-color:var(--diag-edge);opacity:1}'
         '.vdoing-head{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin:0 0 4px}'
         '.vwhen{font:22px Georgia,"Iowan Old Style",serif;color:var(--ink)}.vsum{font:13px system-ui,sans-serif;color:var(--muted)}'
         '.vdoing canvas{width:100%;display:block}'
         '.vctl{display:flex;align-items:center;gap:12px;margin:6px 0 0;font:13px system-ui,sans-serif}'
         '.vctl button{font:inherit;padding:4px 14px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer}'
         '.vctl input[type=range]{flex:1;accent-color:var(--accent)}'
         '.vsr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}')


def sections(directory, fort_name=None):
    """The four views, in the order they stand on the page, after the heatmap."""
    parts = []
    for make in (flow_section, ridges_section, lambda d: lifeline_section(d, fort_name), doing_section):
        try:
            parts.append(make(directory))
        except Exception as exc:
            print('vista skipped: %s' % exc)
    html = ''.join(p for p in parts if p)
    return ('<style>%s</style>' % STYLE + html) if html else ''
