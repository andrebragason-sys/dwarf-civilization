"""Persistent same-level expansion graph with host-owned geometry and model choices."""
import json
import time
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from excavation_layouts import build_block,candidates

SOURCE=(ROOT/'lua' / 'expansion_action.lua').read_text(encoding='utf-8')


def canonical(block):
    if not isinstance(block,dict) or not {'access','direction','length','room_width','room_depth'}<=set(block):
        raise ValueError('Missing expansion geometry')
    rebuilt=build_block(block['access'],block['direction'],length=block['length'],
                        room_width=block['room_width'],room_depth=block['room_depth'])
    if any(block.get(k)!=v for k,v in rebuilt.items() if k!='id'):
        raise ValueError('Expansion geometry was altered')
    return rebuilt


def code(snapshot,mode,block,entrance):
    if mode not in {'inspect','designate'}:raise ValueError('Unknown expansion operation')
    block=canonical(block)
    if not isinstance(entrance,dict) or set(entrance)!={'x','y','z'} or any(
        type(v) is not int or not 0<=v<10000 for v in entrance.values()):raise ValueError('Invalid entrance')
    if block['access']['z']!=entrance['z']-1 or any(
        abs(q['x']-entrance['x'])>60 or abs(q['y']-entrance['y'])>60 for q in block['targets']):
        raise ValueError('Outside shallow expansion envelope')
    p={'save':snapshot['save'],'site':snapshot['site'],'mode':mode,'block':block,'entrance':entrance}
    return 'local p=require("json").decode('+lua_string(json.dumps(p))+');\n'+SOURCE


def run(steward,snapshot,mode,block,entrance):
    output=steward._run('lua',code(snapshot,mode,block,entrance))
    if 'EXPANSION_RESULT:' not in output:raise RuntimeError('Expansion receipt missing; retain original block')
    return json.JSONDecoder().raw_decode(output.split('EXPANSION_RESULT:',1)[1].lstrip())[0]


def seed(starter):
    p=starter['plan']
    return {'entrance':{k:p[k] for k in ('x','y','z')},'nodes':[
        {'id':'starter','status':'complete','room_bounds':{'x1':p['x']-1,'x2':p['x']+3,
         'y1':p['y']+7,'y2':p['y']+11,'z':p['z']-1}}]}


def positions(block):
    return {(q['x'],q['y'],q['z']) for q in block['targets']}


def available_blocks(graph):
    reserved=set()
    for node in graph['nodes']:
        if 'block' in node:reserved.update(positions(node['block']))
    options=[]
    for node in reversed(graph['nodes']):
        if node['status']!='complete':continue
        for block in candidates(node['room_bounds']):
            if positions(block)&reserved:continue
            options.append({'id':node['id']+':'+block['direction'],'parent':node['id'],'block':block})
        if len(options)>=8:break
    return options[:8]


def room_demand(graph,snapshot):
    """One office per distinct administrator, even when they hold both posts."""
    if 'owned_offices' in snapshot and 'administrator_roles' in snapshot:
        owned={o['unit_id'] for o in snapshot['owned_offices']}
        reserved={n['office_for'] for n in graph['nodes'] if n.get('purpose')=='office'}
        holders={i for role in ('MANAGER','BOOKKEEPER') for i in snapshot['administrator_roles'].get(role,[])}
        missing=sorted(holders-owned-reserved)
        if missing:return {'purpose':'office','office_for':missing[0]}
    reserved={n['squad_id'] for n in graph['nodes'] if n.get('purpose')=='barracks'}
    for squad in sorted(snapshot.get('military_squads',[]),key=lambda s:s['id']):
        if squad['members']>0 and squad.get('leader_present') is True and not squad['training_room_assigned'] and squad['id'] not in reserved:
            return {'purpose':'barracks','squad_id':squad['id']}
    bedrooms=sum(n['id']!='starter' and n.get('purpose','bedroom')=='bedroom' for n in graph['nodes'])
    if bedrooms<min(20,max(1,snapshot['citizens'])):return {'purpose':'bedroom'}
    return None


def step(controller,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    starter=controller.a.get('excavation',{})
    if not starter.get('complete'):return None
    graph=controller.a.setdefault('expansion',seed(starter))
    active=next((n for n in graph['nodes'] if n['status']!='complete'),None)
    if active:
        # A held room is looked at again once a game day, and told only when its reason changes
        # (0.100.15: it was re-inspected and told on every cycle, 60 lines in half an hour).
        now=snapshot['year']*403200+snapshot['tick']
        if active['status']=='blocked' and 0<=now-active.get('held_checked',-10**9)<1200:return None
        state=run(controller.steward,snapshot,'inspect',active['block'],graph['entrance'])
        active['observation']=state;controller.loop.save()
        if state['status']=='complete':
            active.update(status='complete',room_bounds=active['block']['room_bounds'])
            controller.loop.save()
            return 'Expansion excavated and connected; furnishing and room function are not yet verified.'
        if state['status']=='blocked':
            told=active.get('status')=='blocked' and active.get('held_reason')==state['reason']
            active.update(status='blocked',held_checked=now,held_reason=state['reason']);controller.loop.save()
            return None if told else 'Expansion held at original footprint: '+state['reason']
        tick=(snapshot['year'],snapshot['tick'])
        if active.get('last_complete')!=state['complete']:
            active.update(last_complete=state['complete'],last_progress=list(tick))
        last=active.get('last_progress',list(tick))
        if tick<tuple(last):
            active['status']='stalled';controller.loop.save()
            return 'Expansion timeline moved backwards; designation withheld pending state review.'
        if tick[0]!=last[0] or tick[1]-last[1]>=3600:
            active['status']='stalled';controller.loop.save()
            return 'Expansion stalled; inspect miners, tools and access before further designation.'
        controller.loop.save()
        # Inspection continues during shortages, but no new work is submitted.
        if controller.dry_run or snapshot.get('supplies',{}).get('DRINK',0)<max(2,snapshot['citizens']*2):
            return 'Expansion inspected; designation deferred.'
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before expansion.'
        receipt=run(controller.steward,snapshot,'designate',active['block'],graph['entrance'])
        active.update(status=receipt['status'],receipt=receipt);controller.loop.save()
        return 'Expansion '+receipt['status']+'; excavation is not furnishing.'
    # Stabilize the starter before reserving an additional private bedroom.
    if snapshot.get('supplies',{}).get('DRINK',0)<max(30,snapshot['citizens']*10):return None
    if snapshot.get('installed',{}).get('Bed',0)<snapshot['citizens']:return None
    # Furnish and assign each new bedroom before opening another excavation.
    if any(n.get('purpose','bedroom')=='bedroom' and
           controller.a.get('bedrooms',{}).get(n['id'],{}).get('status')!='verified'
           for n in graph['nodes'] if n['id']!='starter'):return None
    if any(n.get('purpose')=='office' and controller.a.get('offices',{}).get(n['id'],{}).get('status') not in
           {'verified','obsolete','existing_office'} for n in graph['nodes']):return None
    demand=room_demand(graph,snapshot)
    if any(n.get('purpose')=='barracks' and controller.a.get('barracks',{}).get(n['id'],{}).get('status') not in
           {'assignment_verified','obsolete','existing_barracks'} for n in graph['nodes']):return None
    if demand is None or len(graph['nodes'])-1>=24 or time.time()<graph.get('retry_at',0):return None
    graph['retry_at']=time.time()+300;controller.loop.save()
    options=[];rejections=[]
    for option in available_blocks(graph):
        try:code(snapshot,'inspect',option['block'],graph['entrance'])
        except ValueError:continue
        state=run(controller.steward,snapshot,'inspect',option['block'],graph['entrance'])
        if state['status']=='in_progress' and state['complete']==0:options.append(option)
        else:rejections.append({'id':option['id'],'reason':state.get('reason',state['status'])})
    graph['rejections']=rejections;controller.loop.save()
    if not options or not controller.take_model_turn():return None
    schema={'type':'object','additionalProperties':False,'required':['plan_id','reason'],
        'properties':{'plan_id':{'type':'string','enum':[o['id'] for o in options]+['wait']},'reason':{'type':'string'}}}
    response=controller.steward.client().chat(model=controller.steward.model,think=False,format=schema,
        options={'temperature':0,'num_predict':220},messages=[
        {'role':'system','content':'Choose a screened shallow expansion for the supplied room demand or wait. Preserve the starter while building one usable room at a time. Every option adds a three-wide corridor and a room, corridor first. Furnishing and ownership happen later and require verification. Only the listed IDs are available; never invent coordinates or claim furnished rooms. Office demand is for the observed administrator. This is not a deep-city or aquifer capability.'},
        {'role':'user','content':json.dumps({'plans':options,'demand':demand,'citizens':snapshot['citizens'],'rejections':rejections})}])
    choice=json.loads(response.message.content)
    if not isinstance(choice,dict) or set(choice)!={'plan_id','reason'} or not isinstance(choice['reason'],str) or len(choice['reason'])>2000:
        raise ValueError('Invalid expansion decision')
    if choice['plan_id']=='wait':return 'Ollama deferred room expansion: '+choice['reason']
    option=next((o for o in options if o['id']==choice['plan_id']),None)
    if option is None:raise ValueError('Unsurveyed expansion selection')
    controller.loop.event('ollama_expansion_decision',decision=choice,dry_run=controller.dry_run)
    if controller.dry_run:return 'DRY RUN: expansion selected; no designations.'
    if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before expansion intent.'
    graph['nodes'].append({**option,'status':'intent',**demand})
    controller.loop.save()
    return 'Expansion intent saved; next inspection rechecks safety before corridor designation.'
