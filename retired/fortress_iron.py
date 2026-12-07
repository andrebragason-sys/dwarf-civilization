"""Bounded exact-material kit orders; stock is not proof of equipping."""
import json

from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_administrators import pause_code
from fortress_military import run as military_run
from iron_equipment import choices, fixed_order


def code(snapshot, slot=None, *, signature=None, military_signature=None, allow_changes=False):
    p = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': 'inspect_return'}
    source = (ROOT / 'iron_equipment_observe.lua').read_text(encoding='utf-8')
    prefix = 'local p=require("json").decode(' + lua_string(json.dumps(p)) + ');\n'
    if slot is None:
        return prefix + 'local o=(function()\n' + source + '\nend)();\nprint("IRON_RESULT:"..require("json").encode(o))'
    if (allow_changes is not True or not isinstance(signature, str) or not signature
            or not isinstance(military_signature, str) or not military_signature):
        raise ValueError('Iron production requires explicit execution gate and fresh evidence')
    order = fixed_order(slot)
    military_source = (ROOT / 'military_action.lua').read_text(encoding='utf-8')
    return prefix + 'local o=(function()\n' + source + '\nend)();\n' + 'local army=(function()\n' + military_source + '\nend)();\n' + '''
local json=require('json')
local function emit(status,reason) print('IRON_RESULT:'..json.encode({status=status,reason=reason})) end
''' + 'local expected=' + lua_string(signature) + ';\nlocal expected_army=' + lua_string(military_signature) + ';\nlocal order=json.decode(' + lua_string(json.dumps(order)) + ''');
if not df.global.pause_state or o.signature~=expected or army.signature~=expected_army then emit('blocked','State changed');return end
if not o.supported or not o.manager_present or not o.forge_ready or o.inventory_ambiguous
 or o.iron_bars<3 or o.fuel<2 or o.drink<math.max(30,o.citizens*10) then
 emit('blocked','Prerequisites changed');return end
for _,n in pairs(o.pending) do if n>0 then emit('blocked','Existing kit order');return end end
dfhack.run_command('workorder',json.encode(order))
emit('submitted','Order request sent; independently inspect before accepting')
'''


def run(steward, snapshot, slot=None, **kwargs):
    output = steward._run('lua', code(snapshot, slot, **kwargs))
    if 'IRON_RESULT:' not in output:
        raise RuntimeError('Missing iron receipt; retain intent without retry')
    o = json.JSONDecoder().raw_decode(output.split('IRON_RESULT:', 1)[1].lstrip())[0]
    for key in ('orders', 'order_ids', 'allocated_items', 'excluded_items', 'allocation_conflicts'):
        if o.get(key) == {}:
            o[key] = []
    for key in ('stock_ids', 'reserved_ids'):
        for slot_key, ids in o.get(key, {}).items():
            if ids == {}:
                o[key][slot_key] = []
    return o


def available(o):
    return (o.get('supported') is True and o.get('manager_present') is True
            and o.get('forge_ready') is True and o.get('inventory_ambiguous') is False
            and o['iron_bars'] >= 3 and o['fuel'] >= 2
            and o['drink'] >= max(30, o['citizens'] * 10))


def reconcile(record, o):
    """Require independently visible order and later output; never replay uncertainty."""
    if record.get('status') not in {'intent', 'uncertain', 'order_verified', 'awaiting_output'}:
        return
    matches = [order for order in o['orders'] if order['slot'] == record['slot']
               and order['id'] not in record['before_orders'] and order['amount_total'] == 1]
    if len(matches) == 1:
        if record.get('order_id', matches[0]['id']) != matches[0]['id']:
            record['status'] = 'uncertain'
            return
        record.update(status='order_verified', order_id=matches[0]['id'])
    elif len(matches) > 1:
        record['status'] = 'uncertain'
        return
    elif record.get('order_id') is not None:
        record['status'] = 'awaiting_output'
    usable_ids = set(o['stock_ids'][record['slot']])
    usable_ids.update(item['id'] for item in o.get('allocated_items', []) if item['slot'] == record['slot'])
    new_ids = sorted(usable_ids - set(record['before_stock']))
    record['observed_new_stock_ids'] = new_ids
    if record['status'] == 'awaiting_output' and new_ids:
        record['status'] = 'output_observed'
        record['boundary'] = 'New usable stock or allocated items after order disappeared; causation and equipping unproven.'


def step(c, snapshot):
    if 'versions' not in snapshot or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    memory = c.a.setdefault('iron_equipment', {})
    o = run(c.steward, snapshot)
    memory['observation'] = o
    record = memory.get('operation', {})
    reconcile(record, o)
    c.loop.save()
    if record.get('status') in {'intent', 'uncertain', 'order_verified', 'awaiting_output'}:
        return 'Iron equipment: watching recorded order and output; no duplicate submission.'
    if c.a.get('deep_city', {}).get('started') is not True or not available(o):
        return None
    history = memory.setdefault('history', [])
    if sum(r['year'] == snapshot['year'] for r in history) >= 40:
        return 'Iron equipment annual order budget reached.'
    military = military_run(c.steward, snapshot)
    if any(s.get('membership_unresolved') for s in military['squads']):
        return 'Iron equipment demand unresolved.'
    offered = choices({**o, 'squads': military['squads']})
    if not offered or not c.take_model_turn():
        return None
    slots = [choice['slot'] for choice in offered]
    schema = {'type': 'object', 'required': ['slot'], 'additionalProperties': False,
              'properties': {'slot': {'type': 'string', 'enum': slots + ['wait']}}}
    response = c.steward.client().chat(model=c.steward.model, think=False, format=schema,
        options={'temperature': 0, 'num_predict': 100}, messages=[
            {'role': 'system', 'content': 'Choose one missing iron militia kit piece or wait. The host supplies fixed recipes. This orders one job, not a guaranteed number of finished items. Stock and equipping require later observation. Return slot only.'},
            {'role': 'user', 'content': json.dumps(offered)}])
    decision = json.loads(response.message.content)
    if not isinstance(decision, dict) or set(decision) != {'slot'}:
        raise ValueError('Invalid iron decision')
    slot = decision['slot']
    if slot == 'wait':
        return 'Ollama deferred iron equipment production.'
    if slot not in slots:
        raise ValueError('Unlisted iron piece')
    if c.dry_run:
        return 'DRY RUN: order one iron ' + slot + ' job.'
    with c.steward.interface_lock:
        if (ROOT / 'autonomy-runtime' / 'stop').exists():
            return 'Stopped before iron order.'
        if 'ADMIN_PAUSED' not in c.steward._run('lua', pause_code(snapshot)):
            raise RuntimeError('Iron production pause unverified')
        fresh = run(c.steward, snapshot)
        army = military_run(c.steward, snapshot)
        if (fresh['signature'] != o['signature'] or army['signature'] != military['signature']
                or not available(fresh) or slot not in [x['slot'] for x in choices({**fresh, 'squads': army['squads']})]):
            return 'Iron production context changed; order withheld.'
        record = {'slot': slot, 'status': 'intent', 'year': snapshot['year'],
                  'before_orders': fresh['order_ids'],
                  'before_stock': sorted(set(fresh['stock_ids'][slot]) | set(fresh.get('reserved_ids', {}).get(slot, []))
                                         | {item['id'] for item in fresh.get('allocated_items', []) if item['slot'] == slot})}
        memory['operation'] = record
        history.append(record)
        c.loop.save()
        try:
            receipt = run(c.steward, snapshot, slot, signature=fresh['signature'], military_signature=army['signature'], allow_changes=True)
            record['receipt'] = receipt
            record['status'] = 'blocked' if receipt.get('status') == 'blocked' else 'uncertain'
            reconcile(record, run(c.steward, snapshot))
        except Exception:
            record['status'] = 'uncertain'
            c.loop.save()
            raise
        c.loop.save()
        return 'Iron equipment: ' + record['status'] + '; actual equipping remains separate.'
