"""Where things are after the 2026-12-20 layout (clean-up phases 3-4)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # the project folder
HARNESS = ROOT / 'harness'
LUA = ROOT / 'lua'
FORTS = ROOT / 'forts'
RUNTIME = ROOT / 'autonomy-runtime'
SITE = ROOT / 'site'   # the web pages, built and published here (clean-up phase 2)


def glob2(root, pattern):
    """Fort folders matching pattern ('*-progress/...') under root/forts and, for anything not yet moved, under root."""
    root = Path(root)
    seen, out = set(), []
    for p in list((root / 'forts').glob(pattern)) + list(root.glob(pattern)):
        if p.resolve() not in seen:
            seen.add(p.resolve())
            out.append(p)
    return out


def fort_dir(name, root=None):
    """A fort folder by its name ('brassvessels-progress'), wherever it is (under root, the project folder)."""
    root = Path(root) if root is not None else ROOT
    name = str(name).replace('\\', '/')
    if '/' in name:
        return root / name
    p = root / 'forts' / name
    return p if p.exists() or not (root / name).exists() else root / name
