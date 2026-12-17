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
| `fortress_ai.py`, `fortress_loop.py`, `fortress_autonomy.py` | The main loop: reads the game through DFHack, runs the services in turn, asks the local model when a choice is its to make. |
| `fortress_*.py` (about 120 modules) | One concern each: rooms, districts, well, quarry, deep shafts, stocks, metal, military, gatehouse, killbox, justice, moods, memorials, councils, chronicle feeds. |
| `*.lua` (about 110 scripts) | Run inside DFHack to read and act on the game: plan and dig rooms, place jobs at workshops, assign squads, seal aquifers, lock hatches, pull levers. |
| `pause_watch.lua`, `water_watch.lua`, `seal_watch.lua` | In-game watchers that run every few frames: keep the game unpaused, react to arrivals at once, seal water as it is met. |
| `test_*.py` (about 140 files) | Unit tests for the rules, run before every change is deployed. |
| `harness-changes.json` | Every harness version: what went wrong, what was learned, what changed. |
| `Start Dwarf Civilization.cmd` / `Stop Dwarf Civilization.cmd` | Start or continue a fort (the launcher works out which fort is loaded and follows it), and stop it. |

## Running it

Requirements: Windows, Dwarf Fortress (Steam, v50+) with DFHack, Python 3 with the packages in `requirements.txt` in a `.venv`, and [Ollama](https://ollama.com) with `qwen3:8b` pulled. Point `config.json` at your Dwarf Fortress folder, run `Check Setup.cmd`, load a fort (or embark a new one) in the game, then run `Start Dwarf Civilization.cmd`. `Run Tests.cmd` runs the test suite.

## Forts so far

- **Phantomstandard**: the first long-running fort; ended when the game crashed, and was eulogised in-world on the blog.
- **Brassvessels**: the current fort, now into year 270 with a five-floor city above the first cavern, a walled courtyard with a wagon drawbridge, a killbox with archers, and a long list of lessons learned the hard way (read them on the blog).

---

*Below: the harness's older development notes, newest first. The full record of every version is in `harness-changes.json`.*

## Runtime 0.14.0

### Petitions: what did not hold (0.75.1)

- The petitions answered by 0.74.0 through the game's data did not hold: the same performers and monster slayers (Kemus Enersudem, Zas Vucarnökor, Adith Buhshezpa) and the metalsmiths' guild petitioned again under new numbers. Clearing the agreement's not-accepted mark and marking the visitor resident is not what the game's own Accept does. Answering is turned off (`fortress_petitions.ACT`); petitions are still read and reported. The guild already recorded (the metalsmiths) keeps its planned guildhall.
- Monster slayers petition with the reason `eradicate_beasts`; it now counts against the visitor share and opens the cavern entrance.
- The season's council: a slip in an answer (a wing named twice) is mended instead of throwing the whole answer away; the first council's answer was lost that way and the character answered instead.

### The local model's councils: a season's course, and every threat (0.75.0)

The owner (2026-12-07 20:43): one council a season for the many choices the rules made alone, a question to the model for each threat with the game paused while it answers, and the fort's character swaying both.

- **The season's council** (`fortress_seasoncouncil.py`, service `seasoncouncil`): once a season the local model answers one question with many parts, each from a fixed list: the season's focus (food, building, military, culture), rooms dug at once, the city's wing order, the mining pace, which veins to follow, whether to begin this season's great work, how new rooms are engraved, stock scales for trade goods, furniture and drinkware, brewers, the cavern entrance, how much of the visitor share to use, and a shift of one leaning by up to 10 points (the councils' drift is bounded at 20 either way). The facts include the fort's character and favourites, moods, food, drink, beds, threats, rooms under way and institutions missing; the prompt asks it to be swayed by the character. Without an answer, the parts not already swayed by the character elsewhere come from the character. Effects: food focus keeps the farms working; building lets all crews dig; military adds three to the spare kit (never more than fifteen); culture adds a performer and a scholar to each hall; crews, wings, veins (`prospect.lua` `only`), mining pace, decoration, stock scales, brewers, great work timing, cavern and visitors each go to the rule that uses them.
- **The war council** (`fortress_threat.py`, in `defence_step`): when enemies are first seen outside the fort, or grow by half, the game is paused (the overseer's own hold, which the pause watcher respects) and the model chooses: hold inside (hatch locked, no sally), fight (the squads go out, the hatch left open), or fight if strong (the rule). The game resumes the moment it answers. Without an answer the character decides: a martial hold (arms 65+) fights when half as many soldiers are ready as there are enemies. Enemies inside are always fought, unasked. `defence.lua` takes `stance`.
- **Fewer, better questions:** the model's "what to focus on now" was asked 189 times in six hours (40% of its time); it is now asked once a game day, and between answers the next service with work goes on.

### Down past the cavern; petitions answered (0.74.0)

The owner (2026-12-07 20:16): when the dwarves hit a cave they must dig down around it, with one entrance to the cave for those who came to slay monsters; and petitions to reside must be accepted up to the allowed number.

- **A shaft beside the cavern** (`fortress_deep.py`). The old mine stopped for good at the cavern (mine15). Now a tunnel runs from the mine stair on the last sound level (mine14) to a column beyond the old cross gallery, and a stair goes down from there a level at a time (`deepA0`, `deepA1`..), each level with a small cross of tunnels, each checked like a mine level (open ground, water, magma or hot rock beside it stops that attempt). When a level meets open ground, the next attempt (B, C..) starts from the deepest sound level of the one before and tries the next column, further off. Paced like the mine (`mine_pace`).
- **One entrance:** the locked hatch over the old mine stair (`mine_seal`) is the cavern's one way in; it is opened while monster slayers live in the fort (residents who came as warriors, or holders of the monster slayer occupation) and no threat is in sight, and locked again otherwise (`rooms.lua`, `unlock`).
- **Petitions** (`petitions.lua`, `fortress_petitions.py`, service `petitions`, daily, never while the game's petitions screen is open). Performers and monster slayers are admitted up to the visitor share (`skills.institutions.visitor_room`); other residency petitions are welcome like immigrants; guildhall and temple petitions are accepted, and each accepted guild gets a guildhall in the civic floor's last two wings (quickfort `m{location=guildhall profession=...}`, tables, chairs, statues). An answer is recorded as the game records it: the agreement's not-accepted mark is cleared, it leaves the list, and an admitted visitor is marked resident. This is the first time the harness answers petitions; whether the game keeps residents admitted this way will be checked against the residents count.

### Somebody in the halls (0.73.0)

- The fort's two taverns, two libraries and two hospitals had nobody serving in them. The game keeps a hall's staff as occupations (`world.occupations.all`, each naming its location and site); `staff.lua` adds them the way the location screen does and names the dwarf. Service `staff` (`fortress_staff.py`, once a game day): each tavern a tavern keeper and two performers (three from 100 citizens), each library two scholars (three) and a scribe, each hospital a doctor (two). Temples have no such places (priests come with the gods' own orders).
- The most skilled at the work first (social skills, music, dance and poetry, learning, writing, medicine); with nobody skilled, whoever the workshops miss least. Never soldiers, nobles, miners, brewers, smiths, or the unhappy. A place whose holder died or left is freed and filled again.

### Many hands: several rooms at once (0.72.0)

The owner asked (2026-12-07 19:58) why a fort this far along had no storage floor, and whether the harness was too bent on survival.

- **Why:** every room in the fort, from the first well to the grand city, waited in one line: at most one new room was dug at a time, and each city room waited for the one before it. With 130 dwarves and 14 miners, the city's floors came one wing at a time, and storage stood behind the workshops in that line. Two stockpiles existed, both for food.
- **Now:** rooms are dug several at a time: one crew for a small fort and one more for every thirty dwarves, five at most (`crews`). A city wing waits only for its own floor's streets, a floor's streets only for the floor above (the stair runs through them) (`city_dependency`); the great works and civic wings the same. The city's order puts every floor's streets first, then the public halls, storage, homes (before storage while beds are short), workshops, and the rulers' rooms last; only the rulers' rooms wait for a bed for everyone (`city_order`).

### Bedrooms closed again; refuse carried away (0.71.0)

The owner looked at the game (2026-12-07 19:31) and found bedrooms with no walls, and refuse and bones the dwarves were not allowed to touch.

- **Bedroom walls.** The miners following ore and gem veins on the stone quarter's level had dug through bedroom walls (13 bedrooms on that level had four or more open sides). `fortress_rooms.bedroom_walls(plan)` now works out every private bedroom's sides that belong to no planned room (cells have `sides`; the older rows of door, bed, cabinet and chest are traced from each bed): vein following never marks those tiles (`prospect.lua`, `keep`), and any of them found dug open is walled again with a constructed wall (`rooms.lua`, `wall_sides`; corridors and other rooms are never walled). The log says how many sides were closed.
- **Refuse.** The fort had 1,644 forbidden items lying about (1,060 outside) and no refuse stockpile at all. New service `refuse` (`refuse.lua`, every quarter day): standing orders no longer forbid invaders' dropped gear or used ammunition; refuse outside is gathered unless a threat is in sight; forbidden items the dwarves can walk to are unforbidden (never on hidden ground, outside under threat, or beyond the sealed cavern). The civic floor's second wing is now a refuse stockpile (quickfort `y`, bodies and bones too) instead of a dump zone, and is dug first on that floor.

### A jail and a refuse dump: the civic floor (0.70.0)

- `fortress_civic.py`: a civic floor two levels above the grand city's public floor (one above the great works), in the city's wing pattern around the same stair. Wing 1 is the jail, a Dungeon zone (quickfort `j`) with six iron chains for the sheriff and the captain of the guard; wing 2 the refuse dump (quickfort `d`), deep and away from the halls (miasma and "saw a dead body" were among the commonest bad thoughts). Wings 3 and 4 are kept for guildhalls.
- The civic rooms are wanted before the rest of the grand city, in the institutions council's order (justice → the jail, refuse → the dump), once the fort is safe (the city's check without beds) and stone is quarried.
- Iron chains: new recipe `iron_chain` (MakeChain at the forge, one iron bar and fuel) and stock `chain`, made only when the jail waits for them.

### The fort's character at work, and great works (0.69.0)

The variety system, parts 2 to 5 (`fortress_variety.py`, `fortress_greatworks.py`). Every nudge has a fixed range; survival steps and the owner's rules stand.

- **Materials:** statues and memorial slabs are made of the leaders' favourite stone while free boulders of it exist (`direct_jobs.lua`, `favourite_stone`; the token is kept in the profile as `stone_token`).
- **Decoration:** each room is stamped, when it is begun, with the character of that moment (`skills.rooms.styled`); a room begun under splendour 65 or more is engraved all over (`rooms.lua`, `engrave_all`), and under thrift (35 or less) a working room outside the city is left rough. Rooms begun earlier keep what they had (the owner's rule).
- **Stocks:** crafts, tables, chairs, goblets, cabinets and chests scale 0.75 to 1.5 with splendour or company (`fortress_stocks`, `stock_scale`).
- **Military:** the spare iron kit is 10 to 15 pieces of each kind with arms, never under the owner's ten (`fortress_metal`, `reserve`).
- **Depth:** a mine level every 14 to 42 days with depth (28 in the middle) (`fortress_rooms`, `mine_pace`).
- **Build order:** the institutions council sees the character, its chief god and the order the character leans to; without a usable answer, that order is used.
- **Great works:** once a season, while none is being built, the council picks one from the works the fort can supply now; without an answer, the best fit to the leanings and the chief god's spheres. Eighteen works: statue garden, grand library, feast hall, armoury, memorial hall, deep shrine (to the chief god), temple for every god, sculpted gate, market hall, great forge, hall of heroes, mausoleum; and waterfall court, hanging gardens, bathhouse, glass hall, zoo and observatory, offered only once the fort has water works, soil, glass, tame animals or a shaft to the sky. They are built on their own floor one level above the city's public floor, four wings in the city's pattern (rooms `great_streets`, `great1`..`great4`), with new stocks for statues, slabs, weapon racks and armour stands at the mason's.
- Not done: the grand city keeps the layout chosen from its first mayor (rooms already planned under that character); specialist workshops come from the city's workshop floor (all 24 kinds).

### The fort's character, part 1: the profile (0.68.0)

- The variety system the owner approved on 2026-12-07 (proposal doc "Variety system proposal: a fort with its own character"). Leaders count about two thirds (mayor 35, manager 15, militia commander 10; a noble takes the mayor's weight), the land a quarter, the fort's history the rest.
- Seven leanings, 0 to 100 (50 changes nothing): splendour (thrift..splendour), arms (peaceful..martial), learning (practical..scholarly), company (private..communal), ways (inventive..traditional), depth (builder..delver), faith (worldly..devout). Favourites: the stone, metal, wood and gem the leaders like (mayor first), a motif (a creature or plant they like), the fort's chief god and its three most worshipped gods with their spheres.
- `character.lua` (read only: leaders' facets, values, likes and gods; worshippers per god; trees seen) + `fortress_character.py` (service `character`, once a game day). A new profile is recorded only when the leaders change or a leaning moves 10 points; each profile is kept with the tick it began in `fortCharacter.json`, because the owner wants a new character to shape what is built from then on, while what is built keeps the character it was built under.
- This part changes nothing in the fort. Phantomstandard's first profile: devout 73, martial 69, splendour 65; sandstone, steel and rose quartz; chief god Erib (hunting, day).

### A sheriff; the city moves again (0.67.0)

- Justice, first in the council's order: the sheriff (from 20 citizens) and the captain of the guard (from 50) are offices the nobles rule fills, choosing by judging intent, discipline and fighting skill (`OFFICES`, `nobles.lua`). The jail comes next.
- The grand city had stopped after its first floor since midday. Its safety check asked for every soldier of all four squads in all eight iron pieces (0 of 40 at the season's count) and a bed for every dwarf (117 for 130). It now asks for ten soldiers armed and in iron armour (20 are), and when beds are short the homes floor (and the streets and stairs above it) is built before the workshop and storage wings, which still wait for beds.

### Institutions: the owner's population policy and a council for it (0.66.0)

- Owner's policy (2026-12-07 18:25): dwarf immigrants are always welcome, up to a **population cap of 1000**; performers and monster slayers who ask to live here are taken while they stay at or under **10% of the citizens**, and the council may move that share by up to 5 points either way.
- `institutions.lua` + `fortress_institutions.py` (service `institutions`, once a game day): sets the game's population caps to 1000 (the game's init had 300, strict 220) and reads petitions waiting, residents admitted, offices filled or vacant (with holders' leading traits), the halls (locations) and their staff, crimes, restraints and zones, into `skills.institutions`. The log names what is still missing.
- Once a season the council (the local model) orders eight institution projects (justice, hall staff, petitions, refuse, hospital supplies, nobles, guildhalls, pastures) and chooses the visitor share change from five fixed steps; the rules that follow carry out its order. No usable answer: the last decision stands.
- The first reading (year 260): no sheriff, no captain of the guard, no jail (30 crimes recorded, one punishment waiting), eight halls with no staff at all, eight petitions unanswered (seven to settle: five performers, two monster slayers; one guildhall for the woodworkers), no refuse dump.

### Calm dwarves to the squads (0.65.0)

- The wiki's advice and our moods record agree: drill and danger make a stressed dwarf worse. Squads are no longer filled with dwarves who are already unhappy (stress 50000 and over), and a soldier who has become miserable (90000 and over) is let go in quiet times, two a check at most (`defence.lua` 3c; log "let go from the squad"; event `soldiers_discharged`). The squad is filled again from calmer dwarves.
- Tried and not shipped: cooked meals. The kitchen has no meals and a lavish-meal work order has sat for a year without becoming a job; a job placed directly took two barrels of wine and produced nothing. Cooking stays open until the job's ingredients are understood.
- The first week of goblets: "drank without a cup" fell out of the commonest bad thoughts.

### How the fort feels; a cup to drink from (0.64.0)

- Owner's request (2026-12-07): track the dwarves' moods and improve them by the means the game offers. `moods.lua` (read only) and `fortress_moods.py` (service `moods`, once a game day) record every citizen's stress, the needs left unmet (focus "distracted" or worse) and the strongest feelings of the last month with the thought behind each. One line a day goes to `moods.jsonl` in the fort's state folder and a summary to `skills.moods`; the log says once a game week how the fort feels, and at once when a dwarf becomes miserable. The bands are the live page's: miserable at stress 90000 or in a bad mood, unhappy at 50000, content at -25000 or below.
- The first reading (year 260, spring): 39 content, 83 getting by, 5 unhappy, 2 miserable. Most common bad thoughts: needs unfulfilled, drinking without a cup (121), the same drink (111), the same food (78), ghosts (41), crowded tables (36). Most often unmet: acquiring something, crafting, a good meal, fighting, martial training.
- First remedy: stone goblets are their own stock (10 and half a goblet a dwarf, at the craftsdwarf's), no longer counted as trade crafts.

### Outnumbered, the squads stay in (0.63.0)

- In Opal 259 a goblin siege of twenty-four came. The squads, many of them new recruits without armour, were ordered out at once and three died in two days.
- `defence.lua` now counts the soldiers ready to fight (a weapon in hand and iron body armour on) against the enemies in sight. While the enemy is still outside and outnumbers the ready soldiers, no kill order is given: the alarm calls everyone in and the hatch is locked once nobody is left outside. Inside the fort the squads always fight. The log says when the balance turns either way.
- Brewers are no longer drafted into squads (in 0.62.0 three new brewers were taken into the squads the next cycle, and one died in the siege).

### Enough brewers (0.62.0)

- Drink was falling (540 to 476 in a month, 130 dwarves; survival wants four a dwarf) while both stills held six jobs each and nobody worked them. Only two dwarves were allowed to brew: the "DC: Food supply" work detail, made when the fort was seven, lets only its chosen members brew, and no other detail covers brewing.
- `brewers.lua` (called from `brew_step` whenever brewing is wanted) adds brewers until one citizen in 25 may brew, at least two and at most three a still (`fortress_skills.brewers_wanted`). It never removes anyone, and skips nobles, soldiers and miners; the most skilled brewers come first, then dwarves with the fewest other skills, so no smith is taken from the forge.

### Full squads without captains; a save that waits its turn (0.61.0)

- Since 0.60.0 no captain has left. But a squad without a captain could only be filled to nine (the game keeps its first place for the leader, and DFHack's call refuses it), and the squads had fallen to 32 of 40. The first place of a squad without a captain is now filled the way the game records a leader, so each squad is a full ten.
- Saving the overseer's memory failed several times an hour on Windows ("Access is denied") when another program had the file open, and a rule lost its cycle. The save now tries again up to five times (`fortress_loop.atomic_write`, a file the other session also edits).
- A swamp titan was seen in late summer 259: the alarm called everyone inside and the hatch was locked; it went.

### No captains (0.60.0)

- Eight dwarves appointed militia captain in 0.58.0 and 0.59.0 left the fort within a month, chosen by the world to lead or police new settlements (The Seals of Persuasion, The Ochre Halls); one other dwarf left in that time (the other Claude session spotted it). The fort keeps its squads but no longer appoints captains: the squads beyond the first serve without one, and any captain still in office is relieved and stays a soldier.
- Forging: up to three of a piece a cycle (three forges), and ten charcoal jobs at a time over the wood furnaces while logs are plenty; the forge had 134 bars and no fuel.

### Captains and forges (0.59.0)

- One of the three new captains, Inod Shemrikkir, left within days to lead a new settlement for the civilization (the game's doing: he is now expedition leader of The Seals of Persuasion), and his squad was left without a leader. A squad whose captain has gone now gets its best fighter as captain.
- Thirty new soldiers need about 260 forgings of iron; one forge and one wood furnace would take years. The workshop array gets a fourth row: two more forges and a wood furnace, beside the rows of carpenter's, mason's and jeweller's workshops (all nine of which stand).

### A squad for every thirty-three (0.58.0)

- **The owner's rules for defence.** A full squad of ten for every thirty-three dwarves, up to six squads: the militia commander leads the first, a militia captain each of the others (the overseer appoints the best fighter it can find and, when no captain's office is free, opens one, as the game does when a player adds a squad). Every squad gets the barracks, staggered training, the iron uniform once there is iron for it, and the order to kill what threatens the fort.
- **A reserve of ten** of every piece of the iron kit (battle axe, shield, helm, mail shirt, breastplate, greaves, gauntlets, high boots) is kept in store beyond what the squads wear; the forge makes what is lacking plus what brings the reserve back to ten.
- **The kit is counted once a season**, while the squads train in it (the owner's rule): the count stands until the next season's; the members short of a piece are told to look again at the count.

### What the squad actually wears (0.57.0)

- The owner asked how many were fully equipped: all ten were *ordered* into iron, but four wore the whole kit (others had four to seven pieces; one, none). The overseer had counted the order, and forged by counting every iron piece in the fort, including ones carried off by the dead and the departed.
- Now the defence rule reads what each member wears, piece by piece, and the free pieces lying about; the forge makes only what nobody wears and nobody can pick up (on the day: one battle axe, one shield, three mail shirts); members short of a piece are told each cycle to look again; the board counts members *wearing* full iron.

### Enough food, and an array of workshops (0.56.0)

- **Food has a focus** (the owner's rule): once the store holds 500 or more (and five a dwarf) and is not falling, the farms are not the fort's focus: no new plots are dug, the planting target holds the store where it is instead of climbing with every migrant, and brewing is never held back for food. When the store falls under that line, or is a fifth smaller than a season ago, the fort turns back to farming for a whole season (new plots and twelve plump helmets a dwarf again). Each turn is said in the log.
- **An array of workshops** (the owner's rule): three carpenter's, three mason's and three jeweller's workshops in rows beside the third mine level's long gallery, built once the fort has between fifty and a hundred dwarves: the more cheerful, hopeful and confident the overseer, the sooner (Phantomstandard's leader is middling: seventy-five). The workshop jobs are now spread over every workshop of a kind, the least busy first, three to a workshop.
- The planting target's message is said only when it moves by a fifth or more.

### A sapling in the hall (0.55.0)

- For two game months no room moved: a sapling had sprouted on a soil floor of the first hall, the core rule counted that tile as undug, and the rooms rule waits for a dug core. Saplings and shrubs on dug ground now count as dug, and once the core has been dug the rooms go on whatever later happens to it.
- The carpenter's workshop, rebuilt after the autumn's fights, sat with its job suspended for two months (items on the site), so 89 chests, 84 doors and every bed waited. A building job still suspended a day later is now taken up again directly; the builders clear the site.
- 982 dig jobs were left over on the sealed cavern level, unmarked and unworked. Dig jobs whose tile is no longer marked and that nobody works are dropped.
- Year 258's report card: not passed (the overseer was changed eight times; the improvement loop), and one dwarf died of thirst or hunger.

### The dead (0.54.0)

- Twelve dwarves died in 258 and the burial hall holds eight. A **catacomb** of eighteen tombs is dug beyond the end of the first lower hall once the fort has forty dwarves, each coffin its own tomb; coffins are now made of stone by the stoneworkers.

### After the fights (0.53.0)

- Workshops and the depot were being rebuilt after the autumn's fights and their building jobs sat suspended (the carpenter's among them, so no beds were made). Every cycle the overseer now asks DFHack to resume suspended building jobs (`unsuspend`, which leaves alone those waiting for materials).
- The miners no longer mark ore and gems on the cavern's level or the sealed level above it.

### Killers in the halls (0.52.0)

- In the autumn of 258 a fight around a visiting necromancer killed seven dwarves inside the fortress, by visitors' hands and by raised skeletons, over three days. The squad was never sent: none of the killers was an invader, a beast or (to the game's own test) undead. The defence rule now also counts as a threat **whoever killed one of ours within the last week and still walks where the dwarves can see**. Never a member of our own civilization, and never the unseen hand behind a death by drained blood.

### The cavern (0.51.0)

- The mine broke into a great cavern twenty levels below the ground (mine level 15): open air, trees, and the stair itself hanging over it. The mine stopped as designed, but the first version shut the hatch at the top of the stair, which locked the miners out of fourteen good levels and left the city without a site.
- Now: a breached level stops the mine and a hatch is **locked over the stair one level above the cavern**; the hatch at the top stays open, so the levels above are worked as before.
- **The city's site when a cavern is in the way**: the five sound levels above it, with one level of rock left between (here fourteen to eighteen levels below the ground). The brief asked for twenty or more; this ground does not allow it from this shaft. A second shaft to get below the cavern is on the list.
- The trade depot, unbuilt since the siege: its building job had been suspended by the game (bodies and gear on the site). The trade rule now takes a suspended depot job up again.

### The grand city, stages two to four: floors, wings and block floors (0.50.0)

- **The layout** (`fortress_city.city_layout`): around the mine stair, five floors of four wings each (thirteen tiles by thirteen), joined by streets three tiles wide, in one of five plans after the leader (ring, cross, grid, spine, branches). Top to bottom: the public floor (the heart of the city in the first wing: dining hall and tavern, temple or library as the leader's temper has it; the hospital; library; temple); a floor of nothing but workshops, twenty-four of them, six to a wing; storage directly beneath, two stockpiles a wing matched to the workshops above (bars and gems, stone and wood, food and goods, cloth and leather); homes, twelve private bedrooms a wing; and the rulers' rooms, two to a wing, six tiles by six with a floor of block, a door, bed, cabinet, chest, table and chair.
- **Slowly, and only when safe**: city rooms come last in the order, one at a time, a floor's streets before its wings, and a new one starts only while the well works, the store holds four meals and four drinks a dwarf, everyone has a bed and the squad is in iron. A room begun is finished.
- `rooms.lua` now takes several stockpiles a room and floors laid in block (a construction on each tile, furniture waiting until its tile is laid). The game cannot engrave what is built of block: the rock around the rulers' rooms is smoothed and engraved, the block floors are not.
- Not yet: block walls, choosing the most-made block, moving production down, giving the rulers their rooms.

### The grand city, stage one: its site and its style (0.49.0)

- **The brief** (the user's): once the fort survives, a grand city is built slowly, twenty to forty levels below the ground, in floors: a public floor (hospital, grand dining hall, tavern, library), a floor of workshops with a floor of storage directly beneath it, a floor of homes, and a wing of fine six-by-six rooms for the rulers built of one kind of block; corridors three tiles wide between the wings; every fort's city different, after its expedition leader's temperament.
- **The site** (`fortress_city.py`): the mine is the exploration shaft. It now goes down a level a week until it has dug five sound levels in a row at least twenty below the ground; those five hold the city. Then the mine slows to a level a month.
- **The style**: the leader's traits, as the game gives them, choose the plan (grid, ring, branches, cross or spine), the heart of the city, the width of the main street, the size of the hospital, whether the stair is guarded, and how much is engraved. Chosen once per fort, recorded with its reasons, and said in the log.
- Not yet built: the floors themselves (next stages). The game cannot engrave walls built of blocks, so the rulers' rooms will be block-built and the natural stone around them engraved.

### The mine (0.48.0)

- **Deeper and deeper for minerals.** A mine stair goes down from the middle of the workshop street, a hatch over it, and on each level the miners dig a gallery in a cross (sixty tiles east to west, sixteen north to south) and follow whatever ore and gems it uncovers. A new level starts once the one above is dug, no faster than one a month, up to thirty levels.
- **Blind, and stopped by what is seen.** Nothing hidden is read. If the miners can see open ground nobody dug, cavern growth, a pool, magma or hot rock beside a gallery, the mine stops there for good, its marks are withdrawn and the hatch over the stair is shut. Water stops a level as it does any room. Adamantine is never followed.
- The first siege (an elven war party of 47, early 258) was met by the squad in iron: all 47 killed, three dwarves lost. The year's card will say the overseer was changed: the user asked for a nine-hour improvement loop.

### The werebeast (0.47.0)

- A werechinchilla came in the autumn of 257 and killed a woodcrafter; the defence rule knew invaders, great beasts and the undead, but not a night creature, so the squad was never sent. Any creature the game counts as dangerous and the dwarves can see is now a threat, and the rule looks twice a day.
- **The bite.** A dwarf bitten by a werebeast carries its curse, turns on the others at the full moon, and every bite makes another. The overseer now sends such a dwarf away from the fortress (the game lets a fortress expel a citizen; DFHack's emigration tool does it) and says so. If it cannot, it says that instead.
- **Stone furniture.** Eighty-four doors, chests and cabinets waited on one carpenter. Where the fort has hard stone the stoneworkers now make those three; the carpenter keeps to beds, bins and barrels.

### Eighty dwarves, one still, three picks (0.46.0)

- At 80 dwarves, 72 stood idle while drink fell to a drink and a half a head: the fort's one still brews one barrel at a time, and three miners dug for everyone. Workshops and tools now follow the dwarves too.
- **A brewery**: two more stills at the end of the cross street, and brewing is queued three jobs to a still instead of three in all.
- **Picks and miners**: one miner for every twelve dwarves (never under three). The forge makes iron picks for the miners the fort lacks, before the heavy armour, and when a pick lies free a dwarf without office or squad takes it up.
- Brewing now waits for food only while drink is above three a head, so the store stays over the safety reserve of two.
- Food had turned: 205 in store and rising, seven plots (135 tiles) planted.
- 0.46.1: the stair to the new level was dug and then smoothed back into a floor by the rule that finishes the hall around it; only floors and walls are smoothed now. The watchdog no longer calls the inside of a solid room unreachable: a marked tile beside another marked tile will be reached when that one is dug.

### Sixty-nine dwarves: more farms, and a level below (0.45.0)

- A wave of 21 migrants took the fort from 47 to 69 in a season. Food stayed near 100 (a meal and a half each) and drink fell to three a head: measured in play, new planters bring in about one plant a tile every twenty-five days, so the farm rule's three tiles for four dwarves only broke even. It is now **three tiles for every two dwarves**, with room for eight more plots beyond the shallow wing (198 tiles). Brewing now waits for food until drink is under two a head, not four.
- **New levels of homes.** All 69 beds were taken and the stone quarter has no sound rock left for bedrooms. When beds run short the overseer now cuts a stair into the bedroom hall and digs a level below: a hall forty long, then eighteen and twenty private bedrooms off it; up to three levels (114 more bedrooms). `rooms.lua` digs stairs first, one at a time from the top, so nothing is marked where no miner can stand. The board's expansion step scores it.

### Food for forty-seven (0.44.0)

- **The farms stopped planting at 90 plump helmets**, a limit set when the fort had seven dwarves. With 47 the store fell from 219 to about 100 in a season (two meals a head) while brewing went on eating the same plants. `fortress_food.py` and `food.lua` now keep three rules: the planting limit follows the dwarves (twelve plump helmets each); farm plots follow the dwarves (three tiles for every four; the rooms rule digs another three-by-seven plot beyond the shallow wing when there are fewer); and food comes before drink (below four meals a head nothing is brewed unless drink itself runs under four a head; the well gives water).
- The board's food step now asks for enough farm plots, and "the shallow fort put to new use" is scored: more farms.
- Deployed in the first days of year 257, so that year's report card will say the overseer was changed.

### Room for the dwarves who keep coming (0.43.0)

- **Bedrooms follow the dwarves.** With 46 dwarves the fort had 44 beds and no rule for more. Terraces of private bedrooms (a door, a bed, a cabinet and a chest each, a wall between) now go off the side streets of the stone quarter, one terrace at a time, whenever the dwarves outnumber the beds built and coming. A bedroom is dug only where rock still stands on both sides: the miners have followed ore through much of that ground, and a terrace with no sound ground left is skipped.
- **Beds were miscounted**: finished private bedrooms counted as no beds at all, so "beds for everyone" could never be met.
- **A furniture place where something else stands is no longer waited for.** Six dormitory beds were planned on the farm plot and two on a stockpile; those rooms could never be finished.
- **The quern** is built from a quern, which nothing made. The stoneworker now makes one when the farmers' room waits for it.
- **Miners without picks.** Two picks lay free for hours while two of three miners had none; the game never sent them. Each cycle the overseer now asks the game to look again at the equipment of any miner without a pick while a pick lies free (they fetched them within two minutes).

### After the first night alone (0.42.0)

- The far end of the workshop street met water, so the last four workshop rooms (ashery and dyer's, bowyer's and siege workshop, kiln and glass furnace, fishery and craftsdwarf's) and the fourth prospecting tunnel now go on a cross street off the great hall, between the bedrooms and the public rooms (the ground behind the shaft was tried first and lies under the old flooded shafts).
- Building jobs the game suspends are taken up again (DFHack's suspendmanager is switched on): a bed and a workshop had been left suspended.
- The watchdog no longer counts slow digging as a stall (a falling number of marked tiles is progress), reports its own failed check only when it fails twice running (once is the game saving at a season's turn), and closes that report when the check works again.
- Forgings already waiting in the forge count as made, so the iron kit is not made twice over.
- Year 255's report card: not passed (the overseer was changed, 0.37.0 to 0.41.0). No dwarf died of thirst or hunger. The squad of six wears full iron.

### Iron, gems, every workshop, and walls worth looking at (0.41.0)

- **The iron chain** (`fortress_metal.py`, `direct_jobs.lua`): logs are burnt to charcoal at a wood furnace; ore the miners found is smelted (one charcoal a boulder, iron ores first); the forge (built with the fort's anvil) makes, for every squad member, an iron battle axe, shield, helm, mail shirt, breastplate, greaves, gauntlets and high boots, cheapest pieces first, as bars allow. Jobs go straight into the furnaces and the forge with their exact ingredients. Once a full kit exists for every member, the squad is ordered into exactly that uniform. Rough gems are cut at the jeweller's.
- **Soon after survival** the stone quarter gets its workshop street: a wood furnace and smelter, then a forge and jeweller's, then a first prospecting tunnel, before the public rooms.
- **Prospecting** (`prospect.lua`): four tunnels run out from the great hall between the rooms, thirty tiles each way. Every ore or gem tile the dwarves can see in the quarter is marked for digging, so a vein is followed as it is uncovered. Hidden tiles are never read.
- **Every kind of workshop**: kitchen and butcher's, tannery and leatherworks, loom and clothier's, farmer's workshop and quern, ashery and dyer's, bowyer's and siege workshop, kiln and glass furnace, fishery and a second craftsdwarf's, two to a room along the street. The standing work orders already in the fort (meals, milling, tanning, weaving...) have somewhere to run.
- **Smoothing and engraving**: in every stone room, floors and the walls around them are smoothed, then the walls and the floor tiles against them engraved.
- The board scores the furnace, smelter, forge and jeweller, iron bars, the kit, the iron uniform, prospecting, every workshop, and the polish of the stone rooms.
- Not yet proven in play: the forge and smelter jobs are written to the game's records by hand; the first charcoal, bars and axe will show whether the ingredients are right.

### Claude writes the stories; the fort keeps a book (0.40.0)

- **Why.** Measured on Phantomstandard (44 model calls in 80 minutes): a season chapter or a year's chronicle took about 7 minutes on the CPU, stories were half of all model time, and every one of the 7 decision timeouts happened while a story was being written (a decision took 109 s during a story, 40 s otherwise). The chapters also drifted from the facts. Ollama now only plays; Claude writes.
- **The story queue** (`fortress_scribe.py`). With `"story_writer": "claude"` in `config.json` the overseer no longer writes stories itself. Each diary entry, dispatch, season chapter and year's chronicle becomes a request file in `<state folder>/story-queue/pending/` holding the brief and the facts (in plain words, with more of the diary and the lore than the local model could hold). The diary's place moves forward when the request is made, so entries keep the game's pace however long the writer takes. A finished story arrives as `story-queue/done/<id>.md` and is committed on the next cycle exactly where Ollama's stories went. A story over its word limit or a chapter without a title is sent back with the reason (twice at most, then trimmed at a sentence).
- **The writer** (`STORYTELLER.md`, `story_queue.py`). A scheduled Claude session runs every hour (the shortest interval the scheduler allows; 15 minutes was asked for): `python3 story_queue.py list`, and when anything waits, `show` and `put` for each story, diary pages first, chapters after, the year's chronicle last. `STORYTELLER.md` holds the standing rules (keep faith with the record; the voice; the form of each kind). When nothing is waiting the session stops at once.
- **Nothing waits silently.** A request not answered within `story_fallback_minutes` (90, so the hourly writer always gets the first chance) is written by Ollama on the background thread, as before. A request neither writer can fill is closed with a `story_abandoned` event. `heartbeat.json` carries `stories` (how many wait, the oldest in minutes).
- **Lore** (`fortress_lore.py`, a service before the season's priorities):
  - **Charter.** Each fortress draws one ambition from its own identity (The Deep Cellar, The Counting House, The Open Gate, The Ordered Hold, The Warm Hearth, The Mason's Pride). The planner and the season's priorities are told it. It is advice, not a rule: survival still comes first.
  - **Prophecy.** Once per fortress the overseer foretells how the fort will end and when (fixed choices). It is judged when the fort falls or outlives the year.
  - **Book of grudges.** One line per cause of collapse among the fallen fortresses, then the lessons with near-duplicates merged and counted. Told to the planner, the priorities and the stories.
  - **Followed dwarves.** Up to six living dwarves the stories return to: who leads, who commands the militia, who keeps the books, the eldest founder, the first child, the strongest character, the busiest. The dead stay followed.
  - **Council, plan and grade.** As each season begins one model call gives four officers a sentence or two each (they may disagree), the overseer's plan, and targets from fixed lists (drink and food per dwarf, no deaths, steps to finish). The season's priorities read the minutes. When the season ends the plan is graded A to F by rule from what was observed; `season-plans.jsonl` keeps every plan and grade, and the next council has to answer for the last grade. A failed council is tried once more that season and never blocks anything.
  - **A page from a dwarf** each season (one followed adult, in turn) and **an epitaph** for every death, both written through the queue.
  - **What the civilization remembers** (`legends_observe.lua`, once a game year): its name, rulers, settlements and wars. History the dwarves know, not hidden map data. **Engravings** (`art_observe.lua`, each season): artist, quality and what is shown, only on tiles the dwarves have uncovered.
- **The fort's book** (`fortress_book.py`, `<state folder>/book.html`, rebuilt every five minutes and linked from the blog's fort cards and the live page): charter and prophecy, milestones, the followed dwarves, council minutes with plans and grades, the memorial wall, families and who arrived when, the civilization's memory, engravings, the book of grudges.
- **Time-lapse.** The live page's Map tab has a Play button that steps through the season snapshots on the level being viewed.
- **What leaves this computer.** The facts for each story (names, events, stocks) are now read by Claude. Ollama's prompts stay local. Set `"story_writer": "ollama"` (or remove the key) to go back to fully local stories.
- **Not done.** Starting a new embark in the same world, or reclaiming a ruin, is still not automated. The engraving reader could not be checked against real engravings (the fort has none yet), and this civilization has no recorded wars. The charter does not change any rule.

### Rules for the rest of the road (0.39.0)

- **The stone quarter becomes a town.** Beyond the bedrooms the hall goes on (three wide), and public rooms open off it, each dug once the one before is: a hospital, a tavern with a great dining hall, a temple, stone workshops (a mason's and a mechanic's below the aquifer), a library, and offices for the bookkeeper and broker. Hospital, tavern, temple and library are real locations (quickfort's `location=` zones), so dwarves use them. Bedrooms now also get a cabinet and a chest.
- **Arms.** Every squad member without a uniform is told to carry a weapon of their choosing, a shield, body armour and a helm of any material; the game hands out what the fort owns or buys.
- **The board has a rule behind almost every check now.** Scored from the game: the layout plans, hospital, temple, tavern, library, offices, stone workshops, the great hall, arms, a threat outlasted, ten rooms added, a full year without help. Still without a rule, and shown as gaps: clothing, metalworking, guildhalls, books and scholars, memorials, a waterfall, a tested lockdown, and a new use for the shallow fort.
- Stock needs now come from what each planned room reports missing, by kind.
- Restarting: the overseer finishes its story before it exits, so a restart waits for "Stopped on request" (the stop file is re-made until then); starting early leaves two keepers fighting.

### The stone quarter (0.38.0)

- Once the quarry has reached stone and the wing's dormitory is dug, the fortress expands below the aquifer: a hall three tiles wide runs from the foot of the quarry shaft, then private bedrooms off both sides (a door, then a bed, a bedroom zone each), eight at a time, as long as there are fewer beds than dwarves plus four. Same rules as every room: dug blind, left alone if water is seen, furnished from the stock table.
- The progress board scores it: stone found (step 8), the broad hall (step 10), private bedrooms (step 13).
- Fix: the "Inside" burrow for the civilian alert was never created (the blueprint needed `create=true`).
- This change was deployed in the first days of year 255, so by its own rule that year's report card will say the overseer was changed; year 256 is the first clean candidate.

### A fortress that grows, shuts its door, and is put to the test (0.37.0)

- **Rooms as data** (`rooms.lua`, `fortress_rooms.py`, after df-ai): behind the core's stair a wing is laid out, two corridors with rooms between them. Each room is a record (ground to dig, zones, a stockpile, furniture), added when a rule says the fort needs it: a hatch over the entrance, a second dormitory (14 beds) when there are more than eight dwarves, a food store, a dining hall from ten dwarves, a barracks once there is a squad, a burial hall with eight coffins from fifteen, a third dormitory past twenty-two. One room is dug at a time; a room whose ground is seen to be wet is left alone. Furniture is placed as plans and the stock table makes what the rooms wait for (beds, tables, chairs, coffins, the hatch).
- **Lockdown**: when hostile creatures are seen, the civilian alert calls everyone into the "Inside" burrow; the hatch is locked once nobody is left above ground or the enemy is within twelve tiles, and unlocked when the threat is gone. While it is locked the squad is not sent out; enemies that got inside are still hunted.
- **Training**: once the barracks is dug the squad is given the room and trains in turns ("Staggered training"), so most members keep working. Armour and weapons are still a gap.
- **A standing link to the game** (`bridge.lua`, `"bridge": true` in config.json): a script inside the game runs each request once and writes the answer, instead of a helper program being started for every command. A request waits through the game's autosave freeze (up to 90 seconds) and is withdrawn untouched if never taken. If the link is not there the old way is used and the link is reinstalled.
- **The acceptance test** (`fortress_acceptance.py`): every game year gets a report card on the blog. A year passes when the overseer's code did not change, nobody died of thirst or hunger, and the watchdog has no open stall at the end.
- The blog again includes the live pages and fortress comparison built alongside (fortress_live, fortress_blog_extras); the progress board now counts the hatch, alarm, food store, burial hall, barracks and dining hall.
- Not built: carrying on with a new embark after a fortress falls. Driving the title and embark screens needs the game at the title screen to calibrate, which would mean stopping the fortress under test.

### Defence, an honest progress board, and quieter warnings (0.36.0)

- **Defence as fixed rules** (`defence.lua`, `defence_step`): once the fort has ten dwarves, a militia commander is appointed and leads one squad of about a fifth of the adults (never an office holder or a miner; best fighters first). When hostile creatures are seen on the map (invaders, great beasts, the undead; only ones the dwarves can see), the squad is ordered to kill them, and the order is withdrawn when they are gone. Checked daily, every 100 ticks under threat. No armour, barracks or training rules yet.
- **The road to a civilization** (`fortress_plan.py`): the 22 steps are now scored from the facts the rules record, each with visible checks. A step is done, under way, not started, or "not built yet" (the overseer has no rule for it: an honest gap). The blog's "Right now" card shows the board, the season, the current goal, the squad and the watchdog's state. The old phase evaluator stays only for the cautious mode.
- **Fixes from the first check-in:** an abandoned quarry shaft had carved a stair into a corner of the manager's office, so the office read as "not dug" (it now counts any walkable dry tile, and shafts never start in the office or its doorway); the watchdog's story timer survived restarts and raised a false alarm (it now lives only in the running overseer); stock stalls are only reported when the whole workshop made nothing for two days; wagon access is read from DFHack's own check (wagons can reach the depot; the game's stored flag was stale).

### The first trade (0.35.0)

- The first dwarven caravan reached the depot while the watchdog was being set up: our goods were not being carried over (`dfhack.items.canTrade` is false for goods not yet at a depot) and the broker never came (the "trader requested" flag alone made no job in v50). Fixed: goods are marked directly; the depot gets its trading job and "anyone can trade".
- The trade screen driver works: it opens the depot's trade screen, chooses goods, presses Trade, answers DFHack's "are you sure?" and checks whether our goods left. Refused ("I can't fathom you ending up with the items you desire"), it asks for a little less (the least wanted item first) and tries again, up to six offers. The first trade: 28 wooden crafts for five barrels of drink, milk, stone blocks, nickel bars and a training axe; the fort's drink went from 43 to 118.
- A DFHack question left open is cancelled when the screen closes, and by the pause watcher if anything else leaves one.
- Claude now checks on the harness itself every 30-60 minutes (scheduled check-ins): it reads `heartbeat.json` and `stalls.jsonl`, fixes what is stuck and redeploys.

### A watchdog: nothing gets stuck silently (0.34.0)

- `fortress_watchdog.py` runs last in every cycle and looks at progress, not failure:
  - **Rule services** (well, core, quarry, trade): each has a progress signal (status and plan). No change for 3 game days (5 for the quarry) while unfinished is a stall. Known reasons the overseer has already given (e.g. "a mechanism needs hard stone") are named in the report.
  - **The game clock**: frozen for five real minutes is a stall; the watchdog asks the game to resume (unless the overseer itself holds the pause).
  - **Digging** (`dig_watch.lua`): reachable tiles marked for digging with nobody digging for a day get more miners. Tiles no dwarf can walk next to (left behind by an abandoned shaft, say) are cleared after a day, and named in the report.
  - **The overseer itself**: a service failing five cycles in a row, or a story still writing after 40 minutes.
- The quarry also refuses a start tile with a workshop or furniture on it (the sixth shaft was put under one, so its stair could never be dug), and gives up at once on a shaft whose top tile is built over.
- Each cycle the watchdog also writes `heartbeat.json` in the state folder (time, version, game date, citizens, drink, the main statuses, the current goal, open stalls). Claude's scheduled check-ins read it and `stalls.jsonl`; a stale heartbeat means the overseer itself has stopped.
- Every stall is printed, recorded as an event, written to `stalls.jsonl` and shown on the blog as a Watchdog card. A stall that is still there a week later is reported again; it never goes quiet.

### A quarry that never waits silently (0.33.1)

- The fifth shaft sat for game days at "digging": its next level was already open floor (the well's exploration tunnel), where no stair can be carved, and the game had quietly cancelled the designation. Nothing noticed.
- Now a shaft that meets open ground is given up at once, and any shaft with no progress for four game days is given up too; each time a lesson is recorded and a new shaft starts elsewhere.
- A new shaft is only started above ground the dwarves have seen to be solid and dry: no open space, tunnel or water seen in the column below it (or water nearby). Hidden ground still counts as unknown, never as known.
- Up to five shaft attempts (each may add a side stair) before stone has to come by trade.

### Plain words in the stories (0.33.0)

- `fortress_readable.py`: the game's internal names (TRAPPARTS, PLANT_GROWTH, ConstructThrone, wood_block, MANAGER...) are turned into the words a reader would use (a mechanism, fruit and leaves, making a chair, wooden blocks, manager) in every story prompt. Unknown codes are spelled out too (SOME_CODE becomes "some code", ConstructWeaponRack "making weapon rack").
- The storyteller's rules say so as well; a diary entry that still uses a code name is rewritten once, and anything left in a finished story is replaced. The blog shows older entries and chapters with plain words, and drops a "Title:" prefix from headings.

### A chapter every season (0.32.0)

- The story now reaches the blog four times a year: as spring, summer and autumn end, a short chapter of that season (200-450 words, never over 500) is written from that season's events, diary and stocks; at the new year comes the long chronicle of the whole year (500-1000 words), which also tells the winter.
- On the blog, chapters sit on the game clock among the diary entries and day checks; the year's chronicle follows its seasons.

### Lessons applied, and what df-ai taught us (0.31.0)

- **Cleanup.** The menu-driving code, the old model-driven military services (barracks, militia, commander, iron kit, uniforms, training), the rehearsal and fixture scripts and their tests are moved to `retired/` (kept for reference, not loaded or tested). Defence will return as fixed rules. The capability list the model sees now describes what actually runs.
- **One skeleton for rule services** (`fortress_rules.py`): `idle` (dry run or stop requested), `game_now`, `due` (paced checks that survive a reloaded save) and `stuck_for` (deadlines).
- **In-game pause watcher** (`pause_watch.lua`, DFHack `repeat` every 10 frames, so it runs while paused): big announcement popups are turned off (their words still reach the stories), and a pause with no allowed reason is undone after 10 seconds: a popup acknowledged, a stray panel closed, time resumed. The trade screen is the one allowed pause, up to 90 seconds. Every pause it ends is reported by the play monitor. The overseer's own deliberate pauses are respected.
- **Stock table** (`fortress_stocks.py`, after df-ai): each stock has a need, an amount per dwarf, a condition and a priority; below its need it is refilled to 150% by direct workshop jobs (buckets, mechanisms, barrels, blocks, beds, doors, tables, chairs, bins, chests, cabinets, crafts). Jobs that wait two days without a new item are reported as stalled. No logs to spare means no wooden jobs. The old work-order furniture loop is retired in continuous play.
- **Trade rules** (`trade_screen.lua`, after df-ai): merchants' ethics are respected (nothing wooden to elves), whole bins go to the depot, the want-list puts mechanisms and stone first, then drink, anvils, metal, picks and axes, food and seeds; the fort asks only for what its offer covers with a 15% margin. When the merchants, the broker and our goods are all at the depot, the overseer opens the depot's trade screen, selects, presses Trade and closes it. v50's buttons are mouse-only, so they are found by their words on screen; every screen is logged in `trade-screens.jsonl` so the first caravan also calibrates the driver.
- **Priority ladder** (`fortress_priorities.py`): water, stone and beds are pinned first; once a season the model orders the rest (office, farm, depot, trade goods, storage) and sets stock levels per category from fixed choices. The current goal's stocks are raised by half. A bad answer keeps the last plan.

### Trade, part one: depot, crafts and caravans (0.30.0)

- `trade.lua` / `trade_step`: once the core is dug, a trade depot is placed on dry, open, revealed surface ground 5-10 tiles from the wagon, clear of the core stair. The game reports whether wagons can reach it.
- A craftsdwarf's workshop joins the core once the depot is placed, and wooden crafts are made by direct jobs (logs are plentiful) until the fort owns fifteen trade goods.
- When a caravan is approaching or at the depot, the trader is requested (the broker is called) and up to twenty crafts are carried to the depot with DFHack's `markForTrade`. Arrivals are announced and checked every 200 ticks while a caravan is here.
- Still to come: driving the trade screen itself (short trade-screen pauses are allowed). DF's trade buttons are mouse-only, so the driver will be fitted once the first caravan is actually at the depot.

### A whole floor sealed at once, and never dug without the material (0.29.0)

- The shaft digs no new level until there is building material within reach for a whole floor of walls (eight): blocks, logs, boulders or bars, any material. Until then it reports `waiting_material`, and the carpenter gets more wooden blocks queued.
- `seal_watch.lua` now seals an aquifer level a whole floor at a time: it digs every wet ring tile of the level together (only once material for all of them is in hand), and every 30 ticks places a wall, with an explicit nearby item, on each ring tile the moment it is dug. Blocks and logs are used first, metal bars last.
- A ring already being sealed is kept when the overseer checks it again, so a started floor is never forgotten.

### Sealing that keeps pace with the water (0.28.0)

- The quarry's sealing now runs inside the game: `seal_watch.lua` is installed as a DFHack script and run every 30 ticks with DFHack's `repeat`, independent of the overseer's own (sometimes minutes-long) cycle.
- (Superseded in 0.29.0.) It sealed one ring tile at a time.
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

## Grave moments

`fortress_grave.py` names the moments that deserve weight (a titan or great beast, a forgotten beast, a siege or ambush, werebeasts, the dead walking, snatchers, a body drained of blood, a dark mood), groups their beats into moments, and asks the scribe for a story of their own, kind `tidings` (120 to 300 words, a title line), from `fortress_lore.step`. The live-page syncer runs `beasts_observe.lua` (read only) every five minutes and keeps `<fort>/beasts.json`: each announced or seen great beast, whether it is in sight, unseen or slain. Fair play: out of sight is "not seen since", and no story, page or published file names a killer for a death by drained blood (`fortress_grave.fair`). The blog shows tidings with a dark red header, a "Grave moments" filter, and a "Shadows over the hold" panel of open questions under the fortress card; the live history marks grave events.

## The hold's panels

Under the fortress card on the blog, `fortress_hold.py` draws three rows for the standing fort. **Hopes of the hold** shows the charter, the council's plan and voices, the last reckoning and the prophecy. **The heart of the hold** shows mood bands, the trend, what weighs on the dwarves and what lifts them, from `moods.jsonl`. **Shadows over the hold** comes from `fortress_grave`. Next comes **Dwarves to watch**: the five most interesting dwarves of the last game year, at most two of them dead. Each links to `live-history.html#cast-ID`, and a small script links to the stories on the page that name them. The last row is **Pride of the hold**, **The book of grudges** (never a name for drained blood) and **Lately in the hold**.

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
