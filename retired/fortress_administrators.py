"""Persistent, model-selected replacement of vacant manager/bookkeeper posts."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string
from fortress_ui import run,inspect_candidates,choose_candidate,close_inspection

ROLES=('MANAGER','BOOKKEEPER')


def pause_code(snapshot):
    payload=lua_string(json.dumps({'save':snapshot['save'],'site':snapshot['site']}))
    return '''local p=require('json').decode('''+payload+''');
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end;
df.global.pause_state=true;print('ADMIN_PAUSED');'''


def reconcile(records,holders):
    for role,record in records.items():
        if role not in ROLES or record.get('status') not in {'intent','uncertain'}:continue
        ids=holders.get(role,[])
        if record.get('unit_id') in ids:
            record.update(status='verified',evidence='Requested unit observed holding the role')
        elif ids:
            record.update(status='superseded',evidence='Another holder observed; do not overwrite')


def step(controller,snapshot):
    if 'administrator_roles' not in snapshot or (ROOT/'autonomy-runtime'/'stop').exists():return None
    memory=controller.a.setdefault('administrators',{})
    reconcile(memory,snapshot['administrator_roles'])
    controller.loop.save()
    vacancies=[r for r in ROLES if not snapshot['administrator_roles'].get(r)]
    if not vacancies:return None
    available=[r for r in vacancies if memory.get(r,{}).get('status') not in {'intent','uncertain'}]
    if not available:return 'Administrator outcome unresolved; verifying role holders without repeating an appointment.'
    role=available[0]
    if controller.dry_run:return 'DRY RUN: '+role+' is vacant; menu navigation and appointments suppressed.'
    if not controller.take_model_turn():return None
    steward=controller.steward
    # The monitor shares this lock. It cannot close this menu or unpause the
    # game while the model is considering an administrator candidate.
    with steward.interface_lock:
        if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before administrator inspection.'
        ui=run(steward,snapshot)
        reconcile(memory,ui['appointments'])
        if ui['appointments'].get(role):
            controller.loop.save();return 'Administrator role was filled before inspection; retained its holder.'
        if set(ui.get('focus',[]))!={'dwarfmode/Default'}:
            return 'Administrator recovery waiting: another game window is open.'
        if not ui['paused']:
            if 'ADMIN_PAUSED' not in steward._run('lua',pause_code(snapshot)):
                raise RuntimeError('Management pause not verified')
        try:
            chooser=inspect_candidates(steward,snapshot,role)
            decision=choose_candidate(steward,chooser)
            controller.loop.event('ollama_administrator_decision',role=role,decision=decision)
            if (ROOT/'autonomy-runtime'/'stop').exists():return 'Stopped before administrator appointment.'
            # Inference may take minutes. Never submit against its old frame.
            fresh=run(steward,snapshot)
            if fresh.get('administrator',{}).get('role')!=role:
                return 'Administrator chooser changed; no appointment sent.'
            candidates=fresh['administrator'].get('candidates',[])
            if decision['unit_id'] not in [c['unit_id'] for c in candidates]:
                return 'Chosen candidate is no longer visible; no appointment sent.'
            record={'status':'intent','unit_id':decision['unit_id'],'year':snapshot['year'],'tick':snapshot['tick']}
            memory[role]=record;controller.loop.save()
            try:
                receipt=run(steward,snapshot,'appoint',signature=fresh['signature'],role=role,
                            unit_id=decision['unit_id'],allow_appointments=True)
            except Exception:
                record['status']='uncertain';controller.loop.save();raise
            if receipt.get('status') not in {'verified','blocked','uncertain'}:
                record['status']='uncertain';controller.loop.save()
                raise RuntimeError('Unrecognized appointment receipt')
            record.update(status=receipt['status'],receipt=receipt)
            controller.loop.save()
            # A separate read confirms the role holder, including delayed UI input.
            observed=run(steward,snapshot)
            if decision['unit_id'] in observed['appointments'].get(role,[]):
                record.update(status='verified',evidence='Role holder confirmed in a separate observation')
            elif record['status']=='verified':record['status']='uncertain'
            controller.loop.save();controller.loop.event('administrator_receipt',role=role,record=record)
        finally:
            try:
                final=close_inspection(steward,snapshot)
                if isinstance(final,dict) and isinstance(final.get('appointments'),dict):
                    reconcile(memory,final['appointments'])
                    controller.loop.save()
                    controller.loop.event('administrator_post_cleanup_observation',roles=final['appointments'])
            except Exception as exc:controller.loop.event('administrator_cleanup_pending',error=str(exc))
        return 'Administrator '+role+': '+memory[role]['status']+'.'
