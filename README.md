# Dwarf Civilization

## Runtime 0.14.0

### Sealing that keeps pace with the water (0.28.0)

- The quarry's sealing now runs inside the game: `seal_watch.lua` is installed as a DFHack script and run every 30 ticks with DFHack's `repeat`, independent of the overseer's own (sometimes minutes-long) cycle.
- It seals one ring tile at a time: dig one wet tile, place a wall on it the moment it is dug, and dig the next only when that wall stands. At most one ring tile is ever open to the aquifer.
- A shaft whose bottom stays under deep water for two game days is abandoned (its rings forgotten) and a new shaft starts at the hall tile farthest from the flooded ones; a lesson is recorded.

### An underground farm (0.27.0)

- Once the core is dug, a 7x3 farm room is dug on the other side of the office, on the core's soil, and a farm plot is laid over it. DFHack's autofarm (switched on at embark) chooses the crops; underground crops need no sun and do not freeze.

### Rules first (0.26.0)

- In normal (continuous) play, everything survival depends on runs on fixed rules: well, supply and brewing, harvest, core, dormitory, quarry, nobles. The older model-driven services that overlapped them are retired: the survival action service, the food work detail (it paused the game to ask the model), and, once the underground core exists, the old shelter dig and its furnishing (excavation, facilities, bedrooms, offices). `--cautious` brings them back.
- The play monitor's old recovery budget is off in continuous play; dangers are printed as notes ("danger noted"), not as "NEEDS ATTENTION".
- The model is left for real choices: the season's strategy, the well approach, stories, reviews, and the later expansion and military areas.

### Beds, and a side stair to drain the shaft (0.25.0)

- Dormitory: once the core hall and office are dug, a 7x3 dormitory is dug behind the hall beside the office, with a dormitory zone and eight bed places. Wooden beds are made by direct carpenter jobs, one per dwarf up to eight, and placed as they appear.
- Side stair: when water stands more than one deep in the quarry shaft's bottom stair, a second stair is dug two tiles away, down to two levels below the wet stair (sealing any aquifer level on the way), and one tile is then dug across at the wet level. The water runs off into the side stair, and the main shaft goes on down once its stair is dry.

### Through the aquifer to stone (0.24.0)

- `quarry.lua` / `quarry_step`: when the fort has no hard-stone boulders, a stair shaft goes down from the core hall's front corner, one level at a time.
- When the dwarves uncover an aquifer at the shaft's newest level, that level is sealed at once: the eight tiles around the stair are dug out and a constructed wall is placed on each (buildingplan fetches blocks or any building material). Sealing is checked every 150 ticks, because it is a race against the seeping water. Once the ring is walled the shaft continues down.
- Blocks are kept ready while the shaft is open: wooden blocks are queued directly whenever fewer than eight are in stock.
- At stone, a small room is dug around the stair for boulders, which feed mechanisms (and the well) and masonry. The shaft stops at 25 levels, or at open water below.

### Survival work goes straight to the workshops (0.23.0)

- `direct_jobs.lua` places jobs directly into a workshop's queue, as the game's "Add task" does: office furniture, wooden blocks, buckets, barrels, rope, mechanisms, and brewing (reaction jobs built from the reaction's own reagents). At most a few of each are queued; existing jobs are counted first.
- The supply skill now uses direct jobs for everything survival depends on. Work orders remain for everyday production.
- A mechanism needs a hard-stone boulder; when the fort has none, the overseer says so once instead of queuing a job that is cancelled.
- Every story request has room for a long CPU answer: diary writing waits up to 10 minutes, a chronicle up to 20.

### Faster model calls, stories in the background, and an independent review (0.22.0)

- Speed: on this laptop the GPU's memory is taken by the game and other programs, so Ollama runs on the CPU. A warm call takes 10-15 s, but a cold one 30-48 s, and Ollama reloaded the model whenever two calls asked for different context sizes. Every call now uses one context size (12288) and keeps the model loaded for an hour (`fortress_model.py`). A smaller model (qwen3:4b) was measured: only about 25% faster on the CPU and weaker answers, so qwen3:8b stays.
- Diary entries, dispatches and chronicles are written on a background thread; the fixed survival services never wait for a story. One story at a time; results are committed on the main loop.
- Fixes from an independent review: a cistern with no shore can no longer be chosen; a well that already has water is not abandoned at the deadline while it waits for parts; digging stops at water the dwarves have seen beside, above or below a tile, a damp-stone cancellation is never redone, and an abandoned plan takes back its designations; the tunnel also notices an aquifer directly below its stair; retries avoid starts already tried and the core's hall; the well survey anchors on the wagon.
- Well parts: rope or chain and a mechanism are counted; a mechanism is ordered at the mechanic's, rope from embark cloth at a clothier's only when no rope or chain is in stock (the clothier's goes in the core hall, now six workshop slots wide).
- Fair play: the older digging skills now read unrevealed ground as plain rock.

### Storytelling skill, fair play everywhere, and day checks (0.21.0)

- The diary, dispatches and annual chronicles are written with the fortress-storyteller skill (`fortress_storyteller.py`). Its guide is read from `fortress-storyteller.skill` in the project folder when present, so a newer skill can be dropped in; otherwise from `storyteller/`. Each prompt is: the role (diary entry, dispatch or chronicle), the skill's guide, for chronicles also the notes on the four readings, and then the fact rules, which win over everything.
- Dispatches have their own instructions: short, the event and the people first, wholly serious when someone is hurt or dies.
- The blog shows each year's chronicle as a folded story card, and the day checks among the diagnostics.
- Day checks: on game days 3, 14 and 28 of a new fortress the overseer writes `checks.jsonl`: core, office, underground workshops, well, miners, orders, manager, water, drink, with a list of worries.
- Fair play extended to the older skills: starter excavation, expansion and the farm annex and survey no longer read water, aquifers or heat in ground nobody has uncovered.

### Publishing (0.20.1)

- When the overseer starts on a new fortress it pushes the committed code to GitHub once (`git push origin HEAD`, non-interactive, using the login git has saved on this computer). The result is logged; a failure is reported and the changes stay committed locally. Tests and dry runs never push.

### Underground core, a manager who can work, and a blog that reads two ways (0.20.0)

- `core.lua` / `fortress_core.py`: the shallow fort's core is dug one level below the surface near the wagon: a stair, a 13x5 workshop hall with four 3x3 slots and a free walkway, and behind a door a 3x3 manager's office. Every workshop of the starting fort goes there: carpenter, mason and mechanic as soon as the hall is dug; the still later, once the well works (or as the low-drink fallback). Surface workshops are allowed only if no dry underground site is found after three tries.
- The office gets a zone owned by the manager, and a wooden door, table and chair, placed only from wooden items; missing pieces are ordered from the carpenter. A manager carries out work orders from his office (the game's ManageWorkOrders job), which is why Aquagorges' orders never started.
- Order watchdog, three steps: day one, `orders recheck`; day two, stuck orders are switched on directly; day three, they are reported as stuck.
- The embark's chain is enough for the first well, so chains wait until a second well is wanted.
- Blog: one timeline per fortress, newest first. The overseer's diary runs slightly to the left on warm paper; diagnostics, post-mortems and code changes slightly to the right in cool blue. Each fortress opens with an expandable list of every change made to the overseer since the one before; changes not yet used wait under "The next fortress".

### Well first, and nothing waits on a silent failure (0.19.0)

- The well is the first survival goal. Brewing waits until the well works; before that it runs only as a fallback, when drink falls below two per dwarf.
- Thirst emergency (drink below one per dwarf, no working well, no shore to drink from): the well is checked six times a game day instead of twice, and three miners instead of two are assigned.
- Miners: while the well is being dug, `miners.lua` makes sure there are two (three in an emergency), adding the best digger who has no office or squad, through the fortress's mining work detail, and only while a spare pick exists.
- Well materials come first in supplies: a block and a bucket are ordered as soon as there is a well plan, or exactly what a placed well reports it waits for.
- Water skill only looks. Channelling the bank of a full river just floods the new ramp, as Aquagorges showed eight times. A shore the dwarves can stand on is recorded, and a cistern is only possible when there is one to fill buckets from.
- Order watchdog: an order approved but not started after one game day is rechecked (`orders recheck`); after another day it is reported as stuck, with whether a manager exists, to the strategist and the log.

### Two ways to an underground well (0.18.1)

- Fair play: the overseer only uses what the dwarves have uncovered. Hidden tiles are unknown ground; aquifers, caverns and water are learned by digging, never read from the map in advance.
- **Tunnel** explores: a stair shaft down one level at a time (up to ten), then a corridor sideways from the shaft bottom with a probe stair every four tiles (up to 40 tiles, two directions). When a dug tile uncovers an aquifer beside it, the tile above that aquifer is dug from the level above and channelled, and the well goes over the hole.
- **Cistern**: a small room one level down with a 2x3 pit; a pond zone makes dwarves carry river water into it; the well goes over the pit.
- When both are possible the model chooses, given the season, drink, whether the river is reachable, buckets, earlier attempts and lessons. If it gives no usable answer, the tunnel is chosen.
- An approach is abandoned when the tunnel has explored its whole range without uncovering an aquifer, or when there is no working well two seasons after choosing. A lesson is written and the other approach is tried. Success is recorded as a lesson too.
- Every stage is designated through DFHack (dig, stairs, channels, the pond zone, the well via buildingplan); nothing pauses the game.

### Offices through DFHack (0.17.0)

- `nobles.lua` fills fortress offices directly in game memory, the way the noble screen does: the site government's position assignment points at the dwarf, and the dwarf gets the matching position link. No menus, no pause.
- The `nobles` service checks once a game day and fills empty offices: manager (organization), broker (appraisal), bookkeeper (record keeping), and from ten citizens the chief medical dwarf (diagnosis). Each goes to the best-skilled dwarf who holds no other office; a dead holder's office is refilled.
- With a manager in office the game validates work orders itself; the supply skill only approves orders while there is none.

### Continuous play (0.16.0)

- The game runs without stopping. The play monitor no longer grants 120-tick time leases or pauses for danger; it only presses Okay on announcements and resumes the game if something paused it. Dangers are printed and logged.
- Services that need the game paused to click through menus (appointing administrators) are off unless `--menus` is given. Without a manager, the overseer approves work orders directly so production keeps going.
- `--cautious` restores the old leases, holds and menus.
- Side effect: if the overseer stops, the game keeps running on its own.

### Water, drink and the well (0.15.0)

- **Underground well first.** The overseer finds an underground floor above an aquifer, digs a shaft from inside the fort, and places a well over it. Underground water and aquifers never freeze; outdoor rivers do. It orders wooden blocks for the well if there are none, and records what the game says the well still needs.
- **Brewing by rule.** Whenever drink is below ten per dwarf (twenty from autumn on), the overseer orders brewing from gathered plants and fruit, and barrels if it has fewer than two empty ones.
- **Seasonal harvest.** Eight brewable plants per dwarf are gathered each season.
- **A ramp to the river** is dug when drink runs short, but it only helps until winter.

### The blog

**Open Blog.cmd** opens `Dwarf Civilization Blog.html`, a page with the current fortress, the overseer's latest diary entries, the lessons it carries forward, post-mortems, every fortress watched, and the changes made to the overseer. The running overseer rewrites it every five minutes. Changes to the overseer are recorded by hand in `harness-log.json`.

### What changed in 0.14.0

None of this has run against a live game yet. The story observer reads DFHack structures that could not be checked offline; fields that fail are listed under `failed_fields` in `saga.json` and are skipped.

- **Named dwarves.** `cast_observe.lua` reads each citizen's name, age, strongest traits, best skills, kin and recent feelings, plus artifacts and how watched citizens died. `saga.json` in the state folder keeps the cast and a list of story beats: arrivals, births, marriages, moods, artifacts, threats, deaths.
- **Overseer's diary.** The model writes a short first-person entry after dramatic events, when its plan changes, and at least once a game month. Read `diary.md` in the state folder. Entries about deaths, artifacts, moods and threats are also printed as a DISPATCH and collected in `dispatches.md`.
- **Yearly saga.** The new-year story is now built from the diary, the story beats and the most eventful dwarves. Set `"writer_model"` in `config.json` to use a larger local Ollama model for the saga and the reviews; pull it first with `ollama pull`.
- **Learning.** When a dwarf died during a year, or the fortress falls, the model writes a review to `post-mortems/` and records up to three short lessons in `lessons.json` in the project folder. Every later fortress shows those lessons to the strategist and the diarist. **Write Post-Mortem.cmd** does this by hand for a fortress you abandon.
- **Strategist.** The priority choice now stands for a season. It is revisited after a dramatic event, a passed rung, a lessons review, or when the chosen area has nothing to do.
- **Ladder.** `fortress_ladder.py` measures six rungs: a season and then a year without a death from hunger or thirst, a caravan, surviving a siege, fifty citizens, a barony. Shelter, beds, bedrooms and offices may start at once; deeper expansion waits for the season rung, and the military for the year rung. The 22-phase plan is no longer used for decisions.
- **One world, many fortresses.** `world-history.json` records every fortress watched, by world. Diaries and sagas of a later fortress in the same world are told about the earlier ones.
- **DFHack automation as a skill.** Started with `--automation`, the loop once imports DFHack's `library/basic` standing orders and enables `seedwatch`, `autofarm` and `autochop`. **Start Season Test with Automation.cmd** runs the season test this way in its own state folder so the two results can be compared.

Not automated: starting a new embark, Dreamfort blueprints, and exporting legends. DFHack's `load-save` can load a named save from the title screen, which is the likely route to unattended restarts.

## Runtime 0.13.0

### What changed in 0.13.0

- The fort never stops for danger. Low food or drink, a dangerously hungry or thirsty dwarf or a missing citizen is reported on the console and in the journal, and time keeps moving; deaths are left to the post-mortem and its lessons. `--cautious` restores the old hold-until-cleared behaviour.
- **Keep Dwarf Civilization Running.cmd** restarts the overseer if it ever exits, until a stop is requested with **Stop Dwarf Civilization.cmd**.
- Below the drink reserve, time keeps moving while every citizen can walk to open fresh water and no dwarf is dangerously thirsty or hungry.
- Food, drink, hunger, thirst and missing-citizen checks, plus the 120-tick automatic re-pause, now apply in every autonomous mode.
- Below reserve, time advances only for checked recovery work. The 2,400-tick window restarts on each new best drink stock, plant stock, still completion, order validation or completed brewing job, up to 16,800 ticks in total. Thirst and hunger limits still apply throughout.
- A hold prints `NEEDS ATTENTION` with its reason. After inspecting the game, `--reset-recovery` grants a new window and `--acknowledge-losses` accepts that a watched citizen is gone. `--no-recovery` forbids advancing below reserve.
- The model chooses which discretionary area goes first, or to wait. Furniture decisions may now observe instead of being forced to order. Waiting stops model-chosen new work; fixed starter and excavation upkeep continues.
- The yearly chronicle samples the whole year, keeps notable events, runs in every mode, prints to the console and opens on Windows.

None of these changes has been run against a live game yet.

### One-season acceptance test

1. In Dwarf Fortress, make and load a disposable copy of a fortress with accessible water. Close other controllers.
2. Run **Start Season Test.cmd**. Do not act in the game window during the test.
3. Run **Season Test Report.cmd** at any time. PASS needs one season of game time, no missing citizens, no dire hunger or thirst, higher drink and food stocks, no recorded manual command and no unobserved gap.
4. To start a new test, rename the `season-test-progress` folder first.

### DFHack automation trial

**Preview DFHack Automation.cmd** only prints the installed help for `orders`, `seedwatch`, `autofarm` and `autochop`. To apply them to a loaded, paused, disposable save: `.venv\Scripts\python.exe automation_trial.py --apply --save SAVE_NAME`. Try it on a separate copy from the season test so the two results can be compared. `quickfort` blueprints need a chosen location and are not automated.

This is a local Ollama and DFHack controller with several bounded, separate services. The capability registry in `fortress_capabilities.py` lists their current scope and maturity. It is not an implementation of the full 22-phase city plan. The phase evaluator reports only the evidence currently wired into it; it does not execute every phase or certify the city as complete.

### Start, stop, and read-only mode

- **Start Dwarf Civilization.cmd** runs the autonomous routine loop. **Start City Goal.cmd** is an alias. It is an interactive local process, not a Windows service; it runs only while started.
- **Stop Dwarf Civilization.cmd** requests a stop. Ctrl+C also stops the loop. The play monitor stops with it; the last timed lease pauses the game within about 120 ticks if the monitor had resumed it. The game is not closed. A DFHack `labormanager` setting enabled in the save may remain active after the controller stops.
- **Start City Goal Read Only.cmd** runs the autonomous decision and observation loop with game mutations disabled. It can still connect to the game, call the local model, update local progress files, and read existing experience records.
- **Manage Autonomous City.cmd** opens the saved progress and review interface. **Check Setup.cmd** checks connections without changing game state.

The autonomous loop observes the loaded fortress, then checks labor, administrator recovery, survival, starter services, annual narration, shallow excavation, farming, shelter installations, and bounded production. Service errors are recorded for retry while other checks continue. The model budget allows up to one Ollama inference in three of every four cycles and up to two in every fourth cycle; a retry backoff can suppress inference. The separate play monitor resumes time only when the food and drink checks pass or checked recovery work qualifies, and handles a small set of recognized screens; it is not general game-window control. Unknown dialogs, other menus, inaccessible paths, and stalled labor may still require a person. Always stop the loop before manually inspecting or controlling the game. Stopping the controller does not stop Dwarf Fortress itself.

### What it can do

- **Furniture production:** Ollama can select bounded bed, chest, cabinet, table, and chair orders after checks for stock, workshop, manager, limits, and existing orders. Batches are at most three and the saved goal caps production at 30 units per in-game year while retaining a ten-log reserve. An order being queued is not proof of completed production.
- **Starter setup:** fixed controller policy can survey near the wagon, designate up to three checked trees per goal, and place one carpenter workshop and one fishery on checked surface locations. Labor automation uses installed DFHack `labormanager`; the controller does not create arbitrary work details.
- **Custom work details:** Ollama can choose one or two observed adults for a reviewed food-supply detail when drinks are low. The service preserves existing manual definitions, built-in tool details and `auto:` details, records intent before changes, blocks stale observations and checks membership plus effective labor permissions independently. The guarded interface also supports a furniture template, but only the food template has live validation. It does not yet manage arbitrary labor combinations, tool details or population-wide rebalancing. Missing citizens can trigger a bounded replacement as described below. Assignments do not prove job execution or exclusive dedication to those labors.
- **Incremental expansion (experimental):** a persistent graph connects bounded new rooms to previously recorded rooms through three-wide corridors. Ollama chooses a screened plan ID; the host generates all coordinates. Corridors precede rooms, and every portal and excavated target must connect back to the recorded entrance. New-room planning waits for sufficient beds and drink reserves. Active footprints are retained through timeouts and safety failures; shortages prevent further designations. This currently stays on the starter level, within 60 tiles of its entrance, and uses default 5×5 private rooms. Each room must be furnished and have verified ownership before planning another. It is not deep-site survey, water engineering or a complete city planner.
- **Shallow excavation:** Ollama can choose a screened one-level starter layout: a three-wide stair, passage, and 5x5 room (55 tiles). The selected site is retained, stair work is checked before room designations, and stalled progress is reported. This is narrow experimental starter excavation, not general mining, deep-city construction, or aquifer crossing.
- **Starter shelter facilities:** after excavation, Ollama can select from checked furniture placement, dormitory/dining zones, and food stockpile tasks. The fixed starter layout has capacity for eight beds in one dormitory zone. It does not create eight assigned bedrooms or assign individual dwarves rooms; the separate experimental expansion-bedroom service handles shallow private rooms; permanent deep-city housing remains incomplete.
- **Drink recovery and seed protection:** experimental choices include seedwatch, checked still construction, nearby shrub designation, and bounded barrel or plant/fruit brewing orders. These are early recovery actions, not a complete food-and-drink plan. Farming, livestock, trade, and reliable production of eligible brewing inputs are not automated.
- **Annual chronicle:** Ollama can write a short account after an observed year change, using sampled evidence. It may omit events between observations and requires factual review.

The controller does not execute the full city plan, complete permanent housing or noble room-value requirements, appoint other noble roles, command a military, engineer water systems, or handle arbitrary dialogs. Capability status and phase-evaluator output must not be read as proof that the corresponding city milestone is finished.

### Administrator recovery and current emergency hold

The autonomous launcher now includes guarded recovery for vacant Manager and Bookkeeper roles. It changes only a role observed vacant; existing holders are preserved and never replaced by this service. Ollama selects among candidates visible in DF's native chooser using displayed skill evidence. Each input requires the expected menu, a paused game, and the observed screen signature. A shared `interface_lock` serializes administrator navigation with the play monitor, preventing the monitor from closing the panel or resuming time while Ollama considers a candidate. It is not a general UI controller.

Appointment intent, selected unit ID, and outcome are saved before and after submission. After a timeout or restart, fresh native role observations reconcile an intent: the selected unit holding the role verifies the action; another holder supersedes it without being overwritten; an unresolved result is not blindly repeated. The service rechecks the role and candidate after model inference, independently observes the role holder after submission, and attempts bounded menu cleanup. This limits duplicate appointments but cannot recover a missing manager or bookkeeper's lost work context.

Live evidence: Ollama appointed unit `16704` as both Manager and Bookkeeper. Independent native role queries verified both appointments. Only these two posts are supported; other noble appointments remain missing. Shallow office furnishing and assignment now have an experimental service; live use remains unverified. The game is currently paused with zero drinks. These appointments do not resolve the water shortage or establish a sustainable drink supply.

**Live-test failure and emergency hold:** a test fort suffered dehydration deaths while time continued without reliable drink production or a winter-safe water source. The controller pauses when available drinks fall below two units per citizen (minimum two), because it cannot yet verify a safe water fallback. It defers new furniture orders under that condition. It resumes normal time advancement only after the reserve check passes. At the current zero-drink reading, this emergency hold keeps the game paused. It prevents further blind advancement; it does not restore lost dwarves or solve the underlying water shortage. The test loop was stopped.

The water diagnostic scans revealed tiles within 30 tiles of the embark anchor and three nearby levels. It reports liquid and frozen tiles, reachable shore candidates, completed/reachable wells, and reachable empty buckets. These observations do not certify drinkability or winter safety and cannot release the emergency hold. Ollama may request two wooden buckets when a manager, carpenter, and spare logs exist; existing bucket orders and uncertain submissions prevent duplicate orders. Frozen sources remain a blocker. The emergency drink count requires a route from at least one living citizen to the drink stock.

The experimental farming service can select one ten-tile soil annex beside the completed starter room, construct a 3×3 plot after excavation, and configure plump-helmet production when that is the fortress's only plot. It checks adjacent water, aquifer, heat, openings, roots, roof and foundation before digging. Hidden metadata is used only for this conservative excavation screening; no tiles are revealed. Farm construction, crop assignment, planting, harvest and sustained brewing remain separate outcomes. General farming, additional plots, biome planning and deep-city expansion are not implemented by this annex.

### Saved progress, recovery, and experience

Autonomous state, budgets, service retries, decisions, and uncertain outcomes are saved under `city-autonomy-progress`; the older manual goal loop uses `city-progress`. The loop checks that the loaded save and site match its saved fortress identity. A verified autosave rollover is accepted only when identity evidence and calendar checks match; a different fortress blocks mutations. Do not use another state directory to bypass a budget or uncertainty record.

Before issuing supported mutations, the controller saves intent. If a response is lost, it inspects the game for evidence before deciding what to do next. Production recovery accepts only a unique matching newly observed order; ambiguous or missing evidence does not trigger a blind resubmission. Survival actions reconcile observable seedwatch state, stills, and matching orders; ambiguous cases remain uncertain. A queued order can disappear without its output being verified, so it is not marked complete just because it is no longer listed. Starter and facility actions also preserve target/status information for later inspection. These checks reduce duplicate actions but cannot prove which actor caused an observed change.

`experience.sqlite3` stores compact candidate cases shared across fortress state directories. Retrieval is tag-based and requires exact compatibility for the requested game, DFHack, controller, and model versions; assistant- and human-authored cases are excluded. Unknown versions disable retrieval. Cases are evidence for the model to consider, not instructions or proven causal lessons. The controller does not retrain the model, automatically promote lessons, or infer causation from a stock increase. Evidence is intended to omit names and coordinates, but callers are responsible for sanitizing anything they record. If experience storage is unavailable, ordinary controller checks continue.

Logs and saved progress remain on this computer and may contain fortress identifiers or action details. Only the local Ollama endpoint receives model prompts; initial software/model downloads require internet.

If Ollama reports a recognized CUDA failure, the client retries inference once on CPU and keeps CPU mode for ten minutes. Connection errors, timeouts and other failures retain normal retry handling. This recovery never replays a game action. CPU inference may be slow.

Shelter tasks are inspected together in one read-only game query. Any chosen placement still performs a separate fresh check immediately before execution. Brewing checks reachable ingredient materials for the game's `DRINK_MAT` product and limits new orders to available stacks and empty barrels. A stock increase is recorded as evidence, not proof of its cause.

Survival recovery now uses drink stocks reachable by at least one living citizen, matching the play monitor's counting rule; this does not establish access for every citizen. Empty brewing barrels must also be reachable from the embark anchor and pass availability checks. Total drink stocks remain separately visible for diagnosis. A persisted recovery assessment distinguishes available preparation, queued brewing awaiting simulation, uncertain actions needing reconciliation, and missing recovery capabilities. Only changes to that assessment are logged. It never authorizes unpausing, and shore candidates or bucket orders never count as a verified water fallback.

Read-only validation on 2026-12-05 confirmed six citizens, a paused game, zero drinks, zero reachable brewable ingredient stacks, and thirteen eligible empty barrels. Brewing orders remained pending. Preparing buckets or gathering designations does not resolve the paused production deadlock. A safe recovery path is still missing; the controller must not advance this fortress merely to wait for crops or thawing. The test suite passed 144 tests after these changes.

The follow-up brewing diagnostic distinguishes missing ingredients, barrels, manager validation, and completed reachable stills for each recipe. Existing orders never override a known missing prerequisite. Conditional or inactive orders remain unverified because their conditions are not evaluated. These observations are included in Ollama's recovery context and persisted with its recovery assessment. Gathering now responds to low reachable **brewable** ingredient stocks instead of total raw plants, and new brewing orders require a reachable completed still. The same paused-fortress check verified both existing brewing orders were active and validated, with the still reachable; both recipes lacked eligible ingredients. All 152 tests passed. Work-order status fields were checked against the installed script and [DFHack workorder documentation](https://docs.dfhack.org/en/latest/docs/tools/workorder.html); the controller does not force orders active or validated.

Gathering now persists an exact batch of up to eight surveyed plants before submitting designations. The executor rechecks the entire batch before changing any target and refuses a changed or duplicate target. After a lost response or restart, read-only observations reconcile those exact plants. Pending tracked batches prevent another gathering batch; unrelated survival work remains available. Missing or hidden evidence does not authorize a retry. When all target shrubs disappear, the result is `cleared_unverified`, not a claim that ingredients were harvested. Older receipts without coordinates retain their uncertainty and existing designation-count checks; their harvests are not retrospectively certified. Read-only live validation found eight eligible targets and verified their observation results without designating them or advancing time. All 160 tests passed, including timeout/restart reconciliation. Harvest-to-brewing acceptance still needs a separate safe simulation trial.

Drink-stock trends retain eight observations and require three distinct game ticks before estimating a decline. Repeated paused observations replace a sample instead of implying that supply is sustainable. Save, year, population changes, rewinds, or missing inputs reset the history. The forecast is net reachable-stock change, not measured consumption: hauling, access changes and production can affect it. Ollama receives the trend in its survival observation. When it predicts the emergency floor within twice the observed time window, furniture production yields to survival; this applies only to a forecast matching the current fortress, population and game tick. The trend never permits unpausing or bypasses action prerequisites. This is an early-warning component, not a verified survival policy or a remedy for the current zero-drink fortress.

The complete suite passed 171 tests after the trend integration. Trend validation uses synthetic observations; no advancing-time acceptance trial was performed. `project_progress.json` records milestone status and the latest completed component's actual validation boundary. Passing test counts are not a completion percentage.

**Rehearse Survival.cmd** runs four repeatable, offline multi-cycle scenarios through the real survival service: gathering followed by brewing and replenishment observations; lost gathering and brewing responses across two restarts; missing ingredients with a vanished order; and stopping after restart. Each uses a temporary disk-backed state file and confirms intent was saved before submission. The game adapter and model decisions are synthetic; no DFHack or Ollama connection is made. These rehearsals test coordination and persistence, not game mechanics, model quality, or survival. They do not satisfy live seasonal acceptance.

**Rehearse Ollama Survival.cmd** runs the same scenarios using the actual local model through the production Ollama client. Game access remains disabled; the output is saved to `model-rehearsal.json`, including decisions, elapsed times, errors and validation limits. The explicit run on 2026-12-05 passed all four scenarios with qwen3:8b and six model calls in about 53 seconds. All six decisions were constrained to a single eligible action, so this verifies model integration/schema compliance, not open-ended strategic judgment. The ordinary test suite remains offline and passed 175 tests.

Custom work-detail validation on 2026-12-05: Ollama selected unit 16709 from five observed adult candidates and the controller created `DC: Food supply` with `BREWER`, `PLANT`, `HERBALIST` and `HAUL_FOOD`. Independent reads confirmed the detail, selected membership, selected-only mode and effective labor flags. The game remained paused with six citizens at tick 371827. All 193 automated tests passed. Creation follows installed settings-manager struct usage; assignment and recalculation follow installed manipulator usage. [DFHack labormanager documentation](https://docs.dfhack.org/en/latest/docs/tools/labormanager.html) establishes that player-created details are retained while its `auto:` details are managed automatically. Actual job throughput and persistence after game save/reload remain unverified.

For a bounded dry-run or saved-state inspection:

```powershell
.\.venv\Scripts\python.exe fortress_loop.py --autonomous --dry-run --cycles 1
.\.venv\Scripts\python.exe fortress_loop.py --status --goal-file city_goal_autonomous.json --state-dir city-autonomy-progress
```

Only one autonomous loop per project can run at a time. Keep the single-request steward and legacy goal loop closed while autonomous mode is running; they do not share its action history. The legacy approval-based goal loop remains available through `.venv\Scripts\python.exe fortress_loop.py` (without `--autonomous`), **Manage City Goal.cmd**, and **Review City Proposal.cmd**. The original manual plan and state remain in `city-progress`.

Observation implementation reference: [DFHack Lua API](https://docs.dfhack.org/en/stable/docs/dev/Lua%20API.html). Installed API fields are additionally checked with read-only observations.

## Single-request steward

Open **Start Steward.cmd** for read-only conversation and proposals. Open **Start Steward with Approvals.cmd** only when you want to submit individual furniture work orders. Load a fortress through DFHack and pause it manually before approving an order.

Example: `Propose 2 beds`. Approval mode shows the exact order and requires a matching typed phrase for each submission. Press Enter to cancel. The default launcher cannot submit orders.

This first version supports beds, doors, tables, and chairs (DFHack calls chairs thrones). It does not autonomously play, inspect stocks, build rooms, or manage dwarves. Material selection is unspecified; the workshop determines it. Orders still need appropriate workshops, resources, and manager processing in game.

## Installation and checks

From PowerShell in this folder, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

The installer uses existing Python, creates `.venv`, installs pinned dependencies, installs Ollama if absent, starts its local server, and downloads `qwen3:8b`. Python must already be installed. For a different Python installation use `-PythonPath 'C:\path\to\python.exe'`. Change game paths/model in `config.json` if moving to another PC. It does not install Steam or Dwarf Fortress.

**Check Setup.cmd** checks both connections without changing game state. For a local model smoke test:

```powershell
.\.venv\Scripts\python.exe fortress_ai.py --smoke-test
.\.venv\Scripts\python.exe -m unittest -v
```

The tests mock all write commands: no test submits an actual game order. The script reads game mode, pause status, save name and site ID, plus DFHack help/job names. Only the local Ollama endpoint receives your request and this small state summary. Runtime inference needs no external API key. Initial downloads require internet.

## Approval safeguards

Model output is untrusted data. The steward accepts only a fixed schema, four item names, and integer quantities 1-100. It never executes model-generated shell, Lua, JSON workorder code, or arbitrary DFHack commands. It checks the current fortress again after approval, requires a paused fortress, and records approved submissions in `actions.jsonl`. This file contains save identifiers and action details; keep it private if desired.

If a submission times out or fails, its outcome may be unknown. The session blocks further orders; inspect in-game work orders before restarting. Never blindly retry. A successful DFHack return is not proof the items were produced. Keep the same fortress open while approving; do not concurrently switch saves or submit the same request in multiple steward windows.

## Verified interfaces

Setup verification on 2026-12-02: Python 3.14.3 environment created; Ollama 0.40.19 and qwen3:8b installed; dependency consistency check and seven mocked safety tests passed; one-command installer rerun passed; live DFHack read-only checks passed. The local model successfully proposed two beds in read-only smoke-test mode. No order was submitted and no game state was changed. The RTX 3050 Laptop GPU runs this 8B model partly on CPU (observed 61% CPU / 39% GPU), so replies can take a couple of minutes.

- [DFHack external command interface](https://docs.dfhack.org/en/stable/docs/Core.html#dfhack-run)
- [DFHack workorder syntax](https://docs.dfhack.org/en/latest/docs/tools/workorder.html)
- [Ollama Windows setup](https://docs.ollama.com/windows)
- [Ollama chat endpoint](https://docs.ollama.com/api/chat)

The installed runtime (Dwarf Fortress v0.53.17 win64 STEAM, DFHack 53.17-r1), queried read-only on 2026-12-02, reports `ConstructBed`, `ConstructDoor`, `ConstructTable`, and `ConstructThrone`. Current online documentation uses some different names (for example `MakeTable`); this project validates the actual installed names at startup and refuses incompatible versions. The verified executable is in the game's `hack` folder, not the game root.

Missing-citizen replacement retains every surviving food-team member and its original team size. It only considers replacement when the current complete citizen roster omits a recorded member, drinks are low, and at least four citizens remain. Temporary ineligibility alone is not a replacement trigger. Changes to membership of living dwarves, the labor definition, or the mode are treated as external edits and retained. A blocked update preserves the previous verified ownership record; an uncertain update keeps both its intent and prior evidence for reconciliation. The 201-test suite passed. In a synthetic model trial, qwen3:8b retained worker 101 and chose replacement 103; no game actions occurred. The actual team still contains its living worker, so live replacement remains untested.

Incremental expansion validation: 222 tests pass, including cardinal geometry connectivity, three-wide cross-sections, reserved-footprint overlap rejection, stop/dry-run/shortage gates, stalled progress, missing receipts and unsurveyed choices. A live read-only inspection of four default blocks rejected all four for occupied/unsafe footprints or roof constraints; details are in `expansion-survey.json`. No digging was designated. The screen permits recorded parent-room joins while rejecting unplanned neighboring openings, water, aquifers, heat, conflicting designations and unsafe roofs/support. It uses safety-only adjacent metadata without revealing tiles. These conservative checks do not certify future environmental safety. Live designation and excavation completion remain unverified, and the current zero-drink fortress remains paused.

Expansion bedrooms validation: 242 tests pass. Completed canonical expansion rooms receive separate bed, chest and cabinet tasks, then a bedroom zone and an eligible citizen owner. Placement and ownership use fresh checks; existing owners are preserved and uncertain assignments require reconciliation. Production counts fixed planned placements separately from the starter dormitory, preserving batch, wood and annual budgets. An actual Ollama trial with synthetic evidence passed after profession-based speculation was removed: the owner prompt now contains only observed IDs and enforces a neutral smallest-ID tie-break. A live read-only inspection rejected an unexcavated room, without changing the game. Successful native furnishing, ownership assignment, job throughput and housing satisfaction have not been demonstrated. This is shallow individual housing, not household-aware permanent-city planning. See bedroom-rehearsal.json.

Administrator offices (experimental): the expansion planner reserves one shallow office per distinct observed Manager/Bookkeeper without an owned office, before starting further private bedrooms. A dual-role administrator receives one room. The completed room gets a chair and table, then an office zone; Ollama selects pending furnishings and the recorded administrator. The service preserves foreign ownership and existing offices, stops if the intended dwarf loses the role, and reconciles uncertain assignments from independent observations. Production counts the reserved furnishings. It does not evaluate existing office quality, room-value demands, or actual administrator job execution. A finished office is required before another room is planned, unless its demand became obsolete or was satisfied by an existing office.

Office validation: 261 automated tests pass. The real qwen3:8b rehearsal selected supported furnishings and the intended owner with game access disabled (`fortress_office_rehearsal.py`, `office-rehearsal.json`). The initial trial incorrectly described proposed furniture as placed; the installation service now emits a host-authored pending-task description and trusts native observation for completion. The rerun used accurate pending wording. Live read-only inspection compiled the office Lua, observed one dwarf holding both roles with no owned office, and rejected the unexcavated prospective room. Six citizens, pause state and tick 371827 remained unchanged (`office-survey.json`). Successful native placement, assignment, record keeping and order validation at the office remain acceptance work.

Office API checks: the installed quickfort zone implementation maps `o` to `Office`; owner reads/writes use the documented [DFHack buildings API](https://docs.dfhack.org/en/51.11-r1/docs/dev/Lua%20API.html). The running installed interface was checked read-only. Version 0.6.0 keeps new experience retrieval separate from older controller versions.

Militia recruitment and diagnostics (experimental, runtime 0.7.0): the controller observes local squads, ordinary member slots, protected workers, current routine orders and iron equipment actually worn or held. Loose iron stock is not equipped armor. The readiness evaluator requires armor, helm, leg armor, two gloves, two shoes, shield and battle axe, training plus rest months, verified barracks and drink reserves. Equipment items covering the same body part do not count twice. The native observer deliberately leaves barracks verification false until an actual barracks-use check exists; schedule configuration alone is not observed training.

Ollama can select an eligible adult for an ordinary slot in an existing led off-duty squad. Recruitment protects administrators, essential food/tool workers and assigned custom work details; it reserves at least three quarters of the adult population for civilian work and requires ten drinks per citizen. The host pauses, rechecks the roster and candidate evidence, persists intent, invokes the documented member API and verifies membership independently. Lost receipts do not trigger blind repeats. Recruitment is gated on the future deep-city planner's actual-start record, which is not currently produced. Thus normal operation currently adds military diagnostics, not automatic enlistment. Creation of squads, leader appointments, iron production/uniform assignment, rotating training, barracks construction and combat remain unfinished.

Military validation: 279 tests pass, including equipment/readiness and recruitment/recovery scenarios. The real qwen3:8b rehearsal selected the more experienced of two synthetic candidates with game access disabled (`fortress_military_rehearsal.py`, `military-rehearsal.json`). Live read-only inspection reported six adults, two protected workers, zero drinks and no squads; no recruitment was eligible. Pause and tick 371827 were unchanged (`military-survey.json`). No existing squad was available to validate native schedule traversal or member assignment. The installed API and [DFHack military implementation](https://github.com/DFHack/dfhack/blob/53.17-r1/library/modules/Military.cpp) distinguish ordinary recruitment from leader setup. Military readiness and the full city goal remain unverified.

First militia commander (experimental, runtime 0.8.0): the guarded native administrator UI now supports `MILITIA_COMMANDER`. The controller intersects visible candidates with the military census to exclude protected workers, then rechecks eligibility, reserves, vacancy and menu state immediately before appointment. The native call independently repeats the workforce/drink checks in the same command as the UI input. Existing linked squads must be empty and off duty; occupied roles and active/populated squads are preserved. This service is gated on the future deep-city planner's actual-start record. It does not appoint anyone in the current zero-drink fortress.

A native role appointment receipt is not squad creation or leadership acceptance. Durable intent progresses only to `role_only` until an independent census matches the expected citizen, command assignment, linked squad, and position-zero member. Missing receipts retain the intent and are not blindly retried. If native appointment does not establish squad linkage, the controller reports that gap rather than fabricating success. Standalone squad creation and additional captain appointments still need implementation/acceptance; no empty squad is created through makeSquad as a substitute for leadership.

Commander validation: 291 automated tests pass, including stale candidate/role, protected worker, active-squad, reserve, timeout and role-versus-leader regressions. The real qwen3:8b rehearsal selected an eligible synthetic candidate after exclusion (`command-rehearsal.json`). Read-only native navigation reached the actual commander chooser and closed it; six visible candidates included the protected food worker and administrator, confirming the need for filtering (`commander-menu-survey.json`). A separate census confirmed the vacant commander assignment and no squads (`command-survey.json`). No appointment or squad creation was performed; six citizens, paused state and tick 371827 remained unchanged. The composed appointment Lua passed a compile-only check without execution. Actual leader creation remains unverified.

Large native commands now use the installed, documented `lua -f` script-file route above 6000 characters, avoiding Windows command-line truncation while keeping all guards in one native call. Temporary files are unique, removed after the call (including timeout), and never automatically retried. A harmless 40,000-character print command passed against DFHack with no game-state change; file-content and timeout cleanup tests pass.

Staggered training (experimental, runtime 0.9.0): Ollama can select a checked existing Staggered training routine. The guard accepts only the native six-month alternating-season patterns, with six rest months, one training order per active month, no explicit individual order assignments, and recognized minimum counts. It sets a minimum of two trainees and selects that routine; it does not create arbitrary orders. Initial activation requires at least two equipped soldiers, a leader, no direct orders, essential-worker exclusions, drink reserves and civilian staffing. Assigned barracks are checked for active zone type, reciprocal training flags, bounded dry/cool revealed floors, full zone coverage and paths from each member. These checks establish usable geometry/access only; `barracks_verified` remains false because actual training use is unobserved.

Each configured squad has a durable record. Independent observation must confirm the selected routine, exact months and six minimum counts before configuration is verified. Missing receipts do not trigger replay. Manual changes supersede the controller's record. Healthy configured squads do not prevent configuring a second squad. If reserves, essential-workforce protections, leadership or barracks checks fail, the controller selects a checked Off duty preset while preserving the training orders for later recovery. Uniform removal during rest months is expected: equipment gaps are reported separately and do not permanently disable an existing rotation. Activation still requires the full observed iron kit. Selecting native presets does not guarantee complementary calendars across multiple squads; custom staggering remains future work.

Training validation: 302 tests pass, including multiple squads, uncertain stand-down outcomes, manual edits, missing gear and shortage recovery. Real qwen3:8b selected the eligible synthetic staggered preset (`training-rehearsal.json`). Read-only inspection confirmed installed Off duty, Staggered training, Constant training and Ready presets and the Barracks enum (`training-survey.json`). There are no squads in the paused live fortress; schedule writes, barracks traversal with members, actual drilling and a complete training/rest rotation remain unverified. Six citizens and tick 371827 remained unchanged. The field layout/default presets were checked against the installed references and [DFHack military source](https://github.com/DFHack/dfhack/blob/53.17-r1/library/modules/Military.cpp); native schedule field changes are experimental and have not passed live acceptance.

Barracks construction and assignment (experimental, runtime 0.10.0): the shallow expansion planner now reserves a room for a populated squad with a verified living leader and no training-room assignment. It preserves existing training assignments and waits for the recorded room's assignment before planning further expansion. Ollama chooses zone creation and then training-only squad assignment. Native checks require the exact planned footprint, dry/cool revealed unoccupied floor, continuous zone coverage, access from the recorded entrance and every member, an active zone and a resolved local squad. Other room uses, other squads and active schedules are preserved. Assignment waits without repeated model calls while the squad is not off duty. Independent observation checks both squad-to-zone and zone-to-squad training flags; receipts alone do not verify success.

This is a clear initial training floor. Weapon racks, armor stands, equipment-storage arrangements and permanent military-district design are not implemented by this component. The native API argument was verified with temporary holder flags and nonexistent IDs, which changed no squad or building; this is not live assignment acceptance. The installed quickfort mapping is `B` for Barracks. `updateRoomAssignments` takes the civzone ID as its second argument, as confirmed by the DFHack military source, despite older documentation naming that parameter assignment_id.

Barracks validation: 317 tests pass. Real qwen3:8b selected both zone creation and assignment in a synthetic dry-run with game access disabled (`barracks-rehearsal.json`). Read-only live inspection rejected a nonexistent squad and confirmed there are no squads (`barracks-survey.json`). The six-citizen fortress stayed paused at tick 371827. Safe-room traversal, actual zone construction, reciprocal native assignment and training use still require live acceptance. Completed-room count remains distinct from fortress survival and full-city completion.

Iron kit production (experimental, runtime 0.11.0): Ollama can select one missing iron breastplate, helm, greaves, gauntlet, high-boot, shield or battle-axe job. The host supplies fixed material/subtype recipes with numeric quantity one; it never accepts model-authored workorder JSON or executable quantities. Installed workorder source and raw item definitions were checked against the [DFHack workorder documentation](https://docs.dfhack.org/en/53.11-r3/docs/tools/workorder.html). One job does not imply one resulting item: actual stock must be observed, including paired products.

Production requires a manager, an existing reachable ordinary forge, healthy drink reserves, and a conservative screen of at least three available iron bars and two fuel bars. These reserves are not a recipe-cost calculation. A pending kit order blocks all additional kit orders. The service records intent before submitting, verifies a unique newly observed exact order, and later waits for new stock after that order disappears. A missing receipt, missing output or ambiguous order never triggers blind replay. Stock growth does not prove causation or equipping. The service limits itself to 40 attempted jobs per game year and remains behind the actual deep-city-start gate.

The supply observer excludes forbidden, damaged, inaccessible, occupied and reserved equipment from free stock and checks armor maker race. Currently any nonfree exact iron kit—including gear already worn—blocks production until allocation can be resolved. This deliberately conservative limitation means partial equipment sets cannot yet be autonomously topped up. Forge construction, ore smelting, fuel production, uniforms and positive forging acceptance remain unfinished.

Iron validation: all 21 focused tests pass, covering deficit calculation, excess gear on another dwarf, infinite orders, dry-run behavior, uncertain results, changed context, supply gates and durable intent. Real qwen3:8b chose armor in a synthetic dry-run (`iron-rehearsal.json`). Native observation resolved all seven recipes and rejected a deliberately stale request before submission (`iron-survey.json`). No live order was submitted. The fortress stayed paused with six citizens at tick 371827; available iron bars, fuel, forges and drinks were all zero. Full-city and seasonal survival acceptance remain outstanding.

Equipment allocation refinement (runtime 0.11.1) replaces the blanket reservation hold above. The observer reads each local squad position's native uniform assignments and assigned-item list, item ownership and holder. Usable, correctly sized, reachable allocations reduce the corresponding soldier's production deficit even during rest months. Worn and allocated item IDs are counted once, excess gear on one soldier cannot satisfy another, and civilian claims are preserved. Conflicting owners/holders, multiple squad claims and unavailable military allocations still hold production. Unavailable loose items do not satisfy demand or block all other production. This observes allocations; it does not create uniforms or certify wearing, body-part coverage or training readiness.

Order reconciliation now recognizes newly usable allocated output as well as free stock, so immediate uniform allocation does not hide a completed product. Known reserved items are included in the pre-submission baseline, preventing an old item becoming available from being labeled new output. Causation and actual equipping remain separate and unproven.

Allocation validation: 346 Python tests pass. Seven synthetic native-Lua cases cover loose stock, rest-month reservation, worn gear, civilian ownership, conflicting claims, inaccessible allocation and duplicate assignment (`iron-allocation-fixtures.json`). A real Ollama rehearsal selected the sole synthetic armor deficit. Read-only live observation (`iron-allocation-survey.json`) left the six-citizen fortress paused at tick 371827. There are no actual squads in this save, so positive native uniform allocation, production and wearing acceptance remain outstanding.

Initial uniform configuration (experimental, runtime 0.12.0): Ollama can select a previously empty uniform on an occupied, resolved, off-duty militia position. The fixed profile requests an exact iron breastplate, helm, greaves, gauntlets, high boots, shield and battle axe, with replace-clothing and exact-match flags. Existing customized profiles are preserved. Enough free/allocated gear must cover the entire observed militia before any profile can be configured; individual loose kits cannot be promised repeatedly to multiple soldiers. Drink reserves, civilian staffing, protected workers, leadership, roster and native context are rechecked before mutation.

Each request is durably recorded before submission. A subsequent independent read must match the exact specification fields and flags before configuration is verified. Uncertain or partial changes are held without replay; later manual edits supersede verified records. Configuration is not proof of wearing. Off-duty civilians may not collect their kit until an equip-ready routine is commissioned; that transition, adaptation of existing custom profiles and live pickup verification remain future work.

There is no documented general DFHack uniform setter. This implementation is an experimental direct native-structure adapter, checked against installed structures and the [DFHack military update flags](https://github.com/DFHack/dfhack/blob/53.17-r1/library/modules/Military.cpp). Existing native templates have one specification per category, including gloves and shoes; readiness still requires two actual gloves and two actual boots on distinct body parts. Read-only constructor/template observations are saved in `uniform-survey.json` with reusable `uniform_survey.lua`.

Uniform validation: 364 Python tests pass, including actual policy/service integration, empty-profile versus vacant-position distinction, preserving custom uniforms, shared-stock coverage and uncertain outcomes. Detached real position/specification objects passed construction, exact-profile readback and repeat-rejection checks (`uniform-profile-rehearsal.json`); mutable game globals were shadowed and objects deleted afterward. Real qwen3:8b selected the eligible synthetic target (`uniform-rehearsal.json`). Live inspection found no squads and a deliberately stale request was rejected before mutation. No real uniform, order or time change was made. Full-year operation and the complete city remain unverified.
