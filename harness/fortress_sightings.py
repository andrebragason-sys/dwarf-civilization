"""Who saw what (0.99.3; the owner, 2026-12-08: "The snatcher messages are getting a bit
repetitive, surely someone must have seen something?").

The chronicle had only the game's cry, "Snatcher! Protect the children!", three
times a day, and wrote each time that the record does not say who saw it, or
where, or what became of it. The fort does know: the creature is in sight once the
cry goes up. Every two minutes (with the chronicle feed) `sighting.lua` reads
every hostile creature in sight and what became of those seen before, and these
become beats:
  - a sighting: what it is and its name, where in the hold, and the dwarves nearest
    it (those who would have seen it), told once for each creature, a crowd of the
    same kind told together;
  - an end: killed (and by whom, when the record says), caged, or gone from the map.
Fair play: only what is in sight, as the game shows it to the player.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'sighting.lua').read_text(encoding='utf-8')
KEEP = 300  # Creatures remembered.


def read(steward, snapshot, known):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'known': known}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'SIGHTING_RESULT:' not in output:
        raise RuntimeError("No sighting receipt: " + output[:900])
    result = json.JSONDecoder().raw_decode(output.split('SIGHTING_RESULT:', 1)[1].lstrip())[0]
    for key in ('seen', 'known'):
        if not isinstance(result.get(key), list):
            result[key] = []
    return result


def place(skills, z, x=None, y=None):
    """Where in the hold a level is, in words (and on the gate's level, near it or not)."""
    rooms = skills.get('rooms') or {}
    gate = (rooms.get('gate') or {}).get('z')
    floors = {}
    try:
        from fortress_burial import floor_z as burial_z
        from fortress_civic import floor_z as civic_z, guild_z
        from fortress_drill import floor_z as drill_z
        for words, fz in (('on the floor of the dead', burial_z(skills)), ('on the civic floor', civic_z(skills)),
                          ('on the guild floor', guild_z(skills)), ('in the drill hall', drill_z(skills))):
            if fz:
                floors[fz] = words
    except Exception:
        pass
    site = ((skills.get('city') or {}).get('site') or {})
    cavern = ((skills.get('delve') or {}).get('cavern') or {}).get('levels') or {}
    if z in floors:
        return floors[z]
    if gate is not None and z >= gate:
        g = (rooms.get('gate') or {})
        far = x is not None and g.get('x') is not None and max(abs(x - g['x']), abs(y - g['y'])) > 15
        return 'outside, by the gate' if z == gate and not far else 'out on the surface'
    if site.get('top_z') and site.get('bottom_z') is not None and site['bottom_z'] <= z <= site['top_z']:
        return 'in the grand city'
    if str(z) in cavern:
        return 'in the cavern'
    try:  # Depths as the dwarves say them (fortress_depths, owner 2026-12-09), with the compass from the gate.
        import fortress_depths
        from fortress_ai import ROOT
        for directory in sorted(__import__('fortress_paths').glob2(ROOT, '*-progress'), key=lambda d: (d / 'depth.json').stat().st_mtime
                                if (d / 'depth.json').exists() else 0, reverse=True)[:1]:
            words = fortress_depths.where(directory, z, x, y)
            if words:
                return words
    except Exception:
        pass
    if gate is not None:
        return '%d levels below the gate' % (gate - z)
    return 'in the hold'


def who(witnesses):
    names = [w.get('name', '').split(',')[0].split(' "')[0] for w in witnesses if isinstance(w, dict)]
    names = [n for n in names if n]
    if not names:
        return 'no dwarf was near enough to see it well'
    return 'nearest to it were ' + (', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0])


def sentences(skills, memory, result):
    """New sightings and ends, as sentences; memory updated."""
    seen = memory.setdefault('creatures', {})
    out = []
    groups = {}
    for c in result['seen']:
        key = str(c.get('id'))
        if key in seen:
            seen[key]['state'] = 'here'
            continue
        seen[key] = {'name': c.get('name'), 'kind': c.get('kind'), 'race': c.get('race'), 'state': 'here'}
        groups.setdefault((c.get('race'), c.get('kind'), (c.get('pos') or {}).get('z')), []).append(c)
    for (race, kind, z), crowd in groups.items():
        first = crowd[0]
        where = place(skills, z, (first.get('pos') or {}).get('x'), (first.get('pos') or {}).get('y'))
        if len(crowd) == 1:
            label = (first.get('name') or '').split(',')[0]
            what = first.get('profession') or kind
            text = 'A %s %s was seen %s: %s; %s.' % (race or '', (what or '').lower(), where, label, who(first.get('witnesses') or []))
        else:
            text = '%d %s (%s) were seen %s; %s.' % (len(crowd), race or 'creatures', kind, where, who(first.get('witnesses') or []))
        if first.get('carrying'):
            text = text[:-1] + ', and it carried %s.' % first['carrying']
        out.append(' '.join(text.split()))
    for k in result['known']:
        key = str(k.get('id'))
        rec = seen.get(key)
        if not rec or k.get('state') == rec.get('state'):
            continue
        state, label = k.get('state'), (rec.get('name') or 'the creature').split(',')[0]
        if state == 'dead' and rec.get('state') != 'dead':
            out.append('%s is dead%s.' % (label, (', killed by ' + k['killer'].split(',')[0]) if k.get('killer') else ''))
        elif state == 'gone' and rec.get('state') not in ('gone', 'dead'):
            out.append('%s is gone from the hold and its lands.' % label)
        elif state == 'caged' and rec.get('state') != 'caged':
            out.append('%s was caught in a cage trap.' % label)
        rec['state'] = state
    # Forget the oldest finished ones beyond the cap.
    if len(seen) > KEEP:
        for key in [k for k, v in seen.items() if v.get('state') in ('dead', 'gone')][:len(seen) - KEEP]:
            seen.pop(key, None)
    return out


def known_ids(memory):
    return [int(k) for k, v in (memory.get('creatures') or {}).items() if v.get('state') not in ('dead', 'gone')][:200]
