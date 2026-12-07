"""Guarded initial uniform configuration; wearing remains a separate observation."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_administrators import pause_code
from fortress_military import run as military_run
from fortress_iron import run as iron_run
from uniform_policy import choices


def code(snapshot, choice=None, *, signatures=None, allow_changes=False):
    p = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': 'inspect'}
    prefix = ''
    if choice is not None:
        if allow_changes is not True or not isinstance(signatures, dict) or set(signatures) != {'uniform', 'military', 'iron'}:
            raise ValueError('Uniform execution requires checked context')
        if any(not isinstance(s, str) or not s for s in signatures.values()):
            raise ValueError('Missing uniform context signature')
        for key in ('squad_id', 'position', 'unit_id'):
            if type(choice.get(key)) is not int or choice[key] < 0:
                raise ValueError('Invalid uniform target')
        if choice['position'] > 9:
            raise ValueError('Invalid squad position')
        guard = lua_string(json.dumps({**p, 'mode': 'inspect_return'}))
        for name, path in [('army', 'military_action.lua'), ('supply', 'iron_equipment_observe.lua')]:
            prefix += 'local ' + name + '=(function()local p=require("json").decode(' + guard + ');\n' + (ROOT / path).read_text(encoding='utf-8') + '\nend)();\n'
        prefix += 'local checked=army.signature==' + lua_string(signatures['military']) + ' and supply.signature==' + lua_string(signatures['iron']) + ';\n'
        p.update(mode='configure', allow_changes=True, signature=signatures['uniform'],
                 **{k: choice[k] for k in ('squad_id', 'position', 'unit_id')})
    source = prefix + 'local p=require("json").decode(' + lua_string(json.dumps(p)) + ');\n'
    if choice is not None:
        source += '''
local count=0;local target=false;local allocated={}
for _,item in ipairs(supply.allocated_items) do
 allocated[item.unit_id]=allocated[item.unit_id] or {}
 local counts=allocated[item.unit_id];counts[item.slot]=(counts[item.slot] or 0)+1
end
local need={armor=1,helm=1,pants=1,gloves=2,shoes=2,shield=1,battle_axe=1};local deficits={}
for _,s in ipairs(army.squads) do
 if s.membership_unresolved then checked=false end
 for _,member in ipairs(s.members) do
  count=count+1
  if s.id==p.squad_id and member.position==p.position and member.unit_id==p.unit_id then
   target=s.leader_present and s.direct_orders==0 and s.schedule_known and #s.training_months==0
  end
  for slot,n in pairs(need) do deficits[slot]=(deficits[slot] or 0)+math.max(0,n-((allocated[member.unit_id] or {})[slot] or 0)) end
 end
end
for _,id in ipairs(army.protected_ids) do if id==p.unit_id then checked=false end end
for slot,n in pairs(deficits) do if (supply.stock[slot] or 0)<n then checked=false end end
p.context_verified=checked and target and supply.supported and not supply.inventory_ambiguous
 and army.drink>=math.max(30,army.citizens*10) and count<=math.floor(math.min(army.adults,army.citizens)/4)
'''
    return source + (ROOT / 'uniform_action.lua').read_text(encoding='utf-8')


def run(steward, snapshot, choice=None, **kwargs):
    output = steward._run('lua', code(snapshot, choice, **kwargs))
    if 'UNIFORM_RESULT:' not in output:
        raise RuntimeError('Missing uniform receipt; keep intent without repeating')
    o = json.JSONDecoder().raw_decode(output.split('UNIFORM_RESULT:', 1)[1].lstrip())[0]
    if o.get('positions') == {}:
        o['positions'] = []
    return o


def reconcile(record, observation):
    if record.get('status') not in {'intent', 'uncertain', 'configuration_verified'}:
        return
    target = next((p for p in observation['positions'] if all(p[k] == record[k] for k in ('squad_id', 'position', 'unit_id'))), None)
    if target and target.get('configured') is True:
        record['status'] = 'configuration_verified'
    elif record['status'] == 'configuration_verified':
        record['status'] = 'superseded'


def step(c, snapshot):
    if 'versions' not in snapshot or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    memory = c.a.setdefault('uniforms', {})
    o = run(c.steward, snapshot)
    memory['observation'] = o
    records = memory.setdefault('operations', {})
    for record in records.values():
        reconcile(record, o)
    c.loop.save()
    if any(r.get('status') in {'intent', 'uncertain'} for r in records.values()):
        return 'Uniform outcome unresolved; preserving configuration without replay.'
    if c.a.get('deep_city', {}).get('started') is not True or not o['supported']:
        return None
    army = military_run(c.steward, snapshot)
    supply = iron_run(c.steward, snapshot)
    offered = [x for x in choices(army, o, supply) if x['id'] not in records]
    if not offered or not c.take_model_turn():
        return None
    response = c.steward.client().chat(model=c.steward.model, think=False,
        format={'type': 'object', 'required': ['choice_id'], 'additionalProperties': False,
                'properties': {'choice_id': {'type': 'string', 'enum': [x['id'] for x in offered] + ['wait']}}},
        options={'temperature': 0, 'num_predict': 100}, messages=[
            {'role': 'system', 'content': 'Select an eligible empty militia uniform for the fixed iron armor and battle axe profile, or wait. Existing uniforms are preserved and a complete kit is available. This requests equipment; it does not prove pickup, wearing or training. Return choice_id only.'},
            {'role': 'user', 'content': json.dumps(offered)}])
    decision = json.loads(response.message.content)
    if not isinstance(decision, dict) or set(decision) != {'choice_id'}:
        raise ValueError('Invalid uniform decision')
    if decision['choice_id'] == 'wait':
        return 'Ollama deferred uniform configuration.'
    target = next((x for x in offered if x['id'] == decision['choice_id']), None)
    if target is None:
        raise ValueError('Unlisted uniform target')
    if c.dry_run:
        return 'DRY RUN: configure initial iron uniform.'
    with c.steward.interface_lock:
        if (ROOT / 'autonomy-runtime' / 'stop').exists():
            return 'Stopped before uniform configuration.'
        if 'ADMIN_PAUSED' not in c.steward._run('lua', pause_code(snapshot)):
            raise RuntimeError('Uniform pause unverified')
        fresh = run(c.steward, snapshot)
        fresh_army = military_run(c.steward, snapshot)
        fresh_supply = iron_run(c.steward, snapshot)
        if (fresh['signature'] != o['signature'] or fresh_army['signature'] != army['signature']
                or fresh_supply['signature'] != supply['signature'] or target not in choices(fresh_army, fresh, fresh_supply)):
            return 'Uniform context changed; configuration withheld.'
        record = {**target, 'status': 'intent'}
        records[target['id']] = record
        c.loop.save()
        try:
            receipt = run(c.steward, snapshot, target, signatures={'uniform': fresh['signature'],
                'military': fresh_army['signature'], 'iron': fresh_supply['signature']}, allow_changes=True)
            record['receipt'] = receipt
            record['status'] = 'blocked' if receipt.get('status') == 'blocked' else 'uncertain'
            reconcile(record, run(c.steward, snapshot))
        except Exception:
            record['status'] = 'uncertain'
            c.loop.save()
            raise
        c.loop.save()
        return 'Uniform ' + record['status'] + '; pickup and wearing remain unverified.'
