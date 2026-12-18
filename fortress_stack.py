"""The fort in 3D: a rotatable sprite stack on the charts page (owner, 2026-12-18: "create a 3d
looking preview of the fort via the sprite stacking method (rotateable), one sprite = one floor").

Each floor of the newest map snapshot (<fort>/maps/<year>-<season>.js, written by the syncer from
map_snapshot.lua, read only) becomes one sprite: one pixel per tile, coloured as on the live map.
Open air and ground not yet uncovered are clear, so the dug halls show through. The sprites are
drawn bottom to top, each a few pixels thick, rotated and squashed, in a canvas: drag to turn it,
and peel floors off the top to look inside.
"""
import json
import re
from pathlib import Path

# The live map's colours (live_template.html COLORS, light): tile letter -> colour; None = clear.
PALETTE = {'?': None, ' ': None, '#': '#7a6d5c', '%': '#9a7b55', '=': '#3d3a36', '.': '#e9dfcc', ',': '#b9d49a',
           '+': '#d8cdb8', '<': '#c58a3a', '>': '#c58a3a', 'X': '#c58a3a', '^': '#b59a72', 'v': '#b59a72',
           'T': '#4f7a3a', '"': '#8db36a', '~': '#3d8bd0', '!': '#e0561f', '|': '#5c5246', 'W': '#8a4b1f',
           'F': '#8a4b1f', 'b': '#6b4fa3', 't': '#a2611c', 'c': '#a2611c', 'd': '#2f6b3a', 'O': '#1f5f9b',
           'D': '#9b2d20', 'f': '#7c9a3a', 's': '#c9b48a', 'h': '#2f6b3a', 'k': '#a2611c', 'C': '#555555',
           'S': '#555555', 'g': '#1f5f9b', 'r': '#555555'}
LEGEND = [('#e9dfcc', 'Dug floor'), ('#7a6d5c', 'Rock wall'), ('#3d3a36', 'Built wall'), ('#c58a3a', 'Stairs'),
          ('#8a4b1f', 'Workshop'), ('#6b4fa3', 'Bed'), ('#a2611c', 'Furniture'), ('#2f6b3a', 'Door'),
          ('#c9b48a', 'Stockpile'), ('#3d8bd0', 'Water'), ('#e0561f', 'Magma'), ('#4f7a3a', 'Trees'), ('#b9d49a', 'Grass')]


def newest_snapshot(directory):
    maps = sorted(Path(directory, 'maps').glob('*.js'), key=lambda p: p.stat().st_mtime)
    if not maps:
        return None
    text = maps[-1].read_text(encoding='utf-8')
    try:
        return json.loads(text[text.index('(') + 1:text.rindex(')')])
    except ValueError:
        return None


def section(directory, fort_name=None):
    """The 3D preview's HTML, or '' when the fort has no map snapshot yet."""
    data = newest_snapshot(directory)
    if not data or not data.get('levels'):
        return ''
    levels = sorted(data['levels'], key=lambda l: l['z'])  # Bottom first.
    keep = [l for l in levels if any(PALETTE.get(ch) for row in l['rows'] for ch in row)]
    payload = {'levels': [{'z': l['z'], 'rows': l['rows']} for l in keep], 'gate': data.get('z'),
               'palette': {k: v for k, v in PALETTE.items() if v}}
    legend = ''.join('<span><i style="background:%s"></i>%s</span>' % c for c in LEGEND)
    gate = data.get('z')  # Open on the halls: the floors below the surface, the surface a slide away.
    start = max([i + 1 for i, l in enumerate(keep) if gate is not None and l['z'] < gate] or [len(keep)])
    return ('<section id="fort3d" class="fort3d"><h2>The fort in 3D</h2>'
            '<p class="note">%s as the map stood %s: one layer for each floor, %d floors from level %s to %s. '
            'Drag to turn it. It opens on the halls below the surface; slide the top floor up to lay the land back on, or down to look inside. Open air and rock not yet dug are left clear.</p>'
            '<div class="stackwrap"><canvas id="stack3d" width="900" height="620" aria-label="A turnable 3D view of the fort, one layer per floor"></canvas></div>'
            '<div class="stackctl"><label>Turn <input type="range" id="st-rot" min="0" max="359" value="35"></label>'
            '<label>Top floor <input type="range" id="st-top" min="1" max="%d" value="%d"> <span id="st-topz"></span></label>'
            '<label>Floor height <input type="range" id="st-gap" min="2" max="14" value="7"></label>'
            '<label><input type="checkbox" id="st-spin"> Spin</label></div>'
            '<p class="legend">%s</p><script>var STACK=%s;</script><script>%s</script></section>') % (
        esc(fort_name or 'The hold'), esc(data.get('label') or ''), len(keep), keep[0]['z'], keep[-1]['z'],
        len(keep), start, legend, json.dumps(payload, separators=(',', ':')), SCRIPT)


def esc(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


STYLE = ('.fort3d .stackwrap{max-width:900px;border:1px solid var(--line);border-radius:10px;background:var(--card);overflow:hidden}'
         '.fort3d canvas{width:100%;height:auto;display:block;cursor:grab;touch-action:none}'
         '.fort3d canvas:active{cursor:grabbing}'
         '.fort3d input{accent-color:var(--accent)}'
         '.fort3d .stackctl{display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;margin:.6rem 0;font-size:.9rem;align-items:center}'
         '.fort3d .legend span{display:inline-block;margin:0 .8rem .3rem 0;font-size:.85rem}'
         '.fort3d .legend i{display:inline-block;width:.9rem;height:.9rem;border-radius:2px;vertical-align:-2px;margin-right:.3rem}')

SCRIPT = r'''
(function(){
var cv=document.getElementById('stack3d'); if(!cv||!window.STACK) return;
var ctx=cv.getContext('2d'), L=STACK.levels, P=STACK.palette;
var W=L[0].rows[0].length, H=L[0].rows.length;
function hex(h){return [parseInt(h.substr(1,2),16),parseInt(h.substr(3,2),16),parseInt(h.substr(5,2),16)];}
var cache={}; function col(ch){ if(!(ch in cache)) cache[ch]=P[ch]?hex(P[ch]):null; return cache[ch]; }
// One sprite per floor; a darker copy for the sides of the slab.
var sprites=L.map(function(l){
  var c=document.createElement('canvas'); c.width=W; c.height=H; var x=c.getContext('2d'), im=x.createImageData(W,H), d=im.data;
  var s=document.createElement('canvas'); s.width=W; s.height=H; var y=s.getContext('2d'), jm=y.createImageData(W,H), e=jm.data;
  for(var j=0;j<H;j++){ var row=l.rows[j]||''; for(var i=0;i<W;i++){ var k=col(row[i]); if(!k) continue; var o=(j*W+i)*4;
    d[o]=k[0];d[o+1]=k[1];d[o+2]=k[2];d[o+3]=255; e[o]=k[0]*.62;e[o+1]=k[1]*.62;e[o+2]=k[2]*.62;e[o+3]=255; } }
  x.putImageData(im,0,0); y.putImageData(jm,0,0); return {top:c, side:s, z:l.z}; });
var rot=document.getElementById('st-rot'), top=document.getElementById('st-top'), gap=document.getElementById('st-gap'),
    spin=document.getElementById('st-spin'), topz=document.getElementById('st-topz');
var angle=+rot.value*Math.PI/180;
function draw(){
  var n=+top.value, g=+gap.value, scale=Math.min(cv.width/(W*1.5), (cv.height-n*g)/(H*0.9));
  scale=Math.max(2,scale);
  ctx.setTransform(1,0,0,1,0,0); ctx.clearRect(0,0,cv.width,cv.height); ctx.imageSmoothingEnabled=false;
  var base=cv.height/2+n*g/2;
  for(var i=0;i<n;i++){ var sp=sprites[i], slices=Math.max(1,g-1);
    for(var t=0;t<slices;t++){ var lift=i*g+t, img=(t===slices-1)?sp.top:sp.side;
      ctx.setTransform(1,0,0,1,cv.width/2,base-lift); ctx.scale(scale,scale*0.5); ctx.rotate(angle);
      ctx.drawImage(img,-W/2,-H/2); } }
  topz.textContent='level '+sprites[n-1].z+(STACK.gate&&sprites[n-1].z==STACK.gate?' (the gate)':'');
}
var dragging=false, lastX=0;
cv.addEventListener('pointerdown',function(e){dragging=true;lastX=e.clientX;cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove',function(e){ if(!dragging) return; angle+=(e.clientX-lastX)*0.01; lastX=e.clientX;
  rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); });
cv.addEventListener('pointerup',function(){dragging=false;});
rot.addEventListener('input',function(){angle=+rot.value*Math.PI/180; draw();});
top.addEventListener('input',draw); gap.addEventListener('input',draw);
(function tick(){ if(spin.checked){ angle+=0.01; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); } requestAnimationFrame(tick); })();
draw();
})();
'''


def inject(page, directory, fort_name=None):
    """Put the 3D preview on the charts page, after its header, with a menu link."""
    if 'id="fort3d"' in page:
        page = re.sub(r'<section id="fort3d".*?</section>', '', page, flags=re.S)
    html = section(directory, fort_name)
    if not html:
        return page
    page = page.replace('</style>', STYLE + '</style>', 1) if STYLE not in page else page
    page = page.replace('</header>', '</header>' + html, 1)
    if '#fort3d' not in page:
        page = re.sub(r'(<nav class="topnav">.*?)(</nav>)', r'\1<a href="#fort3d">The fort in 3D</a>\2', page, count=1, flags=re.S)
    return page
