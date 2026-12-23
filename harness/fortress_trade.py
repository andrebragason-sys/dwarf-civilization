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
LIAISON_PAGES = 25       # pages of one talk followed in a row
LIAISON_EVERY = 20       # real seconds: the clock stands still while the meeting is open


RAISED = {}   # What the fort lacks most and has put first on the list (fortress_bottleneck, 0.100.393).


def targets(citizens):
    """{kind: {want, score}}: how many the fort should hold, and how much it wants them (best first)."""
    heads = max(citizens or 0, 20)
    return dict({
        'steel': {'want': 40, 'score': 98}, 'flux': {'want': 80, 'score': 96}, 'yarn': {'want': 20, 'score': 94},
        'silk': {'want': 10, 'score': 101},    # 0.100.479: above all else: two lives lost for one cloth each
        #      # 0.100.456: for strange moods; Goden Desisuzol went mad for one silk cloth, and the fort had none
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


def barony(controller, snapshot, result):
    """0.100.433: the council's answer to the liaison who would raise the fort to a barony: {'answer': ...}, {'heir': hf} or None."""
    from fortress_workaround import choose
    citizens = snapshot.get('citizens') or 0
    if result.get('question') == 'barony':
        way, why = choose(controller, 'barony', 'fort', [
            ('accept', None, 0, 'accept: the fort becomes a barony of the realm; one dwarf becomes its baron, wants fine rooms and may forbid or demand goods'),
            ('decline', None, 0, 'decline: nothing changes, and the realm may ask again another year')],
            {'citizens': citizens, 'the_goal': 'a thriving civilization of dwarves, known in the realm'})
        controller.loop.event('barony_answered', answer=way, why=why)
        return {'answer': way}
    heirs = result.get('heirs')
    if result.get('raising') and isinstance(heirs, list) and heirs:
        heirs = sorted(heirs, key=lambda x: (not x.get('no_demands'), bool(x.get('soldier'))))[:6]
        way, why = choose(controller, 'baron', 'fort', [
            (str(x['hf']), None, 0, '%s; best at %s%s%s%s' % (x['name'], x.get('best'), ', then ' + x['second'] if x.get('second') else '',
                                                              '; a soldier' if x.get('soldier') else '',
                                                              '; will demand nothing' if x.get('no_demands') else '; will demand goods')) for x in heirs],
            {'what': 'a baron works no more: raise one the workshops can spare, who demands nothing', 'citizens': citizens})
        name = next(x['name'] for x in heirs if str(x['hf']) == way)
        controller.loop.event('baron_chosen', name=name, hf=int(way), why=why, among=[x['name'] for x in heirs])
        return {'heir': int(way), 'name': name}
    return None


def unfit_for_rank(skills):
    """Units never to be raised: whoever the hold suspects of anything (the Lua leaves out officers and the good cook)."""
    out = [x.get('id') for x in (skills.get('justice') or {}).get('suspects') or []]
    out += [int(k) for k in ((skills.get('justice') or {}).get('noted') or {}) if str(k).isdigit()]
    return [x for x in out if x is not None]


def liaison_look(controller, snapshot, **more):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'targets': targets(snapshot.get('citizens')), 'act': True,
               'avoid': unfit_for_rank(controller.a.get('skills') or {}), **more}
    output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + LIAISON)
    return json.JSONDecoder().raw_decode(output.split('LIAISON_RESULT:', 1)[1].lstrip())[0]


def liaison_step(controller, snapshot, sleep=time.sleep):
    """Receive the outpost liaison and answer him (0.100.402): the DIPLOMACY button is pressed as soon as he and the leader stand
    together, and the talk is followed page by page to its end, for the game stands still while it is open."""
    memory = controller.a.setdefault('skills', {}).setdefault('trade', {})
    if idle(controller) or time.time() - (memory.get('liaison_looked') or 0) < LIAISON_EVERY:
        return None
    memory['liaison_looked'] = time.time()
    asked, met, baron = {}, False, None
    try:
        for page in range(LIAISON_PAGES):
            result = liaison_look(controller, snapshot)
            if result.get('answered'):
                met = True
                controller.loop.event('diplomat_received', open=result.get('open'))
            elif not result.get('open'):
                break
            else:
                met = True
                directory = getattr(controller.loop, 'directory', None)
                if directory:   # Every page seen, so a page the driver does not know can be learned from.
                    with open(directory / 'liaison.jsonl', 'a', encoding='utf-8') as handle:
                        handle.write(json.dumps(dict(result, year=snapshot['year'], tick=snapshot['tick'])) + '\n')
                if result.get('asked'):
                    asked.update(result['asked'])
                    controller.loop.event('liaison_asked', asked=result['asked'], lacking=result.get('lacking'))
                told = barony(controller, snapshot, result)
                if told:
                    done = liaison_look(controller, snapshot, **{k: v for k, v in told.items() if k != 'name'})
                    if done.get('raised'):
                        baron = told['name']
                    if done.get('raised') or done.get('answer'):
                        sleep(1)
                        continue
                if not result.get('clicked'):
                    break
            sleep(1)
    except Exception as exc:
        controller.loop.event('liaison_failed', error=str(exc)[:300])
        return None
    if not met:
        return None
    if baron:
        return 'Trade: the liaison raised the fort to a barony, and the council named %s baron.' % baron.split(',')[0]
    if asked:
        return 'Trade: the liaison was received and asked to bring %s next year.' % ', '.join(sorted(asked))
    return 'Trade: the liaison was received by the leader.'

