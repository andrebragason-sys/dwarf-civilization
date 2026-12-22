"""A trained stand-in for every key job (0.100.368; owner 2026-12-22 10:09: "implement number 9, this should happen after
fort is larger than 60 citizens").

Brassvessels, 177 adults: one dwarf could diagnose, one could smelt, the best mechanic was a novice and nobody could
appraise. Everybody had every craft labour on, so each job went to whoever stood idle and nobody grew good at it; one
death would have closed the hospital.

Above 60 citizens, once a game week, lua/succession.lua names a stand-in for each key job (the next best, no officer, no
soldier, never the same dwarf twice) and keeps the same one while they live, because practice takes years. They get the
labour, and where a craft has two or more workshops one becomes its school: only the master, the stand-in and two others
work there, so the practice goes to few hands. The other shops stay open to all, so nothing waits on the four.
When an office falls empty the stand-in is chosen first (fortress_skills.nobles_step asks `standin_for`).

What practice cannot be given: a manager, a bookkeeper or a broker learns only in the post, so their stand-ins are the
best dwarves for it, not trained ones.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'succession.lua').read_text(encoding='utf-8')
WEEK = 7 * 1200
MIN_CITIZENS = 60
# key, skill, labour, office code, workshop, furnace?
POSTS = (
    ('chief medical dwarf', 'DIAGNOSE', 'DIAGNOSE', 'CHIEF_MEDICAL_DWARF', None, False),
    ('surgeon', 'SURGERY', 'SURGERY', None, None, False),
    ('bone doctor', 'SET_BONE', 'BONE_SETTING', None, None, False),
    ('manager', 'ORGANIZATION', None, 'MANAGER', None, False),
    ('bookkeeper', 'RECORD_KEEPING', None, 'BOOKKEEPER', None, False),
    ('broker', 'APPRAISAL', None, 'BROKER', None, False),
    ('mechanic', 'MECHANICS', 'MECHANIC', None, 'Mechanics', False),
    ('smelter', 'SMELT', 'SMELT', None, 'Smelter', True),
    ('armourer', 'FORGE_ARMOR', 'FORGE_ARMOR', None, 'MetalsmithsForge', False),
    ('weaponsmith', 'FORGE_WEAPON', 'FORGE_WEAPON', None, None, False),
    ('brewer', 'BREWING', 'BREWER', None, 'Still', False),
    ('cook', 'COOK', 'COOK', None, 'Kitchen', False),
    ('planter', 'PLANT', 'PLANT', None, None, False),
    ('carpenter', 'CARPENTRY', 'CARPENTER', None, 'Carpenters', False),
    ('mason', 'CUT_STONE', 'MASON', None, 'Masons', False),
    ('gem cutter', 'CUTGEM', 'CUT_GEM', None, 'Jewelers', False),
)

NEAR = {'DIAGNOSE': ('SURGERY', 'SET_BONE', 'DRESS_WOUNDS'), 'SURGERY': ('SET_BONE', 'DRESS_WOUNDS'), 'SET_BONE': ('SURGERY', 'DRESS_WOUNDS'),
        'FORGE_ARMOR': ('FORGE_FURNITURE', 'METALCRAFT', 'FORGE_WEAPON'), 'FORGE_WEAPON': ('FORGE_FURNITURE', 'METALCRAFT'),
        'SMELT': ('WOOD_BURNING', 'METALCRAFT'), 'MECHANICS': ('CUT_STONE', 'STONECRAFT', 'CARVE_STONE'),
        'APPRAISAL': ('NEGOTIATION', 'JUDGING_INTENT', 'PERSUASION'), 'RECORD_KEEPING': ('ORGANIZATION', 'WRITING')}


def posts():
    return [{'near': list(NEAR.get(s, ())), 'key': k, 'skill': s, 'labor': l, 'office': o, 'shop': w, 'furnace': f} for k, s, l, o, w, f in POSTS]


def run(steward, snapshot, act, keep, unfit=(), school=None):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'posts': posts(), 'keep': keep or {},
               'unfit': sorted(unfit), 'school': school or {}}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'SUCCESSION_RESULT:' not in output:
        raise RuntimeError('No succession receipt')
    return json.JSONDecoder().raw_decode(output.split('SUCCESSION_RESULT:', 1)[1].lstrip())[0]


def standin_for(skills, office):
    """The unit id standing ready for an office, or None."""
    for rec in ((skills.get('succession') or {}).get('posts') or {}).values():
        if rec.get('office') == office and rec.get('standin'):
            return rec['standin']['id']
    return None


def prefer(picks, state, skills, unfit=()):
    """An empty office goes to its stand-in, when the office lists them as someone who may hold it."""
    out = dict(picks)
    offices = {o['code']: o for o in state.get('offices', [])}
    for code in picks:
        uid = standin_for(skills, code)
        able = {c['id'] for c in (offices.get(code) or {}).get('candidates') or []}
        if uid and uid in able and uid not in set(unfit or ()) and uid not in [v for k, v in out.items() if k != code]:
            out[code] = uid
    return out


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    if idle(controller):
        return None
    if (snapshot.get('citizens') or 0) <= MIN_CITIZENS and not skills.get('succession'):
        return None   # Never begun below the owner's number; once begun, losses do not end it.
    memory = skills.setdefault('succession', {})
    if not due(memory, game_now(snapshot), WEEK):
        return None
    from fortress_resilience import unfit
    bad = unfit(skills, controller.loop.directory)
    old = memory.get('posts') or {}
    try:
        result = run(controller.steward, snapshot, True, {k: v['standin']['id'] for k, v in old.items() if v.get('standin')},
                     bad, {k: v['school']['id'] for k, v in old.items() if v.get('school')})
    except Exception as exc:
        controller.loop.event('succession_failed', error=str(exc)[:300])
        return None
    new = {r['key']: r for r in result.get('posts') or []}
    memory['posts'] = new
    named = [r for k, r in new.items() if r.get('standin')
             and ((old.get(k) or {}).get('standin') or {}).get('id') != r['standin']['id']]
    memory['bare'] = sorted(k for k, r in new.items() if not r.get('standin') or (r['standin']['level'] == 0 and r.get('able', 0) < 2))
    controller.loop.save()
    if not named:
        return None
    controller.loop.event('standins_named', named=[{'job': r['key'], 'name': r['standin']['name'], 'level': r['standin']['level'],
                                                    'master': (r.get('master') or {}).get('name')} for r in named],
                          unready=memory['bare'])
    return 'Succession: stand-ins named for %s.' % ', '.join(
        '%s (%s)' % (r['key'], r['standin']['name'].split(',')[0]) for r in named)
