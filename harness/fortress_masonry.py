"""Stone blocks for building (0.100.0; the owner, 2026-12-08 22:11: "once a fortress has
more than 42 dwarves, at least 1 dwarf should be always making blocks of any stone type.
for every extra 42 dwarves, there should be an additional dwarf just making stone blocks,
until we have 200 of at least 3 types of stone blocks, to have available for
construction").

Once a game day `masonry.lua` counts the stone blocks by kind and keeps one repeating
"make rock blocks" job at a mason's workshop for every 42 dwarves (from the 43rd), each
of a kind still short of 200, those nearest 200 first, until three kinds have 200. It
sees that there are hale dwarves who may work stone. Walls (rooms.lua) are built of one
kind of block a room, from this stock.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'masonry.lua').read_text(encoding='utf-8')
DAY = 1200
PER = 42          # Dwarves for each block mason.
GOAL = 200        # Blocks of a kind.
KINDS = 3         # Kinds that must reach the goal.


def masons_wanted(citizens):
    """One past 42, another past each further 42 (85, 127, ...)."""
    c = citizens or 0
    return (c - 1) // PER if c > PER else 0


def run(steward, snapshot, act, masons, goal=GOAL):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'masons': masons, 'goal': goal, 'kinds': KINDS}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MASONRY_RESULT:' not in output:
        raise RuntimeError('No masonry receipt: ' + output[:600])
    result = json.JSONDecoder().raw_decode(output.split('MASONRY_RESULT:', 1)[1].lstrip())[0]
    for key in ('blocks', 'boulders'):
        if not isinstance(result.get(key), dict):
            result[key] = {}
    for key in ('taught', 'targets'):
        if not isinstance(result.get(key), list):
            result[key] = []
    return result


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('masonry', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    want = masons_wanted(snapshot.get('citizens'))
    # 0.100.166: a room waiting to be polished needs one kind of block for its whole ring: the goal rises to it (and one
    # mason works, however small the fort).
    polish = (controller.a.get('skills', {}).get('polish') or {}).get('blocks_wanted') or 0
    goal = max(GOAL, polish + 20) if polish else GOAL
    if polish:
        want = max(want, 1)
    try:
        result = run(controller.steward, snapshot, True, want, goal)
    except Exception as exc:
        controller.loop.event('masonry_failed', error=str(exc)[:300])
        return None
    before = memory.get('last') or {}
    memory['last'] = {k: result.get(k) for k in ('blocks', 'kinds_done', 'done', 'jobs', 'shops', 'masons', 'targets')}
    memory['last']['wanted'] = want
    controller.loop.save()
    messages = []
    if result.get('taught'):
        controller.loop.event('masons_named', names=result['taught'])
        messages.append('Masonry: %s may now work stone.' % ', '.join(n.split(',')[0].split(' "')[0] for n in result['taught'][:5]))
    if result.get('added') or (want and not before.get('jobs') and result.get('jobs')):
        controller.loop.event('block_masons', wanted=want, jobs=result.get('jobs'), targets=result['targets'])
        messages.append('Masonry: %d mason%s at rock blocks for building (%s), until three kinds have %d.' % (
            result.get('jobs') or 0, '' if result.get('jobs') == 1 else 's', ', '.join(result['targets'][:3]) or 'no stone to hand', GOAL))
    if result.get('done') and not before.get('done'):
        top = sorted(result['blocks'].items(), key=lambda kv: -kv[1])[:3]
        controller.loop.event('block_goal_met', blocks=dict(top))
        messages.append('Masonry: the fort has its stock of building blocks (%s); the block masons go back to other work.' % (
            ', '.join('%d %s' % (n, k) for k, n in top)))
    if want and not result.get('shops'):
        messages.append('Masonry: no mason\'s workshop to make blocks in.')
    return ' '.join(messages) or None
