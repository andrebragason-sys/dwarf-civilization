# Where things are

The project folder was laid out in folders on 2026-12-20 (harness 0.100.296, clean-up phases 3 and 4). Before that
everything lay side by side at the top level.

| Folder or file | What is in it |
|---|---|
| `harness/` | Every Python module of the harness (`fortress_*.py`, `story_queue.py`, `ollama_replay.py`, ...). `harness/fortress_paths.py` says where everything else is: `ROOT` (the project folder), `HARNESS`, `LUA`, `FORTS`, `RUNTIME`, `glob2(root, pattern)` (fort folders under `forts/` and, if any were not moved, the top level) and `fort_dir(name)`. A module in `harness/` takes `ROOT = Path(__file__).resolve().parent.parent`. |
| `lua/` | Every DFHack script the harness runs inside the game, the read-only observers (`*_observe.lua`) and the in-game watchers (`pause_watch.lua`, `water_watch.lua`, `seal_watch.lua`). Code reads them as `ROOT / 'lua' / name`. |
| `tests/` | The unit tests (`test_*.py`, `conftest.py`). Each starts with one line putting `harness/` on `sys.path`. Run them with `Run Tests.cmd`, or `python -m unittest discover -s tests -t tests`. |
| `docs/` | Notes: `CHRONICLE.md`, `PRODUCTION_CHAINS.md`, `STORYTELLER-TASK.md`, `native_military_notes.txt`, `history.md`, and this file. |
| `forts/<name>-progress/` | One folder per fort (git-ignored): `progress.json` (the harness's memory), `history.jsonl` (every event), `story-queue/` (pending, done, archive), `diary.jsonl`, `chronicles/` (season chapters and year chronicles), `saga.json`, the live page's data files. The fort being played is named in `autonomy-runtime/current-fort.txt` (the bare folder name). |
| `autonomy-runtime/` | The running harness's files: `calls.log` (every service call with start and end), `play-status.json`, `current-fort.json`, `stop` and `restart` (touch to stop or restart the overseer), generated DFHack commands. |
| `_claude/` | Claude's job runner and its probes (git-ignored): `job.cmd`, `go`, `x*.log`, `st/*.lua`. |
| `layouts/`, `skills/`, `storyteller/`, `retired/` | Room layouts (with their editor), the df-chronicler skill, the storyteller's files, and retired launchers and observers. |
| Top level | Launchers (`Keep Dwarf Civilization Running.cmd`, `Start ...`, `Stop ...`, `Check Setup.cmd`, `Run Tests.cmd`, `!Claude Job.cmd`), `config.json`, `README.md`, `STORYTELLER.md`, `workContribution.md` (the sessions' shared log), `harness-changes.json`, the blog's pages and templates, and small entry scripts (`fortress_loop.py`, `story_queue.py`, `fortress_blog.py`, `fortress_watch.py`, `setup_wizard.py`, `fortress_live.py`, `fortress_whichfort.py`, `fortress_ai.py`) that run `harness/<same name>`, so the old commands keep working. |

## Where to look for what

- **Is the overseer running?** `autonomy-runtime/calls.log` (the last lines) and `autonomy-runtime/play-status.json`.
- **What happened in the fort?** `forts/<fort>/history.jsonl` (events), and the blog.
- **What changed in the harness and why?** `harness-changes.json` (also on the blog) and `workContribution.md`.
- **Stories waiting to be written?** `python3 story_queue.py list`.
- **A service's last result?** `forts/<fort>/progress.json`, under `autonomy.skills.<service>`.
