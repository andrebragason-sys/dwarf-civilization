"""Which fort is loaded, and which folder holds its story (0.100.84; owner 2026-12-12: "lets fix the
process for starting a new fort so there is just one bat file that can handle starting or continuing a
fort, ideally this also updates whatever files the Claude Dwarf Civilization storyteller and publisher
chat needs to start working on the new fort and adding its information to the blog, or to continue an
older fort").

`Keep Dwarf Civilization Running.cmd` runs this before every start of the overseer. It asks DFHack which
world, save and site are loaded and finds that fort's folder:
- a folder whose fort.json names the same world and site: continue it;
- an older folder (made before fort.json) named after the fort whose progress.json holds the same
  site: continue it, and give it a fort.json;
- otherwise a new folder, <fort name>-progress (with the world's name added if that name is taken).
It writes the folder name to autonomy-runtime/current-fort.txt (for the launcher) and the details to
autonomy-runtime/current-fort.json (for the storyteller, the blog and fortress_decisions).
The storyteller's queue (story_queue.py), the blog (fortress_blog.py) and the live pages
(fortress_live.py) already read every *-progress folder, so a new fort shows up there by itself.
Exit 0: folder chosen. Exit 1: no fort loaded (or DFHack not answering); the launcher waits and asks again.
"""
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / 'autonomy-runtime'

LUA = r'''
local out={loaded=dfhack.isMapLoaded() and dfhack.world.isFortressMode()}
if out.loaded then
 local tn=dfhack.translation and dfhack.translation.translateName or dfhack.TranslateName
 local s=dfhack.world.getCurrentSite()
 out.site=s and s.id
 out.name=s and dfhack.df2utf(tn(s.name,true)) or ''
 out.native=s and dfhack.df2utf(tn(s.name)) or ''
 out.world=dfhack.df2utf(tn(df.global.world.world_data.name,true))
 out.save=df.global.world.cur_savegame.save_dir
 out.year=df.global.cur_year
end
print('WHICHFORT:'..require('json').encode(out))
'''


def slug(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-') or 'fort'


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return default


def ask_game():
    from fortress_ai import Steward
    steward = Steward(json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig')))
    output = steward._run('lua', LUA)
    if 'WHICHFORT:' not in output:
        raise RuntimeError('DFHack gave no answer')
    return json.JSONDecoder().raw_decode(output.split('WHICHFORT:', 1)[1].lstrip())[0]


def find_folder(fort, root=ROOT):
    """The folder of this fort, or None. fort: {world, site, name}."""
    folders = sorted(p for p in __import__('fortress_paths').glob2(root, '*-progress') if p.is_dir())
    for folder in folders:
        mark = read_json(folder / 'fort.json')
        if mark and mark.get('world') == fort['world'] and mark.get('site') == fort['site']:
            return folder
    for folder in folders:  # Folders from before fort.json: same name, same site, nobody else's mark.
        if folder.name != slug(fort['name']) + '-progress' or (folder / 'fort.json').exists():
            continue
        bound = (read_json(folder / 'progress.json', {}) or {}).get('fortress') or [None, None]
        if bound[1] == fort['site']:
            return folder
    return None


def new_folder(fort, root=ROOT):
    base = slug(fort['name'])
    for name in (base, base + '-' + slug(fort['world'])):
        if not (root / 'forts' / (name + '-progress')).exists():
            return root / 'forts' / (name + '-progress')
    n = 2
    while (root / 'forts' / ('%s-%d-progress' % (base, n))).exists():
        n += 1
    return root / 'forts' / ('%s-%d-progress' % (base, n))


def choose(fort, root=ROOT, now=None):
    """Find or make the folder, mark it, and record it as the current fort. Returns (folder, is_new)."""
    folder = find_folder(fort, root)
    is_new = folder is None
    if is_new:
        folder = new_folder(fort, root)
        folder.mkdir(parents=True)
    mark = read_json(folder / 'fort.json', {}) or {}
    stamp = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now or time.time()))
    mark.update({k: fort.get(k) for k in ('world', 'site', 'name', 'native')})
    mark.setdefault('first_started', stamp)
    mark['last_started'] = stamp
    saves = mark.setdefault('saves', [])
    if fort.get('save') and fort['save'] not in saves:
        saves.append(fort['save'])
    (folder / 'fort.json').write_text(json.dumps(mark, ensure_ascii=False, indent=2), encoding='utf-8')
    runtime = root / 'autonomy-runtime'
    runtime.mkdir(exist_ok=True)
    current = dict(mark, folder=folder.name, new=is_new, chosen=stamp, year=fort.get('year'))
    (runtime / 'current-fort.json').write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding='utf-8')
    (runtime / 'current-fort.txt').write_text(folder.name, encoding='ascii')
    return folder, is_new


def current_folder(root=ROOT, fallback='phantomstandard-progress'):
    """The folder of the fort the overseer is playing (for tools that need one fort)."""
    name = (read_json(root / 'autonomy-runtime' / 'current-fort.json', {}) or {}).get('folder')
    name = name or fallback
    return root / 'forts' / name if (root / 'forts' / name).exists() or not (root / name).exists() else root / name


def main():
    try:
        fort = ask_game()
    except Exception as exc:
        try:   # 0.100.396: a game that crashed is started again and its newest save loaded.
            import fortress_revive
            from fortress_ai import Steward
            config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
            got = fortress_revive.maybe(config['df_directory'], lambda source: Steward(dict(config, bridge=False))._run('lua', source))
            if got:
                print('The game had crashed. It was started again: %s.' % ('the fort is back from "%s"' % got['save'] if got.get('ok')
                                                                       else 'no luck yet (%s)' % got.get('why')))
                return 1   # Asked again in half a minute.
        except Exception as trouble:
            print('The game could not be started again: %s' % str(trouble)[:200])
        print('Dwarf Fortress with DFHack is not answering (%s). Start the game and load or embark a fort.' % str(exc)[:120])
        return 1
    if not fort.get('loaded') or fort.get('site') is None:
        print('No fort is loaded. Load a saved fort, or embark a new one, in Dwarf Fortress.')
        return 1
    folder, is_new = choose(fort)
    print('%s fort %s (%s) in %s, world %s: its story goes to %s.' % (
        'New' if is_new else 'Continuing', fort['name'], fort['native'], fort['save'], fort['world'], folder.name))
    return 0


if __name__ == '__main__':
    sys.exit(main())
