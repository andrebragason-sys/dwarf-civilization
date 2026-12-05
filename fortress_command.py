"""First commander appointment through vanilla UI, with independent squad-link evidence."""
import copy
from fortress_ai import ROOT
from fortress_military import run as census
from fortress_administrators import pause_code
from fortress_ui import run as ui_run, inspect_candidates, choose_candidate, close_inspection


def commander_vacancy(observation):
    assignments=[a for a in observation.get('command_assignments',[]) if a['role']=='MILITIA_COMMANDER']
    if len(assignments)!=1 or assignments[0]['unit_id']!=-1:return None
    if assignments[0]['squad_id']>=0:
        squad=next((s for s in observation['squads'] if s['id']==assignments[0]['squad_id']),None)
        if not squad or squad['members'] or squad.get('membership_unresolved') or squad.get('direct_orders')!=0 or squad.get('schedule_known') is not True or squad.get('training_months'):
            return None
    # Only an empty off-duty squad can be linked by the native appointment.
    return assignments[0]


def workforce_ready(observation):
    population=min(observation.get('adults',0),observation['citizens'])
    if population<8 or observation['drink']<max(30,observation['citizens']*10):return False
    if any(s.get('membership_unresolved') for s in observation['squads']):return False
    return sum(len(s['members']) for s in observation['squads'])+1<=population//4


def filtered_chooser(chooser,observation):
    allowed={c['id'] for c in observation['candidates']}-set(observation['protected_ids'])
    result=copy.deepcopy(chooser)
    admin=result.setdefault('administrator',{})
    admin['candidates']=[c for c in admin.get('candidates',[]) if c['unit_id'] in allowed]
    return result


def reconcile(record,observation):
    if not record:return
    assignment=next((a for a in observation.get('command_assignments',[]) if a['id']==record['assignment_id'] and a['role']=='MILITIA_COMMANDER'),None)
    if not assignment:return
    if assignment['unit_id']==-1:return
    if assignment['unit_id']!=record['unit_id']:
        record['status']='superseded';return
    record.update(status='role_only',squad_id=assignment['squad_id'])
    for squad in observation['squads']:
        if squad['id']!=assignment['squad_id'] or squad.get('leader_assignment')!=assignment['id'] or squad.get('membership_unresolved'):continue
        if any(m['unit_id']==record['unit_id'] and m['position']==0 for m in squad['members']):
            record['status']='verified'
            record['evidence']='Role holder, assignment squad link and actual position-zero membership agree.'


def step(controller,snapshot):
    if 'versions' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=controller.a.setdefault('command',{})
    observed=census(controller.steward,snapshot)
    memory['observation']=observed
    record=memory.get('appointment',{})
    reconcile(record,observed);controller.loop.save()
    if record.get('status') in {'intent','uncertain','role_only'}:
        return 'Commander '+record['status']+'; verifying role and squad linkage without repeating appointment.'
    if controller.a.get('deep_city',{}).get('started') is not True:return None
    vacancy=commander_vacancy(observed)
    if not vacancy or not workforce_ready(observed):return None
    if controller.dry_run:return 'DRY RUN: commander vacancy observed; native menu input suppressed.'
    if not controller.take_model_turn():return None
    steward=controller.steward
    with steward.interface_lock:
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before commander inspection.'
        if set(ui_run(steward,snapshot).get('focus',[]))!={'dwarfmode/Default'}:
            return 'Commander inspection waiting for the main game window.'
        if 'ADMIN_PAUSED' not in steward._run('lua',pause_code(snapshot)):raise RuntimeError('Commander pause not verified')
        try:
            chooser=inspect_candidates(steward,snapshot,'MILITIA_COMMANDER')
            fresh=census(steward,snapshot)
            if commander_vacancy(fresh)!=vacancy or not workforce_ready(fresh):return 'Commander context changed; appointment withheld.'
            chooser=filtered_chooser(chooser,fresh)
            if not chooser['administrator']['candidates']:return 'No visible unprotected commander candidate.'
            choice=choose_candidate(steward,chooser)
            controller.loop.event('ollama_commander_selection',unit_id=choice['unit_id'],status='selected_not_appointed')
            if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before commander appointment.'
            current=ui_run(steward,snapshot)
            current_census=census(steward,snapshot)
            if commander_vacancy(current_census)!=vacancy or not workforce_ready(current_census):return 'Commander context changed; appointment withheld.'
            visible=filtered_chooser(current,current_census).get('administrator',{})
            if visible.get('role')!='MILITIA_COMMANDER' or choice['unit_id'] not in [c['unit_id'] for c in visible.get('candidates',[])]:
                return 'Commander candidate changed; appointment withheld.'
            record={'assignment_id':vacancy['id'],'unit_id':choice['unit_id'],'status':'intent'}
            memory['appointment']=record;controller.loop.save()
            try:
                receipt=ui_run(steward,snapshot,'appoint',signature=current['signature'],role='MILITIA_COMMANDER',unit_id=choice['unit_id'],allow_appointments=True)
                record['status']='blocked' if receipt.get('status')=='blocked' else 'uncertain'
                record['receipt']=receipt
                reconcile(record,census(steward,snapshot))
            except Exception:
                record['status']='uncertain';controller.loop.save();raise
            controller.loop.save()
        finally:
            try:close_inspection(steward,snapshot)
            except Exception as exc:controller.loop.event('commander_cleanup_pending',error=str(exc))
    return 'Commander '+record['status']+'. This is not equipment or training acceptance.'
