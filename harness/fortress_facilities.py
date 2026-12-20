"""Observed and model-selected installation tasks for the initial shelter."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from facility_layouts import starter_layout

SOURCE = (ROOT / 'lua' / 'facility_action.lua').read_text(encoding='utf-8')
ALLOWED = {'place_furniture': {'bed','chair','table','chest','cabinet','door'},
           'create_zone': {'dormitory','dining','bedroom','office','meeting','barracks'},
           'create_stockpile': {'food','wood','stone','furniture'}}


def code(snapshot, mode, task):
    if mode not in {'inspect','execute'} or task.get('kind') not in ALLOWED.get(task.get('action'), set()):
        raise ValueError('Unsupported facility operation')
    if any(type(task.get(k)) is not int or not 0<=task[k]<10000 for k in ('x','y','z')):
        raise ValueError('Invalid coordinates')
    if any(type(task.get(k)) is not int or not 1<=task[k]<=20 for k in ('width','height')):
        raise ValueError('Invalid footprint')
    if task['action']=='place_furniture' and (task['width'],task['height'])!=(1,1):
        raise ValueError('Furniture footprint must be one tile')
    p={'save':snapshot['save'],'site':snapshot['site'],'mode':mode,'task':task}
    return 'local p=require("json").decode('+lua_string(json.dumps(p))+');\n'+SOURCE


def batch_code(snapshot, tasks):
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 32:
        raise ValueError('Batch inspection requires 1 to 32 tasks')
    ids=[];safe_tasks=[]
    for task in tasks:
        code(snapshot,'inspect',task)  # Apply the same fixed action and footprint validation.
        task_id=task.get('id')
        if not isinstance(task_id,str) or not task_id:
            raise ValueError('Every batch task requires a non-empty ID')
        if task_id in ids:
            raise ValueError('Batch task IDs must be unique')
        ids.append(task_id)
        safe_tasks.append({key:task[key] for key in ('id','action','kind','x','y','z','width','height')})
    payload={'save':snapshot['save'],'site':snapshot['site'],'mode':'inspect_batch','tasks':safe_tasks}
    return 'local p=require("json").decode('+lua_string(json.dumps(payload))+');\n'+SOURCE


def run(steward, snapshot, mode, task):
    output=steward._run('lua',code(snapshot,mode,task))
    if 'FACILITY_RESULT:' not in output:
        raise RuntimeError('No facility receipt; inspect the same target before retrying')
    return json.JSONDecoder().raw_decode(output.split('FACILITY_RESULT:',1)[1].lstrip())[0]


def inspect_many(steward, snapshot, tasks):
    """Inspect a bounded task list in one read-only DFHack call."""
    source=batch_code(snapshot,tasks)
    expected={task['id'] for task in tasks}
    output=steward._run('lua',source)
    if 'FACILITY_RESULT:' not in output:
        raise RuntimeError('No batch facility inspection receipt')
    payload=json.JSONDecoder().raw_decode(output.split('FACILITY_RESULT:',1)[1].lstrip())[0]
    if not isinstance(payload,dict) or payload.get('status')!='observed' or not isinstance(payload.get('results'),list):
        raise RuntimeError('Malformed batch facility inspection receipt')
    results={}
    for entry in payload['results']:
        if not isinstance(entry,dict) or not isinstance(entry.get('id'),str) or not isinstance(entry.get('result'),dict):
            raise RuntimeError('Malformed batch facility result')
        task_id=entry['id']
        if task_id not in expected or task_id in results:
            raise RuntimeError('Unknown or duplicate batch facility result')
        results[task_id]=entry['result']
    if results.keys()!=expected:
        raise RuntimeError('Missing batch facility result')
    return results


def choose(steward,tasks,context='starter shelter'):
    ids=[t['id'] for t in tasks]
    schema={'type':'object','additionalProperties':False,'required':['task_id','reason'],
        'properties':{'task_id':{'type':'string','enum':ids},'reason':{'type':'string'}}}
    response=steward.client().chat(model=steward.model,think=False,format=schema,
        options={'temperature':0,'num_predict':200},messages=[
            {'role':'system','content':'Choose one pending installation task to make the '+context+' usable. Ready means eligible to attempt, NOT already placed or usable. Describe your selection in future tense. Coordinates and prerequisites are supplied and checked by the controller. Do not invent success. Return task_id and reason only.'},
            {'role':'user','content':json.dumps(tasks)}])
    decision=json.loads(response.message.content)
    if not isinstance(decision,dict) or set(decision)!={'task_id','reason'} or decision['task_id'] not in ids or not isinstance(decision['reason'],str) or len(decision['reason'])>2000:
        raise ValueError('Invalid facility selection')
    # Free-form model explanations are not construction evidence. Keep emitted
    # events factual even if the model describes a proposed task as completed.
    decision['reason']='Selected pending installation '+decision['task_id']+'; execution and completion are not yet verified.'
    return decision


def step(controller,snapshot):
    excavation=controller.a.get('excavation',{})
    if not excavation.get('complete') or (ROOT/'autonomy-runtime'/'stop').exists(): return None
    tasks=starter_layout(excavation['plan'])
    memory=controller.a.setdefault('facilities',{})
    ready=[]
    results=inspect_many(controller.steward,snapshot,tasks)
    for task in tasks:
        # Re-observe completed facilities too: demolition must reopen the task.
        result=results[task['id']]
        old=memory.get(task['id'],{})
        if old.get('status') in {'intent','uncertain'} and result['status']=='ready':
            # No building found at this exact footprint; a previous placement did not persist.
            controller.loop.event('facility_reconciled_absent',task_id=task['id'])
        memory[task['id']]={**result,'kind':task['kind']}
        if result['status']=='ready': ready.append(task)
    controller.loop.save()
    if not ready or not controller.take_model_turn(): return None
    decision=choose(controller.steward,ready)
    task=next(t for t in ready if t['id']==decision['task_id'])
    controller.loop.event('ollama_facility_decision',decision=decision,dry_run=controller.dry_run)
    if controller.dry_run: return 'DRY RUN: Ollama selected '+task['id']+'; no placement.'
    if (ROOT/'autonomy-runtime'/'stop').exists(): return 'Stopped before facility placement.'
    memory[task['id']]={'status':'intent','kind':task['kind']}
    controller.loop.save()
    receipt=run(controller.steward,snapshot,'execute',task)
    memory[task['id']]={**receipt,'kind':task['kind']}
    controller.loop.save()
    controller.loop.event('facility_receipt',task_id=task['id'],receipt=receipt)
    return task['id']+': '+receipt['status']+'. Completion is checked on subsequent observations.'
