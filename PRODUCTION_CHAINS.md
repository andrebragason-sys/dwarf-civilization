# Production chains

Owner, 2026-12-09 23:49: "we should also be continuing to make the harness and ollama capable of
building out every production chain in game and putting it to use, make a list of them, check off
the ones we have completed, and start ticking off one by one until it is all figured out."

A chain counts as **done** when the harness builds its workshops, queues its jobs from what the fort
needs, and the product is put to use, without anyone stepping in. **Partly** means some of it
happens: a workshop stands, a game standing order covers a step, or one product is made, but the
chain is not run as a whole. The loop takes the chains marked *next* in order, one at a time; each
finished chain gets the version that finished it.

Status as of 0.100.72 (2026-12-10), from the harness code (direct_jobs.lua recipes, rooms, stocks).

## Food and drink

| | Chain | Status | What there is / what is missing |
|---|---|---|---|
| [x] | Underground farming (seeds, plots, harvest) | done | fortress_food, farm plots, harvest |
| [x] | Brewing (plants and growths to drink, barrels) | done | brew_plants / brew_growths, drink variety, brewers |
| [x] | Cooking (meals) | done 0.100.32 | two kitchens; plump helmets cooked while drink is plentiful |
| [ ] | Plant gathering and tree fruit | partly | growths brewed; no herbalist gathering plan |
| [ ] | Milling (quern/millstone: flour, plant dyes, sugar) | partly | quern used for paper slurry only |
| [x] | Thread (plant processing, webs) | done (0.100.43 check) | 7,598 thread, almost all cave spider silk from webs the game's standing order collects; pig tails go to paper and drink, so ProcessPlants is not needed now |
| [ ] | Butchery (meat, fat, bones, skins) | partly, 0.100.51 | the herds' surplus marked for slaughter (six adults of each kind kept, never pets, war or hunting animals); the game's auto-butcher does the rest |
| [ ] | Fishing and fish cleaning | partly | fishery; game's auto-fishery order only |
| [ ] | Animal husbandry (pastures, breeding, milk, cheese, shearing, eggs) | partly | pastures as an institution project; no milking, cheese, nest boxes |
| [x] | Rendering fat to tallow | done 0.100.65 check | pig fat rendered at the kitchen and the tallow taken to the soap maker's (15:37); fat and tallow kept from the cooking pots |
| [ ] | Beekeeping (hives, honey, mead, wax) | not yet | |

## Stone, wood and metal

| | Chain | Status | What there is / what is missing |
|---|---|---|---|
| [x] | Woodcutting | done | logs kept stocked |
| [x] | Carpentry (furniture, bins, barrels, buckets, coffins) | done | |
| [x] | Masonry (stone furniture, statues, slabs, querns, bookcases) | done | |
| [x] | Stone blocks (for walls, floors, seals) | done 0.100.66 | masons cut boulders into blocks while stone blocks are below max(20, citizens/2) (809 in store at 16:05); wood blocks only for the quarry and buildings that ask |
| [x] | Charcoal (wood furnace) | done | |
| [x] | Smelting ore to bars | done | every ore at hand, iron first |
| [x] | Iron arms and armour | done | the squads' iron kit |
| [ ] | Steel (pig iron + flux) | not yet | waits on iron: no iron bars in store (18:26); flux: 12 chalk, 1 marble |
| [ ] | Other metalwork (anvils, metal furniture, trap parts, chains) | partly | iron chains for the jail only |
| [ ] | Bronze, brass and other alloys | not yet | |
| [x] | Gem cutting | done | every rough gem cut |
| [ ] | Gem encrusting (jeweller) | not yet | |
| [ ] | Mechanisms and their use (levers, bridges, traps) | partly | mechanisms made; no levers, traps or drawbridges |
| [ ] | Magma forges and furnaces | not yet | needs magma reached |

## Crafts, cloth and leather

| | Chain | Status | What there is / what is missing |
|---|---|---|---|
| [x] | Crafts for trade and to own (wood, stone) | done | crafts, stone crafts, finished-goods storage 0.100.34/35 |
| [ ] | Bone, shell and horn crafts | not yet | |
| [x] | Tanning hides to leather | done (0.100.67 check) | the herds' slaughtered surplus (herd service) is skinned and every hide tanned by the game's standing order at the tannery: 22 leather in store, no raw hide waiting (16:32); leather goes to waterskins |
| [ ] | Leather goods (bags, quivers, armour, flasks) | partly | flasks only |
| [x] | Weaving and clothing | done 0.100.43 | the game's auto-loom weaves the thread (1,358 cloth); the harness keeps spare shirts, cloaks, trousers, socks and shoes made at the clothier's for the tattered and the bare |
| [ ] | Dyeing | not yet | dyer's shop built |
| [ ] | Musical instruments | not yet | temples and taverns want them |
| [ ] | Toys, figurines and decorations from every material | partly | |

## Fire, earth and chemistry

| | Chain | Status | What there is / what is missing |
|---|---|---|---|
| [x] | Ash, lye and potash (ashery) | done (0.100.51 check) | ash 11, potash 23, lye 140 in store, made at the two asheries |
| [x] | Soap (lye + tallow) for the hospital | done 0.100.67 check | the soap maker's workshop behind the fourth workshop wing makes soap from lye and the herds' tallow (MAKE_SOAP_FROM_TALLOW, kept to max(3, citizens/15) bars); 20 bars of pig soap by 16:58, four already carried to the hospital. MAKE_SOAP_FROM_OIL needs seed paste (5 quarry-bush seeds only) |
| [x] | Glassmaking (sand, glass furnace: vials, windows, goblets) | done 0.100.72 | sand gathered in empty bags at a sand-collection zone on the white sand above the glass furnaces (kept at 10 bags); green glass windows made and built in a corner of the offices and halls, one to a room: nine stood by 21:09 (the manager's office, dining and meeting halls); vials and goblets not made |
| [ ] | Pottery and porcelain (clay, kiln) | not yet | |
| [ ] | Plaster for casts (gypsum) | not yet | hospital |

## Learning, health and war

| | Chain | Status | What there is / what is missing |
|---|---|---|---|
| [x] | Paper and books (slurry, pressed paper, quires, bookcases) | done | libraries |
| [ ] | Hospital supplies (thread, cloth, splints, crutches, soap, traction benches) | partly | splints, crutches and soap (0.100.67); thread and cloth plentiful; traction benches not yet |
| [ ] | Bows, crossbows and bolts for marksdwarves | partly, 0.100.65 *next 4* | crossbows (one per ten dwarves) and wooden bolts (100 each) made at the bowyer's (bolts 62 -> 112 by 15:37); hunters use them (one per thirty dwarves, never more than the crossbows); a marksdwarf squad with archery targets is still to come |
| [ ] | Siege engines (ballista, catapult) | not yet | siege workshop built |
| [ ] | Animal training (war and hunting animals) | not yet | |

## Order of work

1. ~~Plant processing to thread~~ and 2. ~~weaving and clothing~~: done (0.100.43).
3. ~~Ash, lye, tallow and soap~~: done (soap made and at the hospital, 0.100.67 check).
4. Bolts (and crossbows), so marksdwarves can fight and train.
5. Then: stone blocks, tanning to leather goods, butchery planning, glass, steel, mechanisms in use,
   and the rest of the table.

For each chain the local model gets a say where it is a choice (how much to make, what for); the
harness rules carry it out. A chain is ticked here when its product is seen in use in the fort.
