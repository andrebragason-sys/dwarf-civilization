"""Small, persistent starter actions, with native precondition checks and no LLM code."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string

SOURCE = (ROOT / 'lua' / 'starter_action.lua').read_text(encoding='utf-8')


def action_code(snapshot, action, pos):
    if action not in {'tree', 'carpenter', 'fishery'}:
        raise ValueError('Unsupported starter action')
    if any(type(pos.get(k)) is not int or not 0 <= pos[k] < 10000 for k in ('x', 'y', 'z')):
        raise ValueError('Invalid surveyed position')
    p = {k: pos[k] for k in ('x', 'y', 'z')}
    p.update(save=snapshot['save'], site=snapshot['site'], action=action)
    return 'local p=require("json").decode(' + lua_string(json.dumps(p)) + ');\n' + SOURCE


def step(controller, snapshot):
    survey = controller.a.get('survey', {})
    if controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    history = controller.a.setdefault('starter_actions', [])
    # Outcomes survive restart. Never replace an uncertain command with a new target.
    if any(a['status'] in {'intent', 'unverified'} for a in history):
        return None
    trees = [a for a in history if a['action'] == 'tree']
    used = {(a['pos']['x'], a['pos']['y'], a['pos']['z']) for a in trees}
    candidates = [p for p in survey.get('tree_candidates', []) if (p['x'], p['y'], p['z']) not in used]
    action = pos = None
    if len(trees) < 3 and snapshot['inventory'].get('WOOD', 0) < 20 and candidates:
        action, pos = 'tree', candidates[0]
    else:
        done = {a['action'] for a in history}
        options = survey.get('workshop_candidates', [])
        # Workshops belong in the underground core; the surface only when it has no site.
        if options and snapshot.get('surface_workshops'):
            if 'carpenter' not in done and not snapshot['workshops'].get('Carpenters'):
                action, pos = 'carpenter', options[0]
            elif 'fishery' not in done and snapshot.get('supplies', {}).get('FISH_RAW', 0) > 10 and not snapshot['workshops'].get('Fishery'):
                action, pos = 'fishery', options[0]
    if action is None:
        return None
    code = action_code(snapshot, action, pos)
    record = {'action': action, 'pos': pos, 'status': 'intent'}
    history.append(record)
    controller.loop.save()
    controller.loop.event('starter_intent', action=record)
    output = controller.steward._run('lua', code)
    if 'STARTER_RESULT:' not in output:
        raise RuntimeError('Starter action outcome uncertain; preserved intent, no blind retry')
    receipt = json.JSONDecoder().raw_decode(output.split('STARTER_RESULT:', 1)[1].lstrip())[0]
    if receipt.get('status') not in {'blocked', 'designated', 'exists', 'queued', 'unverified'}:
        raise RuntimeError('Unrecognized starter receipt; intent retained')
    record.update(status=receipt['status'], receipt=receipt)
    controller.a['survey_at'] = 0  # refresh after each action; no overlapping stale workshop sites
    controller.loop.save()
    controller.loop.event('starter_receipt', action=action, receipt=receipt)
    return f"Starter {action}: {receipt['status']}. Designation/placement is not completed work."
