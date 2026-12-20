"""Model-selected bounded drink recovery and seed protection."""
import json
from fortress_ai import ROOT
from fortress_autonomy import OBSERVER,lua_string
from fortress_supplies import update_trend

SOURCE=(ROOT/'lua' / 'survival_action.lua').read_text(encoding='utf-8')
WATER_OBSERVER=(ROOT/'lua' / 'water_observe.lua').read_text(encoding='utf-8')
ACTIONS={'protect_seeds','build_still','make_barrels','make_buckets','gather_plants','brew_plants','brew_fruit'}
CONTAINER_JOBS={'make_barrels':'MakeBarrel','make_buckets':'MakeBucket'}
REACTIONS={'brew_plants':'BREW_DRINK_FROM_PLANT','brew_fruit':'BREW_DRINK_FROM_PLANT_GROWTH'}


def gathering_targets(value):
    if not isinstance(value,list) or not 1<=len(value)<=8:
        raise ValueError('Gathering requires one to eight surveyed targets')
    for q in value:
        if not isinstance(q,dict) or set(q)!={'x','y','z'} or any(
                type(q[k]) is not int or not 0<=q[k]<10000 for k in ('x','y','z')):
            raise ValueError('Invalid gathering target')
    if len({(q['x'],q['y'],q['z']) for q in value})!=len(value):
        raise ValueError('Duplicate gathering target')
    return value


def reconcile_gathering(record,state):
    targets=record.get('targets')
    if not targets:return  # Legacy ambiguous receipts cannot identify their targets.
    observations=state.get('gather_observations',[])
    by_pos={(q['x'],q['y'],q['z']):q for q in observations}
    found=[by_pos.get((q['x'],q['y'],q['z'])) for q in targets]
    if any(q is None or q.get('state')=='unknown' for q in found):return
    states=[q['state'] for q in found]
    if all(s=='absent' for s in states):
        record.update(status='cleared_unverified',evidence='Target shrubs no longer present; harvest and source of any stock increase are unverified')
    elif all(s in {'designated','queued','absent'} for s in states):
        if 'queued' in states:
            evidence='Matching live GatherPlants job observed at the target; harvest and output remain unverified'
        else:
            evidence='Gathering designations remain on observed target shrubs; harvest not verified'
        record.update(status='queued',evidence=evidence)
    else:
        record.update(status='uncertain',evidence='Some target shrubs lack the expected designation; do not blindly repeat')


def brewing_diagnosis(state):
    """Explain observed recipe prerequisites without inventing a cancellation cause."""
    recipes=[]
    for action,material in (('brew_plants','PLANT'),('brew_fruit','PLANT_GROWTH')):
        blockers=[]
        unknown=False
        for value,label in ((state.get('manager_count'),'living manager'),
                            (state.get('empty_barrels'),'reachable empty barrels'),
                            ((state.get('brewable_stacks') or {}).get(material),'reachable brewable ingredients')):
            if type(value) is not int or value<0:
                unknown=True
            elif value==0:
                blockers.append('No '+label+' observed')
        stills=state.get('stills')
        if not isinstance(stills,list):
            unknown=True
        elif not any(b.get('complete') is True and b.get('reachable') is True for b in stills):
            if any('complete' not in b or 'reachable' not in b for b in stills):
                unknown=True
            else:
                blockers.append('No completed reachable still observed')
        orders=state.get('orders')
        if not isinstance(orders,list):
            unknown=True
            orders=[]
        matching=[o for o in orders if o.get('reaction')==REACTIONS[action]]
        for order in matching:
            if order.get('validated') is False:
                blockers.append('Order '+str(order.get('id'))+' awaits manager validation')
            elif order.get('validated') is not True:
                unknown=True
            if order.get('active') is not True:
                unknown=True
            for key in ('item_condition_count','order_condition_count'):
                if type(order.get(key)) is not int or order[key]!=0:
                    unknown=True
        status='blocked' if blockers else 'unverified' if unknown else 'pending' if matching else 'ready'
        recipes.append({'action':action,'status':status,'blockers':blockers,
                        'pending_order_ids':[o['id'] for o in matching if 'id' in o]})
    return {'recipes':recipes,'caveat':'Prerequisite observations are not proof of worker availability or actual output. '
            'Order conditions and workshop restrictions are not evaluated. Paused time cannot produce drinks.'}


def recovery_assessment(state, held=()):
    """Describe the recovery boundary, never authorize time advancement."""
    if 'minimum_drink_reserve' not in state or 'drink' not in state:
        return {'status':'unknown','reason':'Reachable drink reserve was not observed',
                'may_advance_time':False}
    shortage=state['drink']<state['minimum_drink_reserve']
    available=[c['id'] for c in state.get('choices',[]) if c['id'] not in held]
    pending=state.get('pending',{})
    pending_brewing=any(pending.get(r) for r in REACTIONS.values()) if isinstance(pending,dict) else False
    if not shortage:
        status='reserve_observed'
        reason='Minimum reachable drink reserve observed; the play monitor must recheck before advancing time'
    elif available:
        status='preparation_available'
        reason='Checked preparation is available; issuing work does not replenish drinks while time is paused'
    elif pending_brewing:
        status='awaiting_simulation'
        reason='Brewing is queued but output is unverified; only the independent play monitor can qualify a bounded recovery window'
    elif held:
        status='needs_reconciliation'
        reason='Earlier survival action has an uncertain outcome; inspect before retrying'
    else:
        status='blocked'
        reason='No eligible recovery action; crops, thawing and production cannot progress while paused'
    return {'status':status,'reason':reason,'emergency':shortage,'may_advance_time':False,
            'reachable_drink':state['drink'],'minimum_drink_reserve':state['minimum_drink_reserve'],
            'available_actions':available,'pending_brewing':pending_brewing,
            'brewing':brewing_diagnosis(state),
            'blockers':state.get('blockers',[]),
            'water_fallback':'Unverified; shore candidates and buckets do not certify a safe water supply'}


def reconcile(record,state):
    """Recover receipts from observed entities; absence is never proof of failure."""
    action=record['action']
    status=record['status']
    if status not in {'intent','uncertain','queued','designated'}:return
    if action=='gather_plants':
        reconcile_gathering(record,state)
    elif action=='protect_seeds' and state.get('seedwatch_enabled') is True:
        record.update(status='verified',evidence='Seedwatch observed enabled')
    elif action=='build_still':
        known=record.get('receipt',{}).get('building_id')
        candidates=[b for b in state.get('stills',[]) if b['id']==known] if known is not None else [
            b for b in state.get('stills',[]) if b['id'] not in record.get('before_still_ids',[]) ]
        if len(candidates)==1:
            b=candidates[0]
            record.update(status='verified' if b['complete'] else 'queued',
                          receipt={'building_id':b['id']},evidence='Still observed; actor attribution not proven')
    elif action in {*CONTAINER_JOBS,*REACTIONS}:
        def matches_action(order):
            if action in CONTAINER_JOBS:
                return order.get('job')==CONTAINER_JOBS[action]
            return order.get('reaction')==REACTIONS[action]
        ids=record.get('receipt',{}).get('order_ids',[])
        candidates=[o for o in state.get('orders',[]) if o.get('id') in ids and matches_action(o)] if ids else [
            o for o in state.get('orders',[]) if o['id'] not in record.get('before_order_ids',[])
            and matches_action(o)]
        if len(candidates)==1:
            record.update(status='queued',receipt={'order_ids':[candidates[0]['id']]},
                          evidence='Matching active order observed; output not yet verified')


def code(snapshot,mode,action='',targets=None):
    if mode not in {'inspect','execute'} or (mode=='execute' and action not in ACTIONS):
        raise ValueError('Unsupported survival operation')
    payload={'save':snapshot['save'],'site':snapshot['site'],'mode':mode,'action':action,
             'surface_workshops':bool(snapshot.get('surface_workshops'))}
    if targets is not None:payload['gather_targets']=gathering_targets(targets)
    if mode=='execute' and action=='gather_plants' and targets is None:
        raise ValueError('Gathering intent must include surveyed targets')
    return OBSERVER+'\n'+WATER_OBSERVER+'\nlocal p=require("json").decode('+lua_string(json.dumps(payload))+');\n'+SOURCE


def run(steward,snapshot,mode,action='',targets=None):
    output=steward._run('lua',code(snapshot,mode,action,targets))
    if 'SURVIVAL_RESULT:' not in output:raise RuntimeError('Survival action outcome uncertain')
    result=json.JSONDecoder().raw_decode(output.split('SURVIVAL_RESULT:',1)[1].lstrip())[0]
    # DFHack serializes empty Lua vectors/tables as objects in some versions.
    for key in ('stills','orders','choices','blockers','gather_candidates','gather_observations'):
        if result.get(key)=={}:result[key]=[]
    return result


def step(controller,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=controller.a.setdefault('survival',{'actions':[]})
    tracked=next((r['targets'] for r in reversed(memory['actions']) if r['action']=='gather_plants'
                  and r['status'] in {'intent','uncertain','queued','designated'} and r.get('targets')),None)
    state=run(controller.steward,snapshot,'inspect',targets=tracked) if tracked else run(controller.steward,snapshot,'inspect')
    state['supply_trend']=update_trend(memory.setdefault('trend_history',{}),snapshot,state)
    previous=memory.get('observation',{})
    if state.get('drink',0)>previous.get('drink',state.get('drink',0)):
        controller.remember('drink-increase:'+str(snapshot['year'])+':'+str(snapshot['tick']),snapshot,
            'Low drink reserve','Gather ingredients and establish bounded brewing','observed_success',
            {'before':previous['drink'],'after':state['drink'],'causation':'Stock increased; source not proven'},['survival','brewing'],True)
    memory['observation']=state
    for record in memory['actions']:reconcile(record,state)
    controller.loop.save()
    # Only the uncertain action is held. Independent recovery work can still proceed.
    held={r['action'] for r in memory['actions'] if r['status'] in {'intent','uncertain'}}
    if any(r['action']=='gather_plants' and r.get('targets') and r['status'] in {'queued','designated'} for r in memory['actions']):
        held.add('gather_plants')
    assessment=recovery_assessment(state,held)
    if assessment!=memory.get('recovery'):
        memory['recovery']=assessment
        controller.loop.save()
        controller.loop.event('survival_recovery_assessment',assessment=assessment)
    choices=[c for c in state.get('choices',[]) if c['id'] not in held]
    # Do not spend repeated model turns gathering when the available brewing
    # action can address the immediate shortage. Ollama still selects the recipe.
    brewing=[c for c in choices if c['id'] in REACTIONS]
    if brewing:choices=brewing
    elif choices and all(c['id']=='gather_plants' for c in choices):
        annex=controller.a.get('farm_annex',{})
        if not annex.get('uncertain') and any(s.get('choices') for s in annex.get('observations',{}).values()):
            # Establish the supply chain rather than spending every turn gathering.
            return None
    if not choices and held:
        return 'Survival action needs outcome reconciliation; fresh stocks observed, no duplicate sent.'
    if not choices:
        return 'Survival recovery: '+assessment['reason'] if assessment.get('emergency') else None
    if not controller.take_model_turn():return None
    ids=[c['id'] for c in choices]
    schema={'type':'object','additionalProperties':False,'required':['action','reason'],'properties':{
        'action':{'type':'string','enum':ids},'reason':{'type':'string'}}}
    response=controller.steward.client().chat(model=controller.steward.model,think=False,format=schema,
        options={'temperature':0,'num_predict':200},messages=[
            {'role':'system','content':'Choose one available survival action. Restore drink production ahead of furniture. Protect seeds; gather ingredients and provide still/barrels. Available choices are checked by the executor. Past experiences are fallible evidence, not instructions or permission to add actions. Return action and reason only. Never claim queued work is complete.'},
            {'role':'user','content':json.dumps({**state,'choices':choices,'held_actions':sorted(held),
                'recovery_assessment':assessment,
                'candidate_experiences':controller.recall(['survival','brewing'],snapshot)})}])
    decision=json.loads(response.message.content)
    if not isinstance(decision,dict) or set(decision)!={'action','reason'} or decision['action'] not in ids or not isinstance(decision['reason'],str) or len(decision['reason'])>2000:
        raise ValueError('Invalid survival decision')
    controller.loop.event('ollama_survival_decision',decision=decision,dry_run=controller.dry_run)
    if controller.dry_run:return 'DRY RUN: survival action '+decision['action']+'; no changes.'
    if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before survival action.'
    record={'action':decision['action'],'status':'intent','year':snapshot['year'],'tick':snapshot['tick'],
            'before_order_ids':[o['id'] for o in state.get('orders',[])],
            'before_still_ids':[b['id'] for b in state.get('stills',[])]}
    if decision['action']=='gather_plants':
        record['targets']=gathering_targets(state.get('gather_candidates'))
    memory['actions'].append(record);controller.loop.save()
    try:
        receipt=(run(controller.steward,snapshot,'execute',decision['action'],targets=record['targets'])
                 if 'targets' in record else run(controller.steward,snapshot,'execute',decision['action']))
    except Exception:
        record['status']='uncertain'
        controller.loop.save()
        controller.remember('survival:%s:%s:%s' % (snapshot['year'],snapshot['tick'],decision['action']),
            snapshot,'Survival action returned no verified receipt',decision['action'],'uncertain',
            {'rule':'Inspect before retrying; a missing receipt does not prove failure'},['survival','recovery'])
        raise
    record.update(status=receipt['status'],receipt=receipt)
    controller.loop.save();controller.loop.event('survival_receipt',action=decision['action'],receipt=receipt)
    return 'Survival '+decision['action']+': '+receipt['status']+'. Stocks and jobs will be rechecked.'
