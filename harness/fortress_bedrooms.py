"""Expansion bedrooms: furniture, zoning, and ownership have separate evidence."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_facilities import inspect_many,run as facility_run,choose
from bedroom_layouts import bedroom_tasks

SOURCE=(ROOT/'lua' / 'bedroom_action.lua').read_text(encoding='utf-8')


def code(snapshot,node,entrance,mode='inspect',*,zone_id=None,unit_id=None,allow_changes=False):
    tasks=bedroom_tasks(node)
    if mode not in {'inspect','assign'}:raise ValueError('Unknown bedroom operation')
    if not isinstance(entrance,dict) or set(entrance)!={'x','y','z'} or any(type(v) is not int or not 0<=v<10000 for v in entrance.values()):
        raise ValueError('Invalid recorded entrance')
    p={'save':snapshot['save'],'site':snapshot['site'],'mode':mode,'bounds':node['room_bounds'],'tasks':tasks,'entrance':entrance}
    if mode=='assign':
        if allow_changes is not True:raise ValueError('Bedroom assignment disabled')
        if any(type(v) is not int or v<0 for v in (zone_id,unit_id)):raise ValueError('Invalid bedroom or citizen ID')
        p.update(zone_id=zone_id,unit_id=unit_id,allow_changes=True)
    return 'local p=require("json").decode('+lua_string(json.dumps(p))+');\n'+SOURCE


def run(steward,snapshot,node,entrance,mode='inspect',**kwargs):
    output=steward._run('lua',code(snapshot,node,entrance,mode,**kwargs))
    if 'BEDROOM_RESULT:' not in output:raise RuntimeError('Missing bedroom receipt; retain intent')
    result=json.JSONDecoder().raw_decode(output.split('BEDROOM_RESULT:',1)[1].lstrip())[0]
    if result.get('candidates')=={}:result['candidates']=[]
    return result


def ready_tasks(tasks,observations,room):
    if not room.get('safe'):return []
    furniture=[t for t in tasks if t['action']=='place_furniture']
    if not room.get('furnished'):
        return [t for t in furniture if observations[t['id']]['status']=='ready']
    return [t for t in tasks if t['action']=='create_zone' and observations[t['id']]['status']=='ready']


def step(controller,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    graph=controller.a.get('expansion',{})
    nodes=[n for n in graph.get('nodes',[]) if n['id']!='starter' and n['status']=='complete' and n.get('purpose','bedroom')=='bedroom']
    memory=controller.a.setdefault('bedrooms',{})
    for node in nodes:
        record=memory.setdefault(node['id'],{})
        room=run(controller.steward,snapshot,node,graph['entrance'])
        record['observation']=room
        if not room.get('safe'):
            record['status']='blocked';controller.loop.save();continue
        owner=room.get('owner_id',-1)
        if owner!=-1:
            intended=record.get('assignment',{})
            record['status']='verified' if (room.get('furnished') and room.get('owner_current_citizen') is True and intended.get('unit_id')==owner and intended.get('zone_id')==room.get('zone_id')) else 'existing_owner'
            if record['status']=='verified':intended['status']='verified'
            controller.loop.save();continue
        if record.get('assignment',{}).get('status') in {'intent','uncertain'}:
            controller.loop.save();continue  # Missing receipt is not proof no assignment occurred.
        tasks=bedroom_tasks(node)
        states=inspect_many(controller.steward,snapshot,tasks)
        record.update(facilities=states,status='zoned' if room.get('zone_id',-1)>=0 else 'furnished' if room.get('furnished') else 'furnishing')
        controller.loop.save()
        if snapshot.get('supplies',{}).get('DRINK',0)<max(2,snapshot['citizens']*2):continue
        ready=ready_tasks(tasks,states,room)
        if ready and controller.take_model_turn():
            decision=choose(controller.steward,ready,context='private bedroom with a bed, chest and cabinet')
            task=next(t for t in ready if t['id']==decision['task_id'])
            controller.loop.event('ollama_bedroom_furnishing',decision=decision,dry_run=controller.dry_run)
            if controller.dry_run:return 'DRY RUN: bedroom furnishing '+task['id']
            if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before bedroom furnishing.'
            # Recheck room context after inference; preserve overlapping zones and edits.
            fresh=run(controller.steward,snapshot,node,graph['entrance'])
            if not fresh.get('safe') or fresh.get('owner_id',-1)!=-1:return 'Bedroom context changed; placement withheld.'
            if task['action']=='create_zone' and not fresh.get('furnished'):
                return 'Bedroom furniture changed; zoning withheld.'
            record['placement']={'task_id':task['id'],'status':'intent'};controller.loop.save()
            receipt=facility_run(controller.steward,snapshot,'execute',task)
            record['placement'].update(status=receipt['status'],receipt=receipt);controller.loop.save()
            return 'Bedroom '+task['kind']+': '+receipt['status']
        candidates=room.get('candidates',[])
        if not room.get('ready_to_assign') or not candidates or not controller.take_model_turn():continue
        ids=[c['id'] for c in candidates]
        schema={'type':'object','additionalProperties':False,'required':['unit_id','reason'],'properties':{
            'unit_id':{'type':'integer','enum':ids},'reason':{'type':'string'}}}
        response=controller.steward.client().chat(model=controller.steward.model,think=False,format=schema,
            options={'temperature':0,'num_predict':180},messages=[
                {'role':'system','content':'All listed citizens lack a personally assigned bedroom. No evidence ranks their needs. Select the smallest listed unit_id as a neutral tie-break, not as evidence of greater need. Explain only that this citizen lacks an assigned bedroom and was selected by the tie-break. Do not invent personal circumstances, occupations, relationships, comfort or health needs. Return unit_id and reason.'},
                {'role':'user','content':json.dumps({'candidates':[{'id':i} for i in ids],'room_id':room['zone_id']})}])
        choice=json.loads(response.message.content)
        if not isinstance(choice,dict) or set(choice)!={'unit_id','reason'} or type(choice['unit_id']) is not int or choice['unit_id'] not in ids or not isinstance(choice['reason'],str) or len(choice['reason'])>2000:
            raise ValueError('Invalid bedroom owner decision')
        if choice['unit_id']!=min(ids):raise ValueError('Bedroom decision ignored neutral tie-break')
        controller.loop.event('ollama_bedroom_assignment',decision=choice,dry_run=controller.dry_run)
        if controller.dry_run:return 'DRY RUN: assign furnished bedroom.'
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before bedroom assignment.'
        assignment={'status':'intent','unit_id':choice['unit_id'],'zone_id':room['zone_id']}
        record['assignment']=assignment;controller.loop.save()
        try:
            receipt=run(controller.steward,snapshot,node,graph['entrance'],'assign',
                        zone_id=room['zone_id'],unit_id=choice['unit_id'],allow_changes=True)
            assignment['status']='blocked' if receipt.get('status')=='blocked' else 'uncertain'
            fresh=run(controller.steward,snapshot,node,graph['entrance'])
            if fresh.get('safe') and fresh.get('furnished') and fresh.get('owner_current_citizen') is True and fresh.get('owner_id')==choice['unit_id'] and fresh.get('zone_id')==room['zone_id']:
                assignment['status']='verified';record['status']='verified'
            assignment['receipt']=receipt
        except Exception:
            assignment['status']='uncertain';controller.loop.save();raise
        controller.loop.save()
        return 'Bedroom assignment: '+assignment['status']
    return None
