"""War and hunting animals (0.100.323; owner 2026-12-21 10:06, "implement everything that is left": dog training).

The fort keeps a pack of trained dogs: war dogs (more aggressive, they fight beside the dwarves and can follow a soldier)
and hunting dogs. lua/training.lua puts grown tame animals down for training as the player does on the Pets/Livestock
screen (any trainer); the dwarves with the animal training labor train them in an animal training zone. One war dog for
every ten citizens (at least six) and four hunting dogs are kept, four new assignments at most a pass, checked every ten
game days.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now, idle

SOURCE = (ROOT / 'lua' / 'training.lua').read_text(encoding='utf-8')
EVERY = 12000      # Ten game days, in ticks.
HUNT = 4


def war_wanted(citizens):
    return max(6, (citizens or 0) // 10)


def run(steward, snapshot, payload):
    from fortress_autonomy import lua_string
    payload = dict(payload, save=snapshot['save'], site=snapshot['site'])
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'TRAINING_RESULT:' not in output:
        raise RuntimeError('No animal training receipt')
    result = json.JSONDecoder().raw_decode(output.split('TRAINING_RESULT:', 1)[1].lstrip())[0]
    if result.get('added') == {}:
        result['added'] = []
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('training', {})
    now = game_now(snapshot)
    if idle(controller) or now is None or now - (memory.get('at') or -EVERY) < EVERY:
        return None
    payload = {'war': war_wanted(snapshot.get('citizens')), 'hunt': HUNT, 'most': 4,
               'act': not getattr(controller, 'dry_run', False)}
    try:
        result = run(controller.steward, snapshot, payload)
    except Exception as exc:
        controller.loop.event('animal_training_failed', error=str(exc)[:300])
        memory['at'] = now
        return None
    memory.update(at=now, last={k: result.get(k) for k in ('war', 'hunt', 'war_training', 'hunt_training', 'candidates',
                                                           'zones', 'trainers')})
    added = result.get('added') or []
    if not added:
        if not result.get('zones') and not memory.get('told_zone'):
            memory['told_zone'] = True
            return 'Animals: no animal training zone, so no dog can be trained for war or hunting.'
        return None
    war = sum(1 for a in added if a.get('kind') == 'war')
    controller.loop.event('animals_to_train', war=war, hunt=len(added) - war, trained_war=result.get('war'),
                          trained_hunt=result.get('hunt'))
    controller.loop.save()
    return 'Animals: %d put down for war training and %d for hunting (%d war and %d hunting animals trained so far).' % (
        war, len(added) - war, result.get('war') or 0, result.get('hunt') or 0)
