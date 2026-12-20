"""Model-selected, staged shallow farming beside the starter room."""
import json
import time
from fortress_ai import ROOT
from fortress_autonomy import lua_string

SOURCE=(ROOT/'lua' / 'farm_annex.lua').read_text(encoding='utf-8')
ACTIONS={'dig_annex','build_plot','manage_crops'}


def code(snapshot,plan,side,mode='inspect',action=''):
    if side not in {'east','west','south'} or mode not in {'inspect','execute'}:
        raise ValueError('Invalid farm annex operation')
    if mode=='execute' and action not in ACTIONS:raise ValueError('Invalid annex action')
    if any(type(plan.get(k)) is not int or not 1<=plan[k]<10000 for k in ('x','y','z')):
        raise ValueError('Invalid starter anchor')
    payload={'save':snapshot['save'],'site':snapshot['site'],'plan':{k:plan[k] for k in ('x','y','z')},
             'side':side,'mode':mode,'action':action}
    return 'local p=require("json").decode('+lua_string(json.dumps(payload))+');\n'+SOURCE


def run(steward,snapshot,plan,side,mode='inspect',action=''):
    output=steward._run('lua',code(snapshot,plan,side,mode,action))
    if 'FARM_ANNEX_RESULT:' not in output:
        raise RuntimeError('No farm annex receipt; inspect the same footprint before retrying')
    result=json.JSONDecoder().raw_decode(output.split('FARM_ANNEX_RESULT:',1)[1].lstrip())[0]
    if not isinstance(result,dict) or 'status' not in result:raise ValueError('Invalid annex receipt')
    return result


def step(controller,snapshot):
    excavation=controller.a.get('excavation',{})
    if not excavation.get('complete') or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=controller.a.setdefault('farm_annex',{})
    sides=[memory['side']] if memory.get('side') else ['east','west','south']
    observations={side:run(controller.steward,snapshot,excavation['plan'],side) for side in sides}
    memory['observations']=observations
    choices=[]
    for side,state in observations.items():
        for action in state.get('choices',[]):
            if action not in ACTIONS:raise ValueError('Unknown native annex choice')
            if action=='manage_crops' and time.time()<memory.get('retry_at',0):continue
            # Configuration is idempotent, but a lost receipt must be checked.
            if memory.get('uncertain') and memory.get('action')==action:
                continue
            choices.append({'id':side+':'+action,'side':side,'action':action})
    if memory.get('uncertain'):
        state=observations[memory['side']]
        action=memory.get('action')
        observed=(action=='dig_annex' and (state.get('designated',0)>0 or state.get('complete')==10)) or (
            action=='build_plot' and state.get('farm_id') is not None) or (
            action=='manage_crops' and state.get('autofarm_enabled') and
            isinstance(state.get('crops'),dict) and state.get('crop_index') in state['crops'].values())
        if observed:
            memory['uncertain']=False
            controller.loop.event('farm_annex_reconciled',action=action,evidence=state)
    controller.loop.save()
    if not choices or not controller.take_model_turn():return None
    ids=[c['id'] for c in choices]
    schema={'type':'object','additionalProperties':False,'required':['task_id','reason'],
            'properties':{'task_id':{'type':'string','enum':ids},'reason':{'type':'string'}}}
    response=controller.steward.client().chat(model=controller.steward.model,think=False,format=schema,
        options={'temperature':0,'num_predict':200},messages=[
            {'role':'system','content':'Choose one checked shallow farm task to establish a plump-helmet brewing supply. Digging, plot construction, crop assignment and harvest are distinct stages. Never claim harvest from a queued job. Select only an offered task ID.'},
            {'role':'user','content':json.dumps({'choices':choices,'observations':observations})}])
    decision=json.loads(response.message.content)
    if not isinstance(decision,dict) or set(decision)!={'task_id','reason'} or decision['task_id'] not in ids or not isinstance(decision['reason'],str) or len(decision['reason'])>2000:
        raise ValueError('Invalid annex decision')
    selected=next(c for c in choices if c['id']==decision['task_id'])
    controller.loop.event('ollama_farm_annex_decision',decision=decision,dry_run=controller.dry_run)
    if controller.dry_run:return 'DRY RUN: '+decision['task_id']+'; no farm changes.'
    if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before farm action.'
    memory.update(side=selected['side'],action=selected['action'],uncertain=True)
    controller.loop.save()
    receipt=run(controller.steward,snapshot,excavation['plan'],selected['side'],'execute',selected['action'])
    memory.update(receipt=receipt,uncertain=receipt['status']=='uncertain')
    if selected['action']=='manage_crops':memory['retry_at']=time.time()+300
    controller.loop.save();controller.loop.event('farm_annex_receipt',receipt=receipt)
    return 'Farm annex '+selected['action']+': '+receipt['status']+'. Harvest remains to be observed.'
