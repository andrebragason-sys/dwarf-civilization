"""Staggered training configuration, reconciliation and shortage stand-down."""
import json
from fortress_ai import ROOT
from fortress_military import run
from fortress_administrators import pause_code

PATTERNS=([0,1,2,6,7,8],[3,4,5,9,10,11])
KIT={'armor':1,'helm':1,'pants':1,'gloves':2,'shoes':2,'shield':1,'battle_axe':1}


def healthy(o,s,require_equipment=True):
    return (o['drink']>=max(30,o['citizens']*10) and s.get('barracks_usable') is True
            and s.get('leader_present') is True and not any(q.get('membership_unresolved') for q in o['squads'])
            and len(s['members'])>=2 and sum(len(q['members']) for q in o['squads'])<=min(o['adults'],o['citizens'])//4
            and all(m['unit_id'] not in o['protected_ids'] and (not require_equipment or all(m['equipped'].get(k,0)>=v for k,v in KIT.items())) for m in s['members']))


def configured(s,r):
    return s.get('current_routine')==r['routine_index'] and s.get('direct_orders')==0 and any(
        t['routine_index']==r['routine_index'] and t['months']==r['months'] and t['minimums']==[2]*6
        for t in s.get('training_options',[]))


def choices(o):
    out=[]
    for s in o['squads']:
        if not healthy(o,s) or s.get('direct_orders')!=0 or not s.get('schedule_known') or s['training_months']:continue
        for t in s.get('training_options',[]):
            if t['months'] in PATTERNS:
                out.append({'id':f"{s['id']}:{t['routine_index']}",'squad_id':s['id'],'routine_index':t['routine_index'],'months':t['months']})
    return out


def step(c,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=c.a.setdefault('training',{})
    o=run(c.steward,snapshot);memory['observation']=o
    records=memory.setdefault('operations',{})
    if memory.get('operation'):
        records[str(memory['operation']['squad_id'])]=memory['operation']
    for r in list(records.values()):
        squad=next((s for s in o['squads'] if s['id']==r['squad_id']),None)
        if r.get('mode')=='rest':
            if squad and squad.get('current_routine')==r['rest_index'] and squad.get('schedule_known') and not squad['training_months']:
                r['status']='rest_verified'
            elif r['status']=='rest_verified':r['status']='superseded'
        elif squad and configured(squad,r):r['status']='configuration_verified'
        elif r['status']=='configuration_verified':r['status']='superseded'
        c.loop.save()
        if r['status'] in {'intent','uncertain'}:continue
        if r['status']=='configuration_verified':
            # Off-duty months can legitimately remove uniforms. Keep equipment
            # deficits visible without permanently disabling the rotation.
            r['equipment_complete']=all(all(m['equipped'].get(k,0)>=v for k,v in KIT.items()) for m in squad['members'])
            c.loop.save()
            if healthy(o,squad,require_equipment=False):continue
            rest=squad.get('rest_options',[])
            if not rest:return 'Training stand-down blocked: no verified off-duty preset.'
            if c.dry_run:return 'DRY RUN: stand down configured training.'
            return execute(c,snapshot,o,{**r,'mode':'rest','rest_index':min(rest)})
    c.loop.save()
    if c.a.get('deep_city',{}).get('started') is not True:return None
    available=[choice for choice in choices(o) if records.get(str(choice['squad_id']),{}).get('status') not in {'intent','uncertain','superseded'}]
    if not available or not c.take_model_turn():return None
    schema={'type':'object','required':['choice_id'],'additionalProperties':False,'properties':{'choice_id':{'type':'string','enum':[a['id'] for a in available]+['wait']}}}
    response=c.steward.client().chat(model=c.steward.model,think=False,format=schema,options={'temperature':0,'num_predict':100},messages=[
        {'role':'system','content':'Select a checked six-month training and six-month rest schedule or wait. Soldiers, equipment, barracks access and civilian reserves were checked. This configures a schedule; actual training must be observed later. Return choice_id only.'},
        {'role':'user','content':json.dumps(available)}])
    d=json.loads(response.message.content)
    if not isinstance(d,dict) or set(d)!={'choice_id'}:raise ValueError('Invalid training decision')
    if d['choice_id']=='wait':return 'Ollama deferred training.'
    choice=next((a for a in available if a['id']==d['choice_id']),None)
    if choice is None:raise ValueError('Unlisted training choice')
    if c.dry_run:return 'DRY RUN: configure staggered training.'
    return execute(c,snapshot,o,{**choice,'mode':'train'})


def execute(c,snapshot,observed,choice):
    with c.steward.interface_lock:
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before training change.'
        if 'ADMIN_PAUSED' not in c.steward._run('lua',pause_code(snapshot)):raise RuntimeError('Training pause not verified')
        fresh=run(c.steward,snapshot)
        if fresh['signature']!=observed['signature']:return 'Training context changed; action withheld.'
        squad=next((s for s in fresh['squads'] if s['id']==choice['squad_id']),None)
        if choice['mode']=='train' and (not squad or not healthy(fresh,squad)):return 'Training prerequisites changed.'
        record={**choice,'status':'intent'};c.a['training']['operation']=record;c.a['training'].setdefault('operations',{})[str(record['squad_id'])]=record;c.loop.save()
        kwargs={'squad_id':choice['squad_id'],'routine_index':choice['routine_index'],'signature':fresh['signature'],'allow_changes':True}
        if choice['mode']=='rest':kwargs.update(routine_index=choice['rest_index'],source_routine=choice['routine_index'],months=choice['months'])
        try:
            receipt=run(c.steward,snapshot,choice['mode'],**kwargs)
            record['status']='blocked' if receipt.get('status')=='blocked' else 'uncertain'
            record['receipt']=receipt
            check=run(c.steward,snapshot)
            squad=next((s for s in check['squads'] if s['id']==choice['squad_id']),None)
            if squad:
                if choice['mode']=='train' and configured(squad,record):record['status']='configuration_verified'
                elif choice['mode']=='rest' and squad.get('current_routine')==choice['rest_index'] and squad.get('schedule_known') and not squad['training_months']:record['status']='rest_verified'
        except Exception:
            record['status']='uncertain';c.loop.save();raise
        c.loop.save()
        return 'Training '+record['status']+'; actual activity is not yet verified.'
