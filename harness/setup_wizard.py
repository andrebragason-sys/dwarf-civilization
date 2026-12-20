"""Setup wizard for Dwarf Civilization and its chronicle (owner, 2026-12-20: "include a setup wizard people can run
either at first runtime or between forts to set some preferences").

    python setup_wizard.py          ask everything (the current answers are the defaults)
    python setup_wizard.py --show   print the current settings

It asks:
  1. where Dwarf Fortress (with DFHack) is installed,
  2. how to run: the local AI plays the fort and the chronicle follows (full), or you play and the chronicle only
     watches and tells the story (chronicle only),
  3. who writes the stories: Claude (a scheduled task in the Claude app), the local Ollama model, or both
     (Claude first; the local model takes a story that has waited too long),
  4. how many stories: fewer and fuller, regular, or everything the fort earns,
  5. whether to publish the site to GitHub Pages, and where,
and writes config.json (paths and publishing; other keys kept) and chronicle-settings.json (the rest).
Run it again between forts to change anything; a new fort gets its own folder by itself.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / 'config.json'

STEAM = [r'C:\Program Files (x86)\Steam\steamapps\common\Dwarf Fortress',
         r'C:\Program Files\Steam\steamapps\common\Dwarf Fortress',
         r'D:\SteamLibrary\steamapps\common\Dwarf Fortress',
         r'E:\SteamLibrary\steamapps\common\Dwarf Fortress',
         os.path.expanduser('~/.steam/steam/steamapps/common/Dwarf Fortress')]


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    temp = Path(str(path) + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def ask(question, default=''):
    shown = (' [%s]' % default) if default not in ('', None) else ''
    answer = input('%s%s: ' % (question, shown)).strip()
    return answer or (default if default is not None else '')


def choose(question, options, default):
    """options: [(key, label)]; returns the chosen key."""
    print('\n' + question)
    keys = [k for k, _ in options]
    for i, (key, label) in enumerate(options, 1):
        print('  %d. %s%s' % (i, label, '   (current)' if key == default else ''))
    while True:
        answer = input('Choose 1-%d [%d]: ' % (len(options), keys.index(default) + 1 if default in keys else 1)).strip()
        if not answer:
            return default if default in keys else keys[0]
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return keys[int(answer) - 1]
        print('Please type a number from the list.')


def yes(question, default=True):
    answer = input('%s [%s]: ' % (question, 'Y/n' if default else 'y/N')).strip().lower()
    return default if not answer else answer.startswith('y')


def dfhack_run(folder):
    for name in ('dfhack-run.exe', 'dfhack-run'):
        for sub in ('hack', ''):
            path = Path(folder, sub, name) if sub else Path(folder, name)
            if path.exists():
                return path
    return None


def show(config, prefs):
    print('\nDwarf Fortress:      %s' % config.get('df_directory'))
    print('dfhack-run:          %s' % config.get('dfhack_executable'))
    print('Mode:                %s' % {'full': 'the local AI plays; the chronicle follows',
                                       'chronicle': 'chronicle only: you play, it watches and tells the story'}.get(prefs['mode']))
    print('Stories written by:  %s' % {'claude': 'Claude (scheduled task)', 'local': 'the local model (%s)' % prefs.get('local_model'),
                                       'both': 'Claude, then the local model (%s) after %s minutes' % (
                                           prefs.get('local_model'), prefs.get('local_wait_minutes'))}.get(prefs['writer']))
    print('How many stories:    %s' % prefs['stories'])
    print('Publish the site:    %s' % ('yes, to %s (%s), every %s minutes' % (
        config.get('publish_pages_repo'), config.get('publish_pages_branch'), config.get('publish_pages_minutes'))
        if config.get('publish_pages') else 'no (the pages are built in this folder only)'))


def main():
    sys.path.insert(0, str(ROOT))
    import fortress_settings
    config = read_json(CONFIG, {}) or {}
    prefs = fortress_settings.load()
    if '--show' in sys.argv:
        show(config, prefs)
        return
    print('Dwarf Civilization setup. Press Enter to keep the value in [brackets].')
    if fortress_settings.exists():
        print('These are your current settings; change what you like (for example between forts).')

    # 1. The game.
    folder = config.get('df_directory') or next((p for p in STEAM if Path(p).exists()), '')
    while True:
        folder = ask('\nWhere is Dwarf Fortress installed (the folder with Dwarf Fortress.exe)?', folder)
        exe = dfhack_run(folder)
        if exe:
            break
        print('No dfhack-run found there. Install DFHack (Steam: "DFHack" in the store), or give the right folder.')
        if not yes('Try another folder?'):
            exe = Path(folder, 'hack', 'dfhack-run.exe')
            break
    config['df_directory'], config['dfhack_executable'] = str(folder), str(exe)

    # 2. The mode.
    prefs['mode'] = choose('How should it run?', [
        ('full', 'Full: the local AI plays the fort (needs Ollama), and the chronicle tells its story'),
        ('chronicle', 'Chronicle only: you play the fort yourself; it only watches and tells the story '
                      '(nothing in the game is changed)')], prefs['mode'])

    # 3. Who writes.
    prefs['writer'] = choose('Who writes the stories?', [
        ('claude', 'Claude: a scheduled task in the Claude app writes them every few hours (best stories)'),
        ('local', 'The local Ollama model on this computer (free, plainer stories)'),
        ('both', 'Claude first; the local model takes any story that has waited too long')], prefs['writer'])
    if prefs['writer'] in ('local', 'both') or prefs['mode'] == 'full':
        prefs['local_model'] = ask('Which Ollama model? (run "ollama list" to see yours)',
                                   prefs.get('local_model') or config.get('model') or 'qwen3:8b')
        config['model'] = prefs['local_model'] if prefs['mode'] == 'full' else config.get('model', prefs['local_model'])
    if prefs['writer'] == 'both':
        prefs['local_wait_minutes'] = int(ask('Minutes a story waits for Claude before the local model writes it',
                                              str(prefs.get('local_wait_minutes') or 200)) or 200)

    # 4. How many stories.
    prefs['stories'] = choose('How many stories?', [
        ('fewer', 'Fewer, fuller: a diary page a season, dispatches when news comes, the big moments in full'),
        ('regular', 'Regular: a diary page a month as well'),
        ('everything', 'Everything: every page the fort earns (uses the most writing)')], prefs['stories'])

    # 5. Publishing.
    if yes('\nPublish the site to GitHub Pages?', bool(config.get('publish_pages'))):
        config['publish_pages'] = True
        print('Make an empty public repository on GitHub for the site and turn on Pages for it '
              '(Settings > Pages > the branch below). Sign in to git on this computer yourself.')
        config['publish_pages_repo'] = ask('The repository\'s address (https://github.com/you/your-site.git)',
                                           config.get('publish_pages_repo') or '')
        config['publish_pages_branch'] = ask('The branch Pages serves', config.get('publish_pages_branch') or 'main')
        config['publish_pages_minutes'] = int(ask('Minutes between publishes', str(config.get('publish_pages_minutes') or 30)) or 30)
    else:
        config['publish_pages'] = False

    # The harness reads these two (full mode).
    config['story_writer'] = 'claude' if prefs['writer'] in ('claude', 'both') else 'ollama'
    config['story_fallback_minutes'] = fortress_settings.fallback_minutes(prefs)
    config.setdefault('bridge', prefs['mode'] == 'full')
    write_json(CONFIG, config)
    fortress_settings.save(prefs)
    show(config, prefs)

    print('\nSaved (config.json and chronicle-settings.json). Next:')
    if prefs['mode'] == 'chronicle':
        print('  - Load your fort in Dwarf Fortress, then run "Start Chronicle.cmd". It finds the fort, keeps its record '
              'and builds the site; leave it running while you play.')
    else:
        print('  - Load your fort, then run "Keep Dwarf Civilization Running.cmd": the local AI plays and the chronicle follows.')
    if prefs['writer'] in ('claude', 'both'):
        print('  - In the Claude app, make a scheduled task (every 1-3 hours, on this computer) with the prompt in '
              'STORYTELLER-TASK.md. It writes the waiting stories and publishes the site.')
    print('  - Run this wizard again any time, for example between forts.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\nNothing more changed.')
