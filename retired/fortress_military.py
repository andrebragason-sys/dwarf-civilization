"""Militia evidence and ordinary-member recruitment; leaders and training are separate."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_administrators import pause_code
from military_readiness import evaluate

SOURCE=(ROOT/'military_action.lua').read_text(encoding='utf-8')


def code(snapshot,mode='inspect',*,signature='',unit_id=None,squad_id=None,position=None,routine_index=None,source_routine=None,months=None,allow_changes=False):
    if mode not in {'inspect','recruit','train','rest'}:raise ValueError('Unsupported military operation')
    p={'save':snapshot['save'],'site':snapshot['site'],'mode':mode}
    if mode=='recruit':
        if allow_changes is not True:raise ValueError('Recruitment disabled')
        if any(type(i) is not int or i<0 for i in (unit_id,squad_id,position)) or not 1<=position<=9:
            raise ValueError('Invalid military member IDs or position')
        if not isinstance(signature,str) or not signature or len(signature)>300000:raise ValueError('Invalid military signature')
        p.update(signature=signature,unit_id=unit_id,squad_id=squad_id,position=position,allow_changes=True)
    if mode in {'train','rest'}:
        if allow_changes is not True:raise ValueError('Training changes disabled')
        if any(type(i) is not int or i<0 for i in (squad_id,routine_index)):raise ValueError('Invalid squad or routine ID')
        if not isinstance(signature,str) or not signature or len(signature)>300000:raise ValueError('Invalid military signature')
        p.update(signature=signature,squad_id=squad_id,routine_index=routine_index,allow_changes=True)
        if mode=='rest':
            if type(source_routine) is not int or source_routine<0 or months not in ([0,1,2,6,7,8],[3,4,5,9,10,11]) or any(type(m) is not int for m in months):raise ValueError('Invalid recorded training configuration')
            p.update(source_routine=source_routine,months=months)
    return 'local p=require("json").decode('+lua_string(json.dumps(p))+');\n'+SOURCE


def normalize(observation):
    for key in ('squads','candidates','protected_ids','citizen_equipment','command_assignments'):
        if observation.get(key)=={}:observation[key]=[]
    for squad in observation.get('squads',[]):
        for key in ('members','open_positions','training_months','barracks_ids','training_options','rest_options'):
            if squad.get(key)=={}:squad[key]=[]
        for member in squad.get('members',[]):
            if member.get('equipment_items')=={}:member['equipment_items']=[]
    for citizen in observation.get('citizen_equipment',[]):
        if citizen.get('equipment_items')=={}:citizen['equipment_items']=[]
    return observation


def run(steward,snapshot,mode='inspect',**kwargs):
    output=steward._run('lua',code(snapshot,mode,**kwargs))
    if 'MILITARY_RESULT:' not in output:raise RuntimeError('Missing military receipt; retain intent')
    result=json.JSONDecoder().raw_decode(output.split('MILITARY_RESULT:',1)[1].lstrip())[0]
    return normalize(result) if mode=='inspect' else result


def readiness(observation):
    squads=[]
    for squad in observation['squads']:
        squads.append({'id':squad['id'],'members':[{k:m[k] for k in ('unit_id','equipped')} for m in squad['members']],
                       'training_months':squad['training_months'] if squad.get('schedule_known') is True else [],
                       'barracks_verified':squad.get('barracks_verified') is True and not squad.get('membership_unresolved')})
    result=evaluate({'citizens':observation['citizens'],'drink':observation['drink'],
                     'protected_ids':observation['protected_ids'],'squads':squads})
    result['boundary']='Current equipment and schedule observations; not demonstrated training, combat or sustained civilian supply.'
    return result


def options(observation):
    if observation['drink']<max(30,observation['citizens']*10):return []
    squads=observation['squads']
    if any(s.get('membership_unresolved') for s in squads):return []
    if sum(len(s['members']) for s in squads)+1>min(observation['citizens'],observation.get('adults',0))//4:return []
    protected=set(observation['protected_ids'])
    choices=[]
    for squad in squads:
        if not squad.get('leader_present') or squad.get('direct_orders')!=0 or squad.get('schedule_known') is not True or squad['training_months']:continue
        slots=squad['open_positions']
        if not slots:continue
        position=min(slots)
        if type(position) is not int or not 1<=position<=9:continue
        for candidate in observation['candidates']:
            if candidate['id'] in protected:continue
            choices.append({'id':f"{squad['id']}:{position}:{candidate['id']}",'squad_id':squad['id'],
                            'position':position,'unit_id':candidate['id'],
                            'axe_skill':candidate['axe_skill'],'armor_skill':candidate['armor_skill']})
    return choices


def reconcile(record,observation):
    if record.get('status') not in {'intent','uncertain'}:return
    for squad in observation['squads']:
        for member in squad['members']:
            if member['unit_id']==record['unit_id']:
                record['status']='verified' if (squad['id']==record['squad_id'] and member['position']==record['position']) else 'superseded'
                return
            if squad['id']==record['squad_id'] and member['position']==record['position']:
                record['status']='superseded';return


def step(controller,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=controller.a.setdefault('military',{})
    observation=run(controller.steward,snapshot)
    memory.update(observation=observation,readiness=readiness(observation))
    record=memory.get('recruitment',{})
    reconcile(record,observation);controller.loop.save()
    if record.get('status') in {'intent','uncertain'}:return 'Recruitment outcome unresolved; inspecting without repeating.'
    # The deep-city planner must record its actual start. This flag is not set by diagnostics.
    if controller.a.get('deep_city',{}).get('started') is not True:return None
    choices=options(observation)
    if not choices or not controller.take_model_turn():return None
    schema={'type':'object','additionalProperties':False,'required':['choice_id'],
            'properties':{'choice_id':{'type':'string','enum':[c['id'] for c in choices]+['wait']}}}
    response=controller.steward.client().chat(model=controller.steward.model,think=False,format=schema,
        options={'temperature':0,'num_predict':100},messages=[
            {'role':'system','content':'Choose one eligible ordinary militia recruit or wait. Compare only observed axe and armor skills. Essential workers are excluded and civilian capacity is reserved. This only fills an existing led squad while off duty; it does not equip, train or deploy it. Return choice_id only.'},
            {'role':'user','content':json.dumps(choices)}])
    decision=json.loads(response.message.content)
    if not isinstance(decision,dict) or set(decision)!={'choice_id'}:raise ValueError('Invalid recruitment decision')
    if decision['choice_id']=='wait':return 'Ollama deferred recruitment.'
    choice=next((c for c in choices if c['id']==decision['choice_id']),None)
    if choice is None:raise ValueError('Unlisted recruitment decision')
    controller.loop.event('ollama_recruitment_selection',choice=choice,dry_run=controller.dry_run)
    if controller.dry_run:return 'DRY RUN: selected militia recruit; no game changes.'
    with controller.steward.interface_lock:
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before recruitment.'
        if 'ADMIN_PAUSED' not in controller.steward._run('lua',pause_code(snapshot)):raise RuntimeError('Recruitment pause unverified')
        fresh=run(controller.steward,snapshot)
        if fresh['signature']!=observation['signature'] or choice not in options(fresh):return 'Recruitment context changed; no assignment submitted.'
        record={k:choice[k] for k in ('unit_id','squad_id','position')};record['status']='intent'
        memory['recruitment']=record;controller.loop.save()
        try:
            receipt=run(controller.steward,snapshot,'recruit',**{k:record[k] for k in ('unit_id','squad_id','position')},signature=fresh['signature'],allow_changes=True)
            record['status']='blocked' if receipt.get('status')=='blocked' else 'uncertain'
            record['receipt']=receipt
            observed=run(controller.steward,snapshot)
            reconcile(record,observed)
        except Exception:
            record['status']='uncertain';controller.loop.save();raise
        controller.loop.save()
    return 'Recruitment: '+record['status']+'. Equipment and training require separate verification.'
