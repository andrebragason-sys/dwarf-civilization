"""Construct a checked barracks zone and verify reciprocal training assignment."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_administrators import pause_code
from fortress_facilities import run as facility_run
from barracks_layouts import barracks_task

SOURCE=(ROOT/'barracks_action.lua').read_text(encoding='utf-8')


def code(snapshot,node,entrance,mode='inspect',*,zone_id=None,allow_changes=False):
    barracks_task(node)
    if mode not in {'inspect','assign'}:raise ValueError('Unknown barracks operation')
    if not isinstance(entrance,dict) or set(entrance)!={'x','y','z'} or any(type(v) is not int or not 0<=v<10000 for v in entrance.values()):raise ValueError('Invalid entrance')
    p={'save':snapshot['save'],'site':snapshot['site'],'mode':mode,'bounds':node['room_bounds'],'squad_id':node['squad_id'],'entrance':entrance}
    if mode=='assign':
        if allow_changes is not True:raise ValueError('Barracks assignment disabled')
        if type(zone_id) is not int or zone_id<0:raise ValueError('Invalid zone ID')
        p.update(zone_id=zone_id,allow_changes=True)
    return 'local p=require("json").decode('+lua_string(json.dumps(p))+');\n'+SOURCE


def run(steward,snapshot,node,entrance,mode='inspect',**kwargs):
    output=steward._run('lua',code(snapshot,node,entrance,mode,**kwargs))
    if 'BARRACKS_RESULT:' not in output:raise RuntimeError('Missing barracks receipt; retain intent')
    return json.JSONDecoder().raw_decode(output.split('BARRACKS_RESULT:',1)[1].lstrip())[0]


def step(c,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    graph=c.a.get('expansion',{});records=c.a.setdefault('barracks',{})
    for node in graph.get('nodes',[]):
        if node.get('purpose')!='barracks' or node.get('status')!='complete':continue
        record=records.setdefault(node['id'],{})
        o=run(c.steward,snapshot,node,graph['entrance']);record['observation']=o
        if o.get('squad_exists') is False:record['status']='obsolete';c.loop.save();continue
        if o.get('existing_barracks'):record['status']='existing_barracks';c.loop.save();continue
        if not o.get('safe'):record['status']='blocked';c.loop.save();continue
        if o.get('assigned') and o.get('zone_id',-1)>=0:
            if record.get('assignment',{}).get('zone_id')==o['zone_id']:record['assignment']['status']='verified'
            record['status']='assignment_verified';c.loop.save();continue
        if record.get('assignment',{}).get('status') in {'intent','uncertain'}:c.loop.save();continue
        record['status']='zoned' if o['zone_id']>=0 else 'planned';c.loop.save()
        if snapshot.get('supplies',{}).get('DRINK',0)<max(2,snapshot['citizens']*2):continue
        task=barracks_task(node)
        action='assign' if o['zone_id']>=0 else 'create_zone'
        if action=='assign' and o.get('assignable') is not True:
            record['status']='awaiting_off_duty';c.loop.save();continue
        if action=='create_zone' and facility_run(c.steward,snapshot,'inspect',task).get('status')!='ready':continue
        if not c.take_model_turn():continue
        response=c.steward.client().chat(model=c.steward.model,think=False,
            format={'type':'object','required':['action'],'additionalProperties':False,'properties':{'action':{'type':'string','enum':[action,'wait']}}},
            options={'temperature':0,'num_predict':100},messages=[
                {'role':'system','content':'Choose the checked next barracks step or wait. The squad and fixed room were observed. Assignment enables training use only; it does not start a schedule or prove training occurred. Return action only.'},
                {'role':'user','content':json.dumps({'action':action,'squad_id':node['squad_id'],'zone_id':o['zone_id'],'task':task})}])
        d=json.loads(response.message.content)
        if not isinstance(d,dict) or set(d)!={'action'} or d['action'] not in {action,'wait'}:raise ValueError('Invalid barracks decision')
        if d['action']=='wait':return 'Ollama deferred barracks work.'
        c.loop.event('ollama_barracks_selection',action=action,squad_id=node['squad_id'],dry_run=c.dry_run)
        if c.dry_run:return 'DRY RUN: barracks '+action
        with c.steward.interface_lock:
            if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before barracks action.'
            if 'ADMIN_PAUSED' not in c.steward._run('lua',pause_code(snapshot)):raise RuntimeError('Barracks pause unverified')
            fresh=run(c.steward,snapshot,node,graph['entrance'])
            if not fresh.get('safe') or fresh.get('existing_barracks') or fresh.get('zone_id')!=o['zone_id']:return 'Barracks context changed; action withheld.'
            key='assignment' if action=='assign' else 'placement'
            operation={'status':'intent','zone_id':o['zone_id']};record[key]=operation;c.loop.save()
            try:
                receipt=(run(c.steward,snapshot,node,graph['entrance'],'assign',zone_id=o['zone_id'],allow_changes=True)
                         if action=='assign' else facility_run(c.steward,snapshot,'execute',task))
                operation['status']='blocked' if receipt.get('status')=='blocked' else 'uncertain';operation['receipt']=receipt
                checked=run(c.steward,snapshot,node,graph['entrance'])
                if checked.get('safe') and checked.get('assigned') and checked.get('zone_id',-1)>=0 and (action!='assign' or checked['zone_id']==o['zone_id']):
                    operation['status']='verified';record['status']='assignment_verified'
                elif action=='create_zone' and checked.get('safe') and checked.get('zone_id',-1)>=0:
                    operation['status']='zone_verified';record['status']='zoned'
            except Exception:
                operation['status']='uncertain';c.loop.save();raise
            c.loop.save();return 'Barracks '+operation['status']+'; training activity is not yet verified.'
    return None
