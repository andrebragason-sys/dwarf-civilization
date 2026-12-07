"""Plain words for the stories: the game's internal names are for code, not readers.

The overseer's records use Dwarf Fortress's own codes (TRAPPARTS, PLANT_GROWTH,
ConstructThrone, wood_block...). Before any story prompt they are turned into
the words a reader would use (a mechanism, fruit and leaves, making a chair,
wooden blocks), and anything that still slips into a finished story is
replaced the same way.
"""
import re

WORDS = {
    # Items.
    'TRAPPARTS': 'mechanism', 'BLOCKS': 'blocks', 'CHAIN': 'rope', 'BUCKET': 'bucket', 'DRINK': 'drink',
    'PLANT_GROWTH': 'fruit and leaves', 'PLANT': 'plants', 'BOULDER': 'boulders', 'BAR': 'metal bars',
    'WOOD': 'logs', 'SKIN_TANNED': 'leather', 'BOX': 'chest', 'BIN': 'bin', 'BARREL': 'barrel', 'BED': 'bed',
    'TABLE': 'table', 'CHAIR': 'chair', 'DOOR': 'door', 'CABINET': 'cabinet', 'SEEDS': 'seeds',
    'FOOD': 'prepared meals', 'MEAT': 'meat', 'FISH': 'fish', 'CLOTH': 'cloth', 'THREAD': 'thread',
    'ANVIL': 'anvil', 'WEAPON': 'weapon', 'TOOL': 'tool', 'CRAFTS': 'crafts', 'FIGURINE': 'figurine',
    'AMULET': 'amulet', 'GOBLET': 'goblet', 'TOY': 'toy', 'INSTRUMENT': 'instrument', 'COIN': 'coins',
    'ROUGH': 'rough gems', 'SMALLGEM': 'cut gems', 'POWDER_MISC': 'powder', 'LIQUID_MISC': 'liquid',
    # Jobs.
    'ConstructThrone': 'making a chair', 'ConstructTable': 'making a table', 'ConstructBed': 'making a bed',
    'ConstructDoor': 'making a door', 'ConstructBlocks': 'making blocks', 'ConstructMechanisms': 'making mechanisms',
    'ConstructBin': 'making a bin', 'ConstructChest': 'making a chest', 'ConstructCabinet': 'making a cabinet',
    'MakeBucket': 'making a bucket', 'MakeBarrel': 'making a barrel', 'MakeChain': 'making rope',
    'MakeCrafts': 'making crafts', 'CustomReaction': 'workshop task', 'TradeAtDepot': 'trading at the depot',
    'BringItemToDepot': 'carrying goods to the depot', 'DigChannel': 'digging a channel',
    'CarveUpDownStaircase': 'carving a staircase',
    'BREW_DRINK_FROM_PLANT': 'brewing drink from plants',
    'BREW_DRINK_FROM_PLANT_GROWTH': 'brewing drink from fruit and leaves',
    # The overseer's own names for things.
    'wood_block': 'wooden blocks', 'brew_plants': 'brewing from plants', 'brew_growths': 'brewing from fruit',
    'hard_boulders': 'hard stone boulders', 'empty_barrels': 'empty barrels', 'quarry_shaft': 'the quarry shaft',
    'needs_drain': 'water to drain', 'waiting_material': 'waiting for building material',
    'MANAGER': 'manager', 'BROKER': 'broker', 'BOOKKEEPER': 'bookkeeper',
    'CHIEF_MEDICAL_DWARF': 'chief medical dwarf', 'EXPEDITION_LEADER': 'expedition leader',
}
# Whole tokens only, longest first so PLANT_GROWTH wins over PLANT.
PATTERN = re.compile(r"(?<!\w)(" + '|'.join(sorted(map(re.escape, WORDS), key=len, reverse=True)) + r")(?!\w)")
# Codes not in the table: SHOUTED_SNAKE words and Construct/Make job names.
CODE = re.compile(r"(?<!\w)([A-Z]{2,}(?:_[A-Z]+)+|[A-Z]{5,}|(?:Construct|Make|Dig|Carve)[A-Z][A-Za-z]+)(?!\w)")
KEEP = {'I', 'OK'}


def _generic(match):
    word = match.group(1)
    if word in KEEP:
        return word
    if '_' in word or word.isupper():
        return word.replace('_', ' ').lower()
    # ConstructWoodenThing -> making wooden thing
    parts = re.findall(r'[A-Z][a-z]+', word)
    verb = {'Construct': 'making', 'Make': 'making', 'Dig': 'digging', 'Carve': 'carving'}.get(parts[0], parts[0].lower())
    return ' '.join([verb] + [p.lower() for p in parts[1:]])


def plain(text):
    """Replace the game's codes in a piece of text with plain words."""
    if not isinstance(text, str):
        return text
    text = PATTERN.sub(lambda m: WORDS[m.group(1)], text)
    return CODE.sub(_generic, text)


def readable(value):
    """A story payload with codes turned into plain words. Field names stay as
    they are (the prompts refer to them), except item codes used as keys."""
    if isinstance(value, dict):
        return {(plain(k) if isinstance(k, str) and (k in WORDS or CODE.fullmatch(k)) else k): readable(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [readable(v) for v in value]
    return plain(value)


def codes_in(text):
    """Codes still in a finished story (for the rewrite request)."""
    return sorted({m.group(1) for m in PATTERN.finditer(text)} |
                  {m.group(1) for m in CODE.finditer(text) if m.group(1) not in KEEP})
