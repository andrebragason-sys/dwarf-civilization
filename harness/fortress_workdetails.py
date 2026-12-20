"""Guarded custom work-detail interface with explicit ownership and reconciliation."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string

SOURCE=(ROOT/'lua' / 'workdetail_action.lua').read_text(encoding='utf-8')
TEMPLATES={'food':('DC: Food supply',{'BREWER','PLANT','HERBALIST','HAUL_FOOD'}),
           'furniture':('DC: Furniture',{'CARPENTER','STONE_CARVER','MASON'})}


def code(snapshot,mode='inspect',*,template=None,unit_ids=None,signature=None,owned=False,allow_changes=False):
    if mode not in {'inspect','apply'}:raise ValueError('Unknown work-detail operation')
    payload={'save':snapshot['save'],'site':snapshot['site'],'mode':mode}
    if mode=='apply':
        if allow_changes is not True:raise ValueError('Work-detail changes disabled')
        if template not in TEMPLATES:raise ValueError('Unknown work template')
        if not isinstance(unit_ids,list) or not 1<=len(unit_ids)<=2 or any(type(i) is not int or i<0 for i in unit_ids) or len(set(unit_ids))!=len(unit_ids):
            raise ValueError('Invalid worker selection')
        if not isinstance(signature,str) or not signature or len(signature)>150000:raise ValueError('Missing or invalid observed signature')
        if type(owned) is not bool:raise ValueError('Invalid ownership flag')
        payload.update(template=template,unit_ids=unit_ids,signature=signature,owned=owned,allow_changes=True)
    return 'local p=require("json").decode('+lua_string(json.dumps(payload))+');\n'+SOURCE


def run(steward,snapshot,mode='inspect',**kwargs):
    output=steward._run('lua',code(snapshot,mode,**kwargs))
    if 'WORKDETAIL_RESULT:' not in output:raise RuntimeError('Uncertain work-detail result')
    result=json.JSONDecoder().raw_decode(output.split('WORKDETAIL_RESULT:',1)[1].lstrip())[0]
    for key in ('details','candidates','enabled','citizen_ids'):
        if result.get(key)=={}:result[key]=[]
    return result


def matches(record,observation):
    name,labors=TEMPLATES[record['template']]
    details=[d for d in observation.get('details',[]) if d['name']==name]
    return len(details)==1 and set(details[0]['labors'])==labors and sorted(details[0]['assigned'])==sorted(record['unit_ids']) and not details[0]['locked'] and details[0].get('selected_only') is True


def effective_matches(record,observation):
    by_id={v['id']:v.get('labors',{}) for v in observation.get('enabled',[])}
    return all(by_id.get(i,{}).get(l) is True for i in record['unit_ids'] for l in TEMPLATES[record['template']][1])


def replacement_plan(record,observation):
    """Replace only confirmed missing citizens; retain living members and edits."""
    if not record or record.get('status')!='verified':return None
    citizens=observation.get('citizen_ids')
    if not isinstance(citizens,list) or any(type(i) is not int for i in citizens):return None
    alive=set(citizens);expected=set(record['unit_ids'])
    missing=expected-alive
    if not missing:return None
    name,labors=TEMPLATES[record['template']]
    found=[d for d in observation.get('details',[]) if d['name']==name]
    if len(found)!=1:return None
    d=found[0];assigned=set(d['assigned']);retained=expected&alive
    if (d['locked'] or d.get('selected_only') is not True or set(d['labors'])!=labors
            or assigned-expected or not retained<=assigned):return None
    # The game may already have removed missing citizens from membership.
    # A removed living member is an external edit, never a casualty repair.
    return {'retained':sorted(retained),'missing':sorted(missing),'size':len(expected)}


def apply(controller,snapshot,observation,template,unit_ids):
    """Called with model-selected IDs; preserve intent before any native write."""
    records=controller.a.get('workdetails',{})
    previous=records.get(template)
    if previous and previous['status'] in {'intent','uncertain'}:
        if matches(previous,observation) and effective_matches(previous,observation):
            previous['status']='verified';controller.loop.save()
        return 'Prior work-detail outcome reconciled or still uncertain; no repeat submitted.'
    replacement=replacement_plan(previous,observation)
    if previous and previous['status']=='verified' and not matches(previous,observation) and not replacement:
        return 'Work detail differs from verified ownership record; preserve external changes.'
    if replacement and (not set(replacement['retained'])<=set(unit_ids) or len(unit_ids)!=replacement['size']):
        raise ValueError('Replacement must preserve living members and team size')
    kwargs={'template':template,'unit_ids':unit_ids,'signature':observation['signature'],
            'owned':bool(previous and previous['status']=='verified'),'allow_changes':True}
    code(snapshot,'apply',**kwargs)  # Validate before recording intent.
    if controller.dry_run:return 'DRY RUN: custom work detail; no changes.'
    if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before work-detail change.'
    controller.a['workdetails']=records
    record={'template':template,'unit_ids':unit_ids,'status':'intent'}
    if previous and previous['status']=='verified':record['previous_verified']=previous
    records[template]=record;controller.loop.save()
    try:
        receipt=run(controller.steward,snapshot,'apply',**kwargs)
        if receipt.get('status')=='blocked':
            if previous and previous['status']=='verified':
                records[template]=previous
                previous['last_blocked_attempt']={'unit_ids':unit_ids,'receipt':receipt}
                controller.loop.save()
                return 'Custom work-detail update blocked; previous verified ownership retained.'
            record.update(status='blocked',receipt=receipt)
        else:
            record['status']='uncertain'
            fresh=run(controller.steward,snapshot)
            if receipt.get('status')=='applied' and matches(record,fresh) and effective_matches(record,fresh):
                checks=receipt.get('enabled',[])
                if {v['id'] for v in checks}==set(unit_ids) and all(
                    v.get('labors',{}).get(l) is True for v in checks for l in TEMPLATES[template][1]):
                    record['status']='verified'
            record['receipt']=receipt
    except Exception:
        record['status']='uncertain';controller.loop.save();raise
    controller.loop.save()
    return 'Custom work detail '+template+': '+record['status']


def step(controller,snapshot):
    """Ollama may establish a small food-supply detail when drinks are low."""
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    record=controller.a.get('workdetails',{}).get('food')
    if snapshot.get('citizens',0)<4:return None
    if snapshot.get('supplies',{}).get('DRINK',0)>=snapshot['citizens']*10:return None
    steward=controller.steward
    with steward.interface_lock:
        state=run(steward,snapshot)
        if record and record['status'] in {'intent','uncertain'}:
            return apply(controller,snapshot,state,'food',record['unit_ids'])
        replacement=replacement_plan(record,state)
        if record and record['status']=='verified' and not replacement:return None
        if not replacement and any(d['name']==TEMPLATES['food'][0] for d in state['details']):
            return 'Existing food work detail retained; no ownership claim.'
        ids=[u['id'] for u in state['candidates']]
        if replacement and (len(ids)<replacement['size'] or not set(replacement['retained'])<=set(ids)):
            return 'Food team needs replacement, but eligible candidates cannot preserve its living members.'
        if not ids or state['mode']!=1:return None
        if not controller.take_model_turn():return None
        if not state['paused'] and not controller.dry_run:
            from fortress_management import pause_code
            if 'ADMIN_PAUSED' not in steward._run('lua',pause_code(snapshot)):
                raise RuntimeError('Could not verify management pause')
        schema={'type':'object','additionalProperties':False,'required':['unit_ids','reason'],
            'properties':{'unit_ids':{'type':'array','minItems':replacement['size'] if replacement else 1,'maxItems':replacement['size'] if replacement else 2,'uniqueItems':True,
                'items':{'type':'integer','enum':ids}},'reason':{'type':'string'}}}
        response=steward.client().chat(model=steward.model,think=False,format=schema,
            options={'temperature':0,'num_predict':220},messages=[
                {'role':'system','content':'Select one or two observed adult candidates for a food-supply work detail: brewing, planting, gathering and food hauling. Preserve other essential labor capacity. Candidates exclude managers, bookkeepers, tool-detail workers and manually reserved custom workers. Profession is limited evidence, not a skill score. Assigning workers does not restore drinks or certify job completion. Return only unit_ids and reason.'},
                {'role':'user','content':json.dumps({'candidates':state['candidates'],'citizens':snapshot['citizens'],
                    'drink':snapshot.get('supplies',{}).get('DRINK'),'template':'food',
                    'replacement':replacement,'rule':'For replacement, retain every retained ID and choose new eligible members to restore the original size.'})}])
        decision=json.loads(response.message.content)
        if not isinstance(decision,dict) or set(decision)!={'unit_ids','reason'} or not isinstance(decision['reason'],str) or len(decision['reason'])>2000:
            raise ValueError('Invalid work-detail decision')
        if not isinstance(decision['unit_ids'],list) or any(type(i) is not int or i not in ids for i in decision['unit_ids']):
            raise ValueError('Unobserved worker selection')
        controller.loop.event('ollama_workdetail_decision',decision=decision)
        # Preserve the pre-inference signature: edits made during inference
        # must block the write, rather than implicitly becoming authorized.
        return apply(controller,snapshot,state,'food',decision['unit_ids'])
