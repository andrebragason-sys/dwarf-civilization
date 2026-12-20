"""The urge to delve (0.99.0; the owner, 2026-12-08: "the dwarves are driven by an
increasing desire to delve deeper with each year, and find more valuable gems;
this should not become all consuming but be something they make an effort at,
every couple seasons. When a cavern is discovered, a passage to its bottom
floor should be a goal to complete within a year or two").

Past the cavern the deep shaft (fortress_deep) went down a level a month until
water stopped it, then never again. Now it goes down in campaigns:

  - every second season a delving campaign is called: the shaft may go some
    levels deeper than it has gone: two in the first year of delving, one more
    each year after, six at most. Between campaigns no new level is begun; the
    miners follow the gems and ore the new levels showed (the veins rule).
  - a shaft level that meets water is treated like one that meets open ground:
    the next attempt goes down from the deepest sound level, further off.

The cavern's ground floor: from what the dwarves have seen of the cavern (only
revealed tiles), its lowest floor and the floor tile nearest a shaft that
reaches that depth. A tunnel is dug at that level from the shaft to the cavern
(the passage), with a door at the shaft end, locked like the old seal unless
monster slayers live in the fort and nothing hostile is in sight.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now, idle

SOURCE = (ROOT / 'lua' / 'cavern.lua').read_text(encoding='utf-8')
SEASON = 403200 // 4
YEAR = 403200
FIRST, MOST = 2, 6   # Levels a campaign asks for: two the first year of delving, one more a year, six at most.


def memory_of(skills):
    return skills.setdefault('delve', {})


def level_z(name, skills):
    """The z of a deep shaft level 'deep<L><k>' (k >= 1), or None."""
    from fortress_deep import attempts, is_shaft
    if not is_shaft(name):
        return None
    letter, k = name[4], int(name[5:])
    if k == 0:
        return None
    for att in attempts(skills):
        if att['letter'] == letter:
            return att['origin']['z'] - k
    return None


def allows(skills, name):
    """May this deep shaft level be begun? Only down to the campaign's floor."""
    floor = memory_of(skills).get('floor_z')
    z = level_z(name, skills)
    return z is None or floor is None or z >= floor


def deepest_sound(skills, records):
    """The lowest z of a deep shaft level dug and sound."""
    from fortress_deep import attempts, DEPTH
    best = None
    for att in attempts(skills):
        for k in range(1, DEPTH + 1):
            if (records.get('deep%s%d' % (att['letter'], k)) or {}).get('status') in ('done', 'furnishing'):
                z = att['origin']['z'] - k
                best = z if best is None else min(best, z)
    return best


def campaign_levels(years):
    return min(MOST, FIRST + max(0, years))


def read_cavern(steward, snapshot, columns, top):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'columns': columns, 'top': top}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CAVERN_RESULT:' not in output:
        raise RuntimeError('No cavern receipt')
    result = json.JSONDecoder().raw_decode(output.split('CAVERN_RESULT:', 1)[1].lstrip())[0]
    if not isinstance(result.get('nearest'), list):
        result['nearest'] = []
    return result


# 0.100.256: the passage is no longer made, and the one made is walled up. Brassvessels dug it (0.100.242) from shaft
# D on level -30 straight onto the cavern floor; within two days three forgotten beasts came up through it (Nitig
# Splatteredholes, Alu Shipshadow, Gistri Illnesssmouldered) and fourteen dwarves died, struck down, suffocated or
# of the beasts' infections, the baroness among them. A locked door does not stop a beast that breaks buildings.
WAY = False


def way(skills, records):
    """The passage to the cavern's ground floor ('cavern_way'), or {} (always {} while WAY is False)."""
    if not WAY:
        return {}
    from fortress_deep import attempts, column, entrance_open, DEPTH
    cav = memory_of(skills).get('cavern') or {}
    floor, nearest = cav.get('floor_z'), cav.get('nearest') or []
    if floor is None:
        return {}
    # A shaft whose stair reaches the floor's level: its level at that z (or below) is dug.
    for i, att in enumerate(attempts(skills)):
        k = att['origin']['z'] - floor
        if not (1 <= k <= DEPTH) or i >= len(nearest) or not nearest[i]:
            continue
        reached = any((records.get('deep%s%d' % (att['letter'], j)) or {}).get('status') in ('done', 'furnishing')
                      for j in range(k, DEPTH + 1))
        if not reached:
            continue
        c, t = column(att), nearest[i]
        path, x, y = [], c['x'], c['y']
        while x != t['x']:
            x += 1 if t['x'] > x else -1
            path.append({'x': x, 'y': y, 'z': floor})
        while y != t['y']:
            y += 1 if t['y'] > y else -1
            path.append({'x': x, 'y': y, 'z': floor})
        path = [p for p in path if (p['x'], p['y']) != (t['x'], t['y'])]
        if not path:
            continue
        # The last tile, the one that opens onto the cavern, waits until the door at the
        # shaft end stands: the fort is never open to the cavern without it.
        if (records.get('cavern_way') or {}).get('built', 0) < 1 and len(path) > 1:
            path = path[:-1]
        opened = entrance_open(skills)
        return {'cavern_way': {'name': 'cavern_way', 'tiles': path, 'finish': False,
                               'furniture': [dict(path[0], type='Door')],
                               'lock': not opened, 'unlock': opened, 'shaft': att['letter'],
                               'label': "the way down to the cavern's floor (%d tiles at %s)" % (len(path), __import__('fortress_rules').level_name(floor, None))}}
    return {}


def step(controller, snapshot):
    """Each season: read the cavern as seen; every second season, call a campaign."""
    skills = controller.a.setdefault('skills', {})
    rooms = skills.get('rooms') or {}
    records = rooms.get('rooms') or {}
    from fortress_deep import attempts, column
    from fortress_rooms import breached_level
    if not breached_level(records) or not attempts(skills) or idle(controller):
        return None
    memory = memory_of(skills)
    now = game_now(snapshot)
    index = now // SEASON
    if memory.get('season') == index:
        return None
    memory['season'] = index
    messages = []
    memory.setdefault('since_year', snapshot['year'])
    quarry_plan = (skills.get('quarry') or {}).get('plan') or {}
    top = (quarry_plan.get('mine_z') or quarry_plan.get('quarry_z') or 200) - (breached_level(records) - 1)
    try:
        cav = read_cavern(controller.steward, snapshot, [column(a) for a in attempts(skills)], top)
        known = memory.get('cavern') or {}
        memory['cavern'] = {'floor_z': cav.get('floor_z'), 'nearest': cav.get('nearest'),
                            'levels': cav.get('levels'), 'seen_at': now}
        if cav.get('floor_z') is not None and known.get('floor_z') != cav.get('floor_z'):
            controller.loop.event('cavern_floor_seen', floor_z=cav['floor_z'], tiles=cav.get('floor_tiles'))
            messages.append("Delving: the cavern's ground floor has been seen, %d levels below where the mine met it; "
                            "a passage down to it is planned." % (top - cav['floor_z']))
    except Exception as exc:
        controller.loop.event('cavern_failed', error=str(exc)[:200])
    deepest = deepest_sound(skills, records)
    if memory.get('floor_z') is None:
        memory['floor_z'] = deepest if deepest is not None else top  # No new level until the first campaign.
    if index % 2 == 0:
        years = snapshot['year'] - memory['since_year']
        levels = campaign_levels(years)
        # 0.100.231: from the deepest level dug, not from the last floor: Brassvessels' floor had run down to z-6
        # campaign by campaign while the shafts stood still, and the campaigns no longer meant anything.
        base = deepest if deepest is not None else min(memory['floor_z'], top)
        memory['floor_z'] = base - levels
        memory['campaigns'] = memory.get('campaigns', 0) + 1
        controller.loop.event('delve_campaign', levels=levels, floor_z=memory['floor_z'], campaign=memory['campaigns'])
        messages.append('Delving: the dwarves are called to go deeper: the shaft may go %d level%s further down this '
                        'season and the next, after gems and ore (campaign %d).' % (
                            levels, '' if levels == 1 else 's', memory['campaigns']))
    stalled = yearly_check(skills, records, quarry_plan, deepest, now)
    if stalled:
        controller.loop.event('delve_stalled', **stalled)
        messages.append(stalled['message'])
    controller.loop.save()
    return ' '.join(messages) or None


def yearly_check(skills, records, quarry_plan, deepest, now):
    """0.100.231 (the owner, 2026-12-18: "the fort has not continued digging downward for quite some time ... fix it so
    progress towards the bottom is always being made on a yearly basis"): the deepest level dug is noted with the time
    it was reached; a whole year without a deeper one begins a new shaft from the deepest sound level and lets the
    campaign's floor go below it. Returns what was done, or None."""
    from fortress_deep import restart
    from fortress_rooms import breached_level
    memory = memory_of(skills)
    prog = memory.setdefault('progress', {})
    if deepest is not None and (prog.get('z') is None or deepest < prog['z']):
        prog.update(z=deepest, at=now)
        return None
    prog.setdefault('at', now)
    if now - prog['at'] < YEAR:
        return None
    prog['at'] = now   # Once a year at most.
    new = restart(skills, records, quarry_plan, breached_level(records))
    floor = (deepest if deepest is not None else memory.get('floor_z') or 0) - FIRST
    memory['floor_z'] = min(memory.get('floor_z', floor), floor)
    memory['stalls'] = memory.get('stalls', 0) + 1
    if new:
        msg = ('Delving: a year has gone by without the shafts going any deeper; a new shaft (%s) is begun from the '
               'deepest sound level (%d levels down), further off.' % (new['letter'], new.get('depth_before', 0)))
    else:
        msg = 'Delving: a year has gone by without the shafts going any deeper, and every planned shaft is spent.'
    return {'letter': (new or {}).get('letter'), 'deepest': deepest, 'floor_z': memory['floor_z'], 'message': msg}
