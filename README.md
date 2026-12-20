# Dwarf Civilization

**An AI that plays Dwarf Fortress by itself, and another that tells its story.**

[Read the chronicle (DF Chronicles)](https://andrebragason-sys.github.io/dwarf-civilization-site/) · [Site source](https://github.com/andrebragason-sys/dwarf-civilization-site) · [Harness source (this repo)](https://github.com/andrebragason-sys/dwarf-civilization)

## What this is

Dwarf Civilization is an experiment in letting an AI run a Dwarf Fortress colony entirely on its own, from embark to a grand underground city: digging, farming, brewing, building, trading, judging crimes and defending the hold, season after season, with nobody at the controls. Everything the fort lives through is written up as an in-world chronicle and published to a public blog.

It has three parts:

- **The overseer.** A small local language model (Ollama, `qwen3:8b`) plays the game through [DFHack](https://github.com/DFHack/dfhack). It decides what to dig, brew, build and defend. Each season it holds councils with the hold's officers, who are actual dwarves of the fort speaking from their own personalities and moods, and sets the season's priorities. It answers threats as they come (hold inside, or fight), chooses how new districts are laid out to suit the dwarves who will live in them, and in a council called the Moot weighs the fate of vampires, spies and other found-out criminals. It knows only what the dwarves know.
- **The harness.** The scaffolding around the model. It reads the game, turns the overseer's choices into the things a careful player does, and records everything. About forty services each run their own part of the fort: wells and water, mining and the aquifer, rooms and districts, farming, brewing and cooking, workshops and production chains, stocks, trade, the military and the gatehouse, justice, moods and strange moods, memorials for the dead, cleanup, and a watchdog so nothing stalls silently. Most of it is Python, with Lua scripts that run inside DFHack.
- **The chronicler.** Claude writes the overseer's diary, dispatches, epitaphs and the council's yearly minutes, with low-resolution pixel-art pictures of the big moments, kept strictly to the facts of the game. What you read on the blog happened.

## Goals

1. **No human at the controls.** The fort plays continuously (the game almost never pauses) and keeps itself running: stalls are caught and worked around within minutes. The long-term aim is a harness good enough that no human input is needed at all.
2. **Play like a good player, and play fair.** The harness may only act on what the dwarves can see or learn in the game: no reading hidden map data, no cheat tools to end fights or conjure items. Every problem is solved the way the game intends: aquifers are dug through and sealed, not avoided; vampires are caught through the justice system, not by peeking at their flags.
3. **Grow from survival to civilization.** A safe, watered and fed fort first, then a deep mine, iron and full military kit, every production chain in the game put to use, and a grand underground city of districts (civic centre, guild halls, temples, barracks, homes) laid out to suit the character of those in charge.
4. **Learn from every disaster.** Each fort is run properly, not as a small test. When something goes wrong, the cause is found in the game's own records, the harness is changed, and the change is logged with what went wrong and what was learned (`harness-changes.json`, shown on the blog). The local model's decisions are logged with their outcomes so it can be taught over time.
5. **Tell a true story worth reading.** The chronicle follows the dwarves as characters (leaders, criminals, the mad and the brave) with humour where it fits and gravity where it is due, and never reveals what the dwarves themselves have not found out.

## How it fits together

| Piece | What it does |
|---|---|
| `harness/fortress_ai.py`, `harness/fortress_loop.py`, `harness/fortress_autonomy.py` | The main loop: reads the game through DFHack, runs the services in turn, asks the local model when a choice is its to make. |
| `harness/fortress_*.py` (about 140 modules) | One concern each: rooms, districts, well, quarry, deep shafts, stocks, metal, military, gatehouse, killbox, justice, moods, memorials, councils, chronicle feeds. |
| `lua/*.lua` (about 115 scripts) | Run inside DFHack to read and act on the game: plan and dig rooms, place jobs at workshops, assign squads, seal aquifers, lock hatches, pull levers. |
| `lua/pause_watch.lua`, `lua/water_watch.lua`, `lua/seal_watch.lua` | In-game watchers that run every few frames: keep the game unpaused, react to arrivals at once, seal water as it is met. |
| `tests/test_*.py` (about 200 files) | Unit tests for the rules, run before every change is deployed. |
| `forts/<name>-progress/` | Each fort's own folder: its state, history, story queue, diary and chronicles (not in git). |
| `harness-changes.json` | Every harness version: what went wrong, what was learned, what changed. |
| `Start Dwarf Civilization.cmd` / `Stop Dwarf Civilization.cmd` | Start or continue a fort (the launcher works out which fort is loaded and follows it), and stop it. |

## Running it

Requirements: Windows, Dwarf Fortress (Steam, v50+) with DFHack, Python 3 with the packages in `requirements.txt` in a `.venv`, and [Ollama](https://ollama.com) with `qwen3:8b` pulled. Point `config.json` at your Dwarf Fortress folder, run `Check Setup.cmd`, load a fort (or embark a new one) in the game, then run `Start Dwarf Civilization.cmd`. `Run Tests.cmd` runs the test suite.

## Forts so far

- **Phantomstandard**: the first long-running fort; ended when the game crashed, and was eulogised in-world on the blog.
- **Brassvessels**: the current fort, now into year 280 with a five-floor city above the first cavern, a walled courtyard with a wagon drawbridge, a killbox with archers, and a long list of lessons learned the hard way (read them on the blog).

---

## More

- [Development history](docs/history.md): the harness's early development notes (versions up to 0.75).
- `harness-changes.json`: every harness version since, with what went wrong, what was learned and what changed.
- [Where things are](docs/where-things-are.md): the folder layout since 2026-12-20, and where to look for what.
- [`docs/PRODUCTION_CHAINS.md`](docs/PRODUCTION_CHAINS.md) and [`STORYTELLER.md`](STORYTELLER.md): the production-chain checklist and the chronicler's standing instructions.

## License

MIT (see [LICENSE](LICENSE)). Dwarf Fortress, DFHack and Ollama are separate projects and are not included.
