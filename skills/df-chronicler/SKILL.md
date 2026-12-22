---
name: df-chronicler
description: Run, set up or extend the DF Chronicles storyteller for the Dwarf Fortress AI harness: write queued stories, publish the blog/site, add pages or writer facts, keep fair play.
---

# DF Chronicler: the storyteller and the live site

A local model (Ollama) plays Dwarf Fortress through DFHack inside a Python harness. The harness queues **story requests** (facts only); Claude writes them; a background **syncer** builds the website and publishes it to GitHub Pages. This skill covers writing, publishing, setting it up for a new user, and extending it.

## 0. Find your bearings (always first)
- Project folder: the user's `Dwarf Fortress AI` folder. In the device shell it is `$HOME/mnt/<folder name>`; use the device shell for all file work there (the cloud workspace cannot see it).
- Read before changing anything: `STORYTELLER.md` (the owner's standing rules for every story), the tail of `workContribution.md` (what other sessions just did), and the project docs if any (e.g. `website-and-justice.md`, `open-items.md`).
- The fort being played: `autonomy-runtime/current-fort.txt` (a folder name like `brassvessels-progress`) and `current-fort.json`. Every fort has its own folder `forts/<name>-progress/` (layout of 2026-12-20, 0.100.296).
- Where things are: Python modules in `harness/` (they find the project as `ROOT = Path(__file__).resolve().parent.parent`; `harness/fortress_paths.py` has ROOT, LUA, FORTS, `fort_dir(name, ROOT)`, `glob2()`), DFHack scripts and observers in `lua/`, tests in `tests/`, CHRONICLE.md and STORYTELLER-TASK.md in `docs/`. The top level keeps the web pages, templates, launchers, STORYTELLER.md, workContribution.md and small entry scripts, so `python3 story_queue.py ...`, `python3 fortress_blog.py` and `touch fortress_live.py` work unchanged from the top level.
- `config.json`: `story_writer`, `story_fallback_minutes` (very large = the local model never writes stories), `publish_pages`, `publish_pages_repo`, `publish_pages_branch`, `df_directory`, `dfhack_executable`.

## 1. Writing the stories (the scheduled run)
```
cd "$HOME/mnt/Dwarf Fortress AI"
python3 story_queue.py list            # also commits stories of forts no longer played, asks for last pages, trims routine ones
python3 story_queue.py show ID         # the facts, enriched at read time by fortress_desk + fortress_chronicler
python3 story_queue.py put ID <<'STORY'
(text)
STORY
```
- Write in list order (fort being played first; grave and last things first), at most ~25 a run.
- `put` runs a fact check. Fix what it names and put again; use `--confirm="where it is in the facts"` only when the item truly is in the facts.
- Kinds: entry, dispatch, tidings (title on line 1), voice (a dwarf's page), epitaph, season (title line), year (the council's minutes), lastpage (a traveller who found the empty hold and read its tomes).
- Discoveries (0.100.330, owner 2026-12-21): `voice-discovery-*` requests are a dwarf's page about something the hold found out and set right (from a harness note's `discovery`: `what_the_dwarves_found_out`, `what_it_cost_the_hold`, `what_they_changed`), written by the living dwarf best at that work. Tell it in the world as the dwarves noticing, puzzling it out and fixing it; never code, versions, a harness or an AI. The overseer session adds a `discovery` to its harness note whenever a fix uncovers what went wrong in the fort (harness/fortress_discoveries.py).
- The harness commits written stories of the fort it plays within ~2 minutes; `story_queue.py` commits those of other forts itself.
- Reloads (0.100.361/362, owner 2026-12-22): the overseer saves and reloads the game by itself when dead clouds pile up or the work-order check stalls (history events `reload_wanted` with `reason`, `reloaded`, `reload_failed`). A reload is not news in the world: keep it out of stories, and treat "no longer among the citizens" beats right after one as reload artefacts. Its `discovery` notes (the keepers closing and reopening the fortress books) are told in-world like any other.
- Then publish (step 2) and append ONE line to the "Storyteller runs" section at the end of `workContribution.md` (`>>` only).

### Story rules that always hold (details in STORYTELLER.md)
- Invent nothing: every statement from the supplied facts. No invented weather, light, sounds, smells or time of day.
- **Only what the dwarves know.** Disguised dwarves keep their false name until the fort finds out (masks); then "Own Name, who was known to us as X the job". Never name a killer for a death by drained blood; never guess who drinks blood.
- The narrator is whoever `the_overseer` names (the leader; the council "in the bookkeeper's hand" while a leader is condemned; a traveller for a last page).
- Use the writer facts as given: `loose_ends_with_news` (mention a loose end only when it has news), `the_holds_before_us` (earlier forts in play order; refer only where today's news echoes one), `the_last_days`, `the_moots_register`, `this_hold_s_worn_phrases` and `phrases_to_avoid` (never use them), depths and compass directions instead of z-levels or "outward".
- Never write about the harness, automation, machines, software or the blog.

## 2. Publishing the site
```
python3 fortress_blog.py > /dev/null && touch fortress_live.py
```
The pages build into `site/` (clean-up phase 2, 2026-12-20; git-ignored); `site/` is also the published site: the syncer's export copies every fort's pages, maps and pictures into `site/<fort>-progress/` and scrubs the pages in place, then pushes it to the Pages repo. `Open Blog.cmd` builds, exports (`fortress_live.py --export`) and opens `site/Dwarf Civilization Blog.html`. Touching `fortress_live.py` restarts the syncer, which publishes. Check: `autonomy-runtime/pages-published.json` (`ok`, time). A push from the cloud VM is blocked by the proxy; the syncer on the user's PC pushes.

Pages (all text passes `fortress_grave.public()`: masks, drained-blood scrub, plain death words): Blog (stories, council plans), Older Forts, Charts (incl. "The fort in 3D" sprite stack from `<fort>/stack.json` (with a button to the full-window hologram time-lapse, "Dwarf Civilization Through Time.html", `fortress_stack.write_viewer`), with a Caverns switch from the depth bands, a Hologram mode (see-through blue, rooms and workshops lit by kind from stack.json `buildings`) and Construction history/Play (zoom buttons; centred on the rooms and workshops; the whole history plays in about 15 seconds at the default speed: floors are unpacked once into typed arrays, a step repaints only floors that changed and only each floor's lit part is drawn, keep it that way, the owner found it sluggish 2026-12-21) from `<fort>/stack-age.json`, floors named by Elevation (z + region_z - 100); "Friends through the years", year slices of the friendship web from `<fort>/bonds.json`, anchored on the founders, those closest to them and long-lived leaders, stacked a few pixels apart with a Years back slider, no future years, red dots in death years, Play with a speed slider; no grudges anywhere on the site (owner, 2026-12-19); founders with years lasted; the almanac's sections from fortress_almanac.py: longings, feelings, loves, larders with crops by kind, rooms, infirmary, hall of fighters and famous weapons, migrants, footsteps per floor, how the days are spent, families, weather calendar), Battles (every fight from the game's combat reports, drained-blood lines dropped), Goals, Year in Review, World (map, peoples, the world's age), Artifacts, Wars, Justice (the Moot's register), and per-fort `live-history.html#cast-ID` dwarf pages. Links use the site colour `var(--accent)`; never default blue.

## 3. Main files
| File | Does |
|---|---|
| story_queue.py | list/show/put for writers; housekeeping for forts no longer played |
| fortress_desk.py | `enrich` (facts at read time) and `check` (fact check) |
| fortress_chronicler.py | loose ends, earlier holds, last days, last pages, queue gate, trim, offline commit, weekly repetition review |
| fortress_scribe.py (harness) | queues requests, commits stories, local fallback; shadow drafts (0.100.271): the local model drafts waiting entries, dispatches, epitaphs and voices in idle turns into `<fort>/shadow/`, never published, checked into `<fort>/shadow.jsonl` (`shadow_stats` = pass rate by kind) |
| fortress_grave.py | fair play: `fair`, `masked`, `public` |
| fortress_blog.py, fortress_blog_extras.py, fortress_site.py, fortress_numbers.py, fortress_goalpage.py | the site pages |
| fortress_legends.py, fortress_register.py, fortress_stack.py, fortress_bonds.py | world/artifacts/wars, justice, 3D view, bonds through the years |
| fortress_almanac.py (+ survey_/steps_/battle_observe.lua, run by the syncer's `tick`) | the almanac sections, the Battles page, dwarf pages' old home/room/wounds and care, writer facts `what_the_hold_longs_for` and `the_latest_fight` |
| fortress_vistas.py | four views after the heatmap (owner, 2026-12-22, "examples of good design"): The hold in motion (in 3D like the heatmap: every walked floor stacked, footstep heat set flowing as sparks over each floor's plan; turn, floor height, spin on by default, zoom, untick 3D for one floor), Where life moved (one ridge a month, shallow to deep, from steps.json heat_m), The hold's lifeline (after Minard: population band layered by mood, arrivals joining above and the dead falling away below by year, drink stores beneath; series.jsonl and the cast; causes in plain words, never names or killers), What the hold is doing (every dwarf a dot gathered by activity, season by season, from steps.json days). Each redraws at the real width, pauses off screen, honours reduced motion; injected by fortress_almanac.inject |
| fortress_live.py (syncer) | live dashboard, read-only observers, export, publish |
| lua/*_observe.lua | read-only DFHack observers (name must match `[a-z_]+_observe.lua`; `Fort.observe_script` reads `lua/<name>`) |
| live_template.html | the live dashboard and dwarf pages |

Read-only game readings: drop `{"script": "x_observe.lua", "marker": "X_RESULT:", "p": {...}}` into `autonomy-runtime/scene-requests/`; the syncer writes the answer to `autonomy-runtime/scene-results/`. Observers never change the game.

## 4. Setting it up for a new user
0. The easy way: `Start Chronicle.cmd` (makes `.venv`, runs `setup_wizard.py` the first time, then watches). The wizard asks where the game is, **mode** (`full`: the local AI plays; `chronicle`: the user plays and the watcher only tells the story), who writes (`claude` / `local` Ollama model / `both`, with the wait before the local one steps in), how many stories (`fewer` = a diary entry at most a season apart, no routine pages; `regular` = a month; `everything`), and publishing. It writes `config.json` and `chronicle-settings.json` (`fortress_settings.py`); `setup_wizard.py --show` prints them; run it again between forts. Human quick start: `CHRONICLE.md`; the scheduled storyteller prompt for anyone: `STORYTELLER-TASK.md`.
   - **Chronicle-only mode** = `fortress_watch.py --state-dir <fort>-progress` (Start Chronicle.cmd finds the folder with `fortress_whichfort.py`; stops by itself when another fort is loaded, or with `autonomy-runtime/stop-chronicle`). A read-only subclass of the harness's AutonomousController: observation, saga/history, lore (overseer, epitaphs, mourners, occasions, graves, world), pictures, chronicle chapters, diary, the scribe; its own read-only threat/caravan watch (threat_seen/threat_over/caravan_arrived) and mood record (no mood council); the fallen-fort check. Never `dry_run` (fortress_rules.idle would skip every story module). It shares the `autonomy-runtime` lock with the harness, so they never run together. `--test --cycles N --state-dir some-test-folder` runs beside the harness without the lock or blog render (use a folder not ending in `-progress`, then move it to `_to_delete/`). Shadow drafts only when both write (`controller.shadow`). The AI-only Goals/Justice links are left off pages in chronicle mode (`fortress_settings.trim_ai`).
1. Clone/copy the project folder; set `df_directory` and `dfhack_executable` in `config.json`.
2. Make a public repo for the site; set `publish_pages: true`, `publish_pages_repo`, `publish_pages_branch`; turn on GitHub Pages for it. The user signs git in on their own PC (never type passwords).
3. Start the harness and the syncer (`python3 fortress_live.py --watch`) on the user's PC.
4. Create one scheduled task (every 1–3 hours, in the user's time zone, requiring their computer) whose prompt does steps 1 and 2 above. Tell the user which approval setting it got. Mind their usage: every three hours was enough at ~25 stories a run once routine stories were gated.
5. Set `story_fallback_minutes` high if Claude should write everything; the harness reads config at restart.

## 5. Changing the code (conventions)
- Page texts speak to the reader about what they are looking at, never about what players elsewhere asked for (owner, 2026-12-21). On the charts page the 3D views come first: The fort in 3D (opens as a turning hologram on the floors just below the surface: turn 75, floor height 8, spin speed 2, caverns off, play speed 10; owner, 2026-12-21), Friends through the years (plays by itself and loops, resting two seconds on the last year), Heatmap: Where the Dwarves spend their time (the footsteps heat map). Animations run only while on screen.
- The chronicler builds the website, not the overseer (owner, 2026-12-21; 0.100.317 took the blog render out of the harness): the live-page syncer (`fortress_live.maybe_build_blog`) runs `fortress_blog.py` in a fresh process every ten minutes (config `blog_minutes`) and publishes soon after each build; the storyteller's hourly run also builds after writing; the overseer and the chronicle-only watcher only keep the syncer running (`ensure_syncer`). A fresh process means page code changes show at the next build. `autonomy-runtime/blog-build.log` has the last build's output.
- Keep this skill current (owner, 2026-12-19): when a change to the storyteller, the chronicler or the website belongs here, update this file in the same change and say so in `workContribution.md`.
- Log every change: a timestamped entry in `workContribution.md`; harness changes also in `harness-log.json` (date, time, fort, title, went_wrong, learned, tweak) and note they load at the next harness restart. Never stop the fort to deploy.
- Other sessions edit the same files: edit in place, keep CRLF/LF as found, never overwrite their work. To commit only your hunk of a file with others' uncommitted edits: apply your change to `git show HEAD:file`, `git hash-object -w --stdin`, `git update-index --cacheinfo`.
- The device shell cannot delete: move files instead (archive, `_to_delete/`). After each commit, move git's leftover `.lock` files to `.git/stale-...`.
- Keep hidden identities out of logs: unit numbers, not names, for anyone not yet found out.
- Test: `cd tests && python3 -m unittest test_fortress_almanac test_fortress_legends ...` (each test puts `harness/` on its path); check pages in a headless browser in light and dark mode, desktop and phone width.
- When the user suggests something, look for related fixes too; never invent game facts to fill a gap.
