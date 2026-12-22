"""Smart trading (0.100.369; owner 2026-12-22 10:09: "make the trading smart, make sure trading works, make sure we are
exporting something light and valuable").

What the records of 20 visits showed: in 283 the fort could offer 334,945 and bought 1,317 worth, mostly cave fish and beer
with 4,500 drinks in store; 955 cut gems worth 161,000 and nearly weightless never went to the depot; in five visits the
merchant turned the first offer down and every try after it found no Trade question, because the game then waits on a
counter-offer the driver did not know; and nobody ever told the outpost liaison what the fort needs.

Now:
  * buying follows what the fort lacks (TARGETS, counted by lua/trade_needs.lua), each kind only up to its target;
  * selling goes by worth for weight, cut gems first (KEEP_GEMS stay for encrusting and moods), never our bins;
  * a rich fort offers well over the asking price, so the first offer is taken and the merchants think well of us;
  * a counter-offer or a spoken reply on the trade screen is seen, answered and written down;
  * the liaison is asked for the kinds the fort lacks (lua/liaison.lua), dearest need first, for next year's caravan.
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import idle

NEEDS = (ROOT / 'lua' / 'trade_needs.lua').read_text(encoding='utf-8')
LIAISON = NEEDS + '\n' + (ROOT / 'lua' / 'liaison.lua').read_text(encoding='utf-8')
KEEP_GEMS = 200
LIAISON_EVERY = 20       # real seconds: the clock stands still while the meeting is open


RAISED = {}   # What the fort lacks most and has put first on the list (fortress_bottleneck, 0.100.393).


def targets(citizens):
    """{kind: {want, score}}: how many the fort should hold, and how much it wants them (best first)."""
    heads = max(citizens or 0, 20)
    return dict({
        'steel': {'want': 40, 'score': 98}, 'flux': {'want': 80, 'score': 96}, 'yarn': {'want': 20, 'score': 94},
        'wool_animal': {'want': 6, 'score': 92}, 'sand': {'want': 25, 'score': 90}, 'gypsum': {'want': 15, 'score': 88},
        'clay': {'want': 25, 'score': 86}, 'iron': {'want': 60, 'score': 84}, 'steel_arms': {'want': 40, 'score': 82},
        'mechanism': {'want': 10, 'score': 78}, 'drink': {'want': 10 * heads, 'score': 76, 'urgent': 3 * heads},
        'food': {'want': 8 * heads, 'score': 74, 'urgent': 3 * heads},
        'anvil': {'want': 3, 'score': 70}, 'pick': {'want': 6, 'score': 68}, 'leather': {'want': 40, 'score': 50},
        'metal': {'want': 40, 'score': 48}, 'seeds': {'want': 100, 'score': 46}, 'stone': {'want': 40, 'score': 44}}, **RAISED)


def margin(stance, available, asked):
    """Offer over ask. The council's stance is the least; a fort that can offer ten times the asking price gives double."""
    base = {'generous': 1.3, 'fair': 1.15, 'hard': 1.08}.get(stance, 1.15)
    if not asked or not available:
        return base
    ratio = available / asked
    return max(base, 2.0 if ratio >= 10 else 1.5 if ratio >= 4 else base)


def liaison_step(controller, snapshot):
    """Answer the outpost liaison. The game stands still while the meeting is open, so this goes by real time."""
    memory = controller.a.setdefault('skills', {}).setdefault('trade', {})
    if idle(controller) or time.time() - (memory.get('liaison_looked') or 0) < LIAISON_EVERY:
        return None
    memory['liaison_looked'] = time.time()
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'targets': targets(snapshot.get('citizens')), 'act': True}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + LIAISON)
        result = json.JSONDecoder().raw_decode(output.split('LIAISON_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('liaison_failed', error=str(exc)[:300])
        return None
    if not result.get('open'):
        return None
    directory = getattr(controller.loop, 'directory', None)
    if directory:   # Every page seen, so a page the driver does not know can be learned from.
        with open(directory / 'liaison.jsonl', 'a', encoding='utf-8') as handle:
            handle.write(json.dumps(dict(result, year=snapshot['year'], tick=snapshot['tick'])) + '\n')
    if result.get('asked'):
        controller.loop.event('liaison_asked', asked=result['asked'], lacking=result.get('lacking'))
        return 'Trade: the liaison was asked to bring %s next year.' % ', '.join(sorted(result['asked']))
    return None
