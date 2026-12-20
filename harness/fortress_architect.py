"""The architect: which layout a district is built in, chosen for the dwarves who will use it (0.100.178).

Owner, 2026-12-17 00:09: "make variations that are dependent on the character of the relevant dwarves (and make sure
those stats get by ollama when it comes time to decide what to build)". The layouts are drawn on the districts page
and in claude/districts-plan.md: three for each district.

When the build order reaches a district, `choose` gathers the character of its people with `character_group.lua`
(militia: the commander and the fighting squads; guilds: the five most skilled in each chartered trade; faith: every
worshipper, with each god's following and devotion), gives Ollama those numbers with the three layouts and what each
suits, and keeps the layout it names with its reason. With no answer from Ollama, each layout's suits are scored
against the same numbers and the best one is built. A choice is kept once made.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'character_group.lua').read_text(encoding='utf-8')

# district -> group, layouts. Each layout: what it gives, and weights on facets (0-100, 50 the middle) and values
# (-50..50); 'faith' layouts also weigh how far one god leads ('one_god') or how many gods share the fort ('many_gods').
DISTRICTS = {
    'barracks': {'group': 'militia', 'floor': 'rulers', 'layouts': {
        'drill': {'name': 'Drill yard', 'gives': 'parade barracks with racks in rows, archery range, squad store and '
                  'captain in one line, homes on mirrored side streets',
                  'traits': {'ORDERLINESS': 2, 'DUTIFULNESS': 1}, 'values': {'LAW': 1, 'MARTIAL_PROWESS': 1, 'SELF_CONTROL': 1}},
        'heroes': {'name': 'Hall of heroes', 'gives': 'a great barracks with statues of champions, a trophy hall, a muster '
                   'square the homes face', 'traits': {'BRAVERY': 2, 'VANITY': 1, 'IMMODESTY': 1, 'EXCITEMENT_SEEKING': 1},
                   'values': {'MARTIAL_PROWESS': 2, 'POWER': 1}},
        'ready': {'name': 'Ready ring', 'gives': 'a compact barracks and armoury in the middle, homes in rings close round '
                  'it, a lookout watching the street', 'traits': {'ANXIETY_PROPENSITY': 2, 'CAUTIOUSNESS': 1, 'GREGARIOUSNESS': 1},
                  'values': {'FAMILY': 1, 'SELF_CONTROL': 1}}}},
    'guilds': {'group': 'guilds', 'floor': 'stores', 'layouts': {
        'row': {'name': 'Guild row', 'gives': 'four guildhalls each with its own workshop beside it, a market hall, homes '
                'on side streets', 'traits': {'PERSEVERANCE': 1, 'ACTIVITY_LEVEL': 1},
                'values': {'CRAFTSMANSHIP': 2, 'HARD_WORK': 1, 'SKILL': 1}},
        'square': {'name': 'Merchant square', 'gives': 'the guildhalls face a market square with trade tables, a loop of '
                   'street round it', 'traits': {'GREGARIOUSNESS': 2, 'FRIENDLINESS': 1, 'GREED': 1},
                   'values': {'COMMERCE': 2, 'FRIENDSHIP': 1}},
        'cloister': {'name': 'Cloisters', 'gives': 'each guildhall behind its own court with its masters\' homes, entered '
                     'from a quiet lane; a records room', 'traits': {'GREGARIOUSNESS': -2, 'BASHFUL': 1, 'INTROSPECTION': 1},
                     'values': {'TRADITION': 1, 'INDEPENDENCE': 1}}}},
    'temple': {'group': 'faith', 'floor': 'homes', 'layouts': {
        'pantheon': {'name': 'Pantheon', 'gives': 'a grand temple for every god, a shrine for each god of the fort, '
                     'priests\' rooms, a cave garden', 'traits': {'FRIENDLINESS': 1}, 'values': {'TRADITION': 1, 'HARMONY': 1},
                     'many_gods': 3},
        'high': {'name': 'High temple', 'gives': 'one great temple of the chief god with a processional nave, two side '
                 'chapels for the rest', 'traits': {'DUTIFULNESS': 1}, 'values': {'TRADITION': 1, 'LOYALTY': 1}, 'one_god': 3},
        'garden': {'name': 'Garden sanctuary', 'gives': 'a large cave garden court with small chapels round it and a '
                   'meditation room', 'traits': {'EXCITEMENT_SEEKING': -1, 'INTROSPECTION': 1},
                   'values': {'NATURE': 2, 'TRANQUILITY': 2}}}},
}

PROMPT = ("You are the architect of a dwarf fortress. A new district is about to be built. You are given the character "
          "of the dwarves who will live and work there (personality facets 0-100 where 50 is ordinary; values -50 to "
          "50 where 0 is indifferent; the leaders' own strong traits; for a temple, the gods and their followings) and "
          "three layouts with what each gives. Choose the layout that suits these dwarves best. Answer only with JSON: "
          '{"layout": one of the given keys, "reason": one short sentence naming the traits that decided it}.')


def group_of(steward, snapshot, group):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'group': group}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'GROUP_RESULT:' not in output:
        raise RuntimeError('No group receipt')
    out = json.JSONDecoder().raw_decode(output.split('GROUP_RESULT:', 1)[1].lstrip())[0]
    for k in ('traits', 'values'):
        if out.get(k) == []:
            out[k] = {}
    for k in ('leaders', 'gods'):
        if out.get(k) == {}:
            out[k] = []
    return out


def summary(group):
    """What Ollama reads: the facets and values that stand out, the leaders, the gods."""
    traits = group.get('traits') or {}
    values = group.get('values') or {}
    far = {k: v for k, v in sorted(traits.items(), key=lambda kv: -abs(kv[1] - 50)) if abs(v - 50) >= 3}
    held = {k: v for k, v in sorted(values.items(), key=lambda kv: -abs(kv[1])) if abs(v) >= 2}
    gods = group.get('gods') or []
    total = sum(g.get('n', 0) for g in gods) or 1
    return {'dwarves': group.get('count', 0),
            'facets_away_from_ordinary': dict(list(far.items())[:12]),
            'values_held': dict(list(held.items())[:10]),
            'leaders': group.get('leaders') or [],
            'gods': [{'name': g.get('name'), 'spheres': g.get('spheres'), 'share': round(g.get('n', 0) / total, 2),
                      'devotion': g.get('devotion')} for g in gods]}


def score(group, layout):
    traits = group.get('traits') or {}
    values = group.get('values') or {}
    s = sum(w * (traits.get(k, 50) - 50) / 50 for k, w in (layout.get('traits') or {}).items())
    s += sum(w * values.get(k, 0) / 50 for k, w in (layout.get('values') or {}).items())
    gods = group.get('gods') or []
    total = sum(g.get('n', 0) for g in gods)
    if total:
        shares = sorted((g.get('n', 0) / total for g in gods), reverse=True)
        if layout.get('one_god'):
            s += layout['one_god'] * (shares[0] - 0.5)
        if layout.get('many_gods'):
            s += layout['many_gods'] * (sum(1 for x in shares if x >= 0.1) - 2) / 3
    return s


def by_rule(district, group):
    layouts = DISTRICTS[district]['layouts']
    scores = {k: round(score(group, v), 3) for k, v in layouts.items()}
    best = max(scores, key=lambda k: (scores[k], -list(layouts).index(k)))
    return best, scores


def ask(controller, district, facts):
    layouts = DISTRICTS[district]['layouts']
    payload = {'district': district, 'their_character': facts,
               'layouts': {k: {'name': v['name'], 'gives': v['gives']} for k, v in layouts.items()}}
    schema = {'type': 'object', 'properties': {'layout': {'type': 'string', 'enum': list(layouts)},
                                                'reason': {'type': 'string'}}, 'required': ['layout', 'reason']}
    try:
        response = controller.steward.client().chat(
            model=controller.steward.model, think=False, format=schema, options={'temperature': 0.3, 'num_predict': 200},
            messages=[{'role': 'system', 'content': PROMPT}, {'role': 'user', 'content': json.dumps(payload)}])
        answer = json.loads(response.message.content)
        if answer.get('layout') in layouts:
            return answer['layout'], str(answer.get('reason') or '')[:240], payload
    except Exception as exc:
        controller.loop.event('architect_failed', district=district, error=str(exc)[:200])
    return None, None, payload


def choose(controller, snapshot, district):
    """The layout of `district`, chosen once for its dwarves, and kept."""
    from fortress_layout_files import install  # 0.100.205: layouts added or edited as files take part
    install()
    memory = controller.a.setdefault('skills', {}).setdefault('districts', {})
    if (memory.get(district) or {}).get('layout'):
        return memory[district]
    group = group_of(controller.steward, snapshot, DISTRICTS[district]['group'])
    facts = summary(group)
    layout, reason, payload = ask(controller, district, facts)
    rule, scores = by_rule(district, group)
    by = 'architect'
    if not layout:
        layout, by = rule, 'character'
        reason = 'by the numbers: ' + ', '.join('%s %+.2f' % (DISTRICTS[district]['layouts'][k]['name'], v)
                                                 for k, v in sorted(scores.items(), key=lambda kv: -kv[1]))
    memory[district] = {'layout': layout, 'name': DISTRICTS[district]['layouts'][layout]['name'], 'by': by,
                        'reason': reason, 'rule_would': rule, 'scores': scores, 'facts': facts,
                        'year': snapshot.get('year'), 'tick': snapshot.get('tick'),
                        'nw': True}   # 0.100.225: laid from now on: the northwest stair
    controller.loop.event('district_layout_chosen', district=district, layout=layout, by=by, reason=reason,
                          dwarves=facts.get('dwarves'))
    controller.loop.save()
    return memory[district]


def step(controller, snapshot):
    """When a district's turn comes (the one before it built), choose its layout for its dwarves (0.100.187)."""
    from fortress_rules import due, game_now, idle
    from fortress_districts import next_choice
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('architect', {})
    if idle(controller) or not due(memory, game_now(snapshot), 600):
        return None
    kind = next_choice(skills)
    if not kind:
        return None
    try:
        got = choose(controller, snapshot, kind)
    except Exception as exc:
        controller.loop.event('architect_failed', district=kind, error=str(exc)[:200])
        return None
    return 'Architect: %s will be built as the %s%s.' % (
        {'guilds': 'the guild halls', 'temple': 'the temple district', 'barracks': 'the barracks'}[kind], got['name'],
        (' (%s)' % got['reason']) if got.get('reason') else '')
