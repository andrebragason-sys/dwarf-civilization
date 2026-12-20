"""The owner's preferences for the chronicle, set with setup_wizard.py (owner, 2026-12-20: "make it possible
to run chronicle only ... include a setup wizard people can run either at first runtime or between forts").

Kept in chronicle-settings.json beside config.json (config.json keeps the paths and publishing; the wizard
writes both). Read by fortress_watch (chronicle-only mode), fortress_chronicler (how many stories) and
fortress_blog (what the site shows in chronicle-only mode).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / 'chronicle-settings.json'

DEFAULTS = {
    'mode': 'full',            # full: the local AI plays and the chronicle follows; chronicle: you play, it only watches
    'writer': 'claude',        # claude: a scheduled Claude task writes; local: the local Ollama model; both: Claude, then local
    'local_model': '',         # Ollama model for local writing (local or both)
    'local_wait_minutes': 200, # both: how long a story waits for Claude before the local model writes it
    'stories': 'fewer',        # fewer: fewer, fuller stories; regular: more diary pages; everything: every page the fort earns
    'watch_seconds': 60,       # chronicle mode: how often the game is looked at
}

STORIES = {  # Diary entries at most once per..., and which dwarves' pages are asked for.
    'fewer': {'entry_ticks': 100800, 'low_voices': False},
    'regular': {'entry_ticks': 33600, 'low_voices': False},
    'everything': {'entry_ticks': 0, 'low_voices': True},
}


def load():
    try:
        data = json.loads(PATH.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        data = {}
    return dict(DEFAULTS, **{k: v for k, v in data.items() if v is not None})


def exists():
    return PATH.exists()


def save(values):
    data = dict(load(), **values)
    temp = PATH.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    temp.replace(PATH)
    return data


def chronicle_only():
    return load().get('mode') == 'chronicle'


def stories():
    return STORIES.get(load().get('stories'), STORIES['fewer'])


def fallback_minutes(settings=None):
    """Minutes a story waits for Claude before the local model writes it (never, for Claude alone)."""
    s = settings or load()
    if s.get('writer') == 'local':
        return 5
    if s.get('writer') == 'both':
        return max(10, int(s.get('local_wait_minutes') or 200))
    return 100000


def trim_ai(page):
    """Chronicle-only mode: the links to the pages only the playing AI fills (the council's goals, the Moot's
    justice) are taken out of a page's menus."""
    if not chronicle_only():
        return page
    import re
    return re.sub(r'<a href="Dwarf Civilization (Goals|Justice)\.html">[^<]*</a>', '', page)
