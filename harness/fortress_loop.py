"""Persistent goal harness. Observe -> plan -> human review -> observe again."""
import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import json
from pathlib import Path
import time

from fortress_ai import ROOT, JOBS, Steward, clean, validate

# Fixed observation code, never supplied by the model. No game mutations.
OBSERVE = '''local s={loaded=dfhack.isMapLoaded(),fort=dfhack.world.isFortressMode()};
if s.loaded and s.fort then
 s.save=df.global.world.cur_savegame.save_dir; s.site=df.global.plotinfo.site_id;
 s.paused=df.global.pause_state; s.year=df.global.cur_year; s.tick=df.global.cur_year_tick;
 s.citizens=#dfhack.units.getCitizens(true,true); s.orders={}; s.buildings={};
 for _,o in ipairs(df.global.world.manager_orders.all) do
  table.insert(s.orders,{id=o.id,job=df.job_type[o.job_type],left=o.amount_left,total=o.amount_total});
 end;
 for _,b in ipairs(df.global.world.buildings.all) do
  local kind=df.building_type[b:getType()];
  s.buildings[kind]=(s.buildings[kind] or 0)+1;
 end;
end; print(require('json').encode(s))'''.replace('\n', ' ')


def atomic_write(path, value, tries=5):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    # Windows refuses the rename while another process (the live-page syncer, a
    # probe) has the file open; that cost a rule its cycle several times an hour.
    for attempt in range(tries):
        try:
            temp.replace(path)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            import time
            time.sleep(0.2 * (attempt + 1))


@contextmanager
def lock(directory):
    """Windows releases this lock even if the process crashes."""
    import msvcrt
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'loop.lock').open('a+b') as f:
        if f.tell() == 0:
            f.write(b'0')
            f.flush()
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError('Another goal harness is open. Stop it with Ctrl+C first.')
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def identity(snapshot):
    return [snapshot.get('save'), snapshot.get('site')]


def outstanding(snapshot, item):
    return any(o['job'] == JOBS[item] and (o['left'] > 0 or o['total'] == 0)
               for o in snapshot.get('orders', []))


class GoalLoop:
    def __init__(self, steward, goal, directory):
        self.steward, self.goal, self.directory = steward, goal, directory
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / 'progress.json'
        try:  # Record every Ollama call for this fort's live history page.
            import fortress_model
            fortress_model.CALL_LOG = directory / 'ollama-calls.jsonl'
        except Exception:
            pass
        self.memory = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else {
            'goal': goal, 'fortress': None, 'completed': [], 'notes': [], 'pending': None,
            'uncertain': False, 'last_fingerprint': None, 'cycles': 0, 'status': 'ready'}
        if self.memory['goal'] != goal:
            raise ValueError('Goal changed. Use a new --state-dir to keep the histories separate.')

    def save(self):
        atomic_write(self.path, self.memory)

    def event(self, kind, **data):
        with (self.directory / 'history.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time': time.time(), 'event': kind, **data}) + '\n')

    def milestone(self):
        return next((m for m in self.goal['milestones']
                     if m['id'] not in self.memory['completed']), None)

    def observe(self):
        s = json.loads(self.steward._run('lua', OBSERVE))
        if not s.get('loaded') or not s.get('fort'):
            raise RuntimeError('Load a fortress with DFHack. No game changes were requested.')
        # DFHack's Lua JSON encoder represents an empty table as {}.
        if s.get('orders') == {}:
            s['orders'] = []
        if self.memory['fortress'] is None:
            self.memory['fortress'] = identity(s)
        if self.memory['fortress'] != identity(s):
            raise RuntimeError('Different fortress loaded. Use a separate --state-dir for it.')
        self.memory['observation'] = s
        self.save()
        return s

    def cycle(self):
        s = self.observe()
        current = self.milestone()
        if self.memory['uncertain']:
            return 'Outcome uncertain: inspect orders and use --resolve with your findings.'
        if current is None:
            self.memory['status'] = 'human_verified_complete'
            self.save()
            return 'All milestones were verified by you. Goal loop complete.'
        if self.memory['pending']:
            return 'Waiting for your review. Stop with Ctrl+C, then open Review City Proposal.cmd.'
        # Ignore game clock and pause toggles: neither alone demonstrates progress.
        evidence = {k: v for k, v in s.items() if k not in {'tick', 'year', 'paused'}}
        fingerprint = hashlib.sha256(json.dumps([evidence, current, self.memory['notes'][-12:]],
                                                sort_keys=True).encode()).hexdigest()
        if self.memory['last_fingerprint'] == fingerprint:
            return 'No new evidence; waiting. Add a note after manual progress.'
        request = json.dumps({
            'goal': self.goal['goal'], 'current_milestone': current,
            'remaining_milestones': [m['title'] for m in self.goal['milestones']
                                     if m['id'] not in self.memory['completed']],
            'human_notes': self.memory['notes'][-12:],
            'instruction': 'Give one concrete next step toward the current milestone. '
            'Only propose furniture items listed in current_milestone.items, and only if justified. '
            'If that list is empty, item must be empty and amount 0. '
            'Existing outstanding orders must not be duplicated. '
            'Respect human corrections and rejected proposals in the notes. '
            'Buildings are counts of placed buildings, not proof of completion, location, or usability. '
            'Food, drink, terrain, stock availability, hazards, health and room assignments are UNKNOWN. '
            'Ask for the specific missing evidence or manual work. Never mark milestones complete.'})
        plan = self.steward.propose(request, s)
        validate(plan)
        if plan['item'] and plan['item'] not in current['items']:
            raise ValueError('Model proposed an item outside the current milestone; blocked.')
        if plan['item'] and outstanding(s, plan['item']):
            raise ValueError('Model proposed duplicating an outstanding work order; blocked.')
        self.memory.update(last_fingerprint=fingerprint, pending={'plan': plan,
            'milestone': current['id'], 'observed': s}, status='awaiting_review',
            cycles=self.memory['cycles'] + 1)
        self.save()
        self.event('proposal', plan=plan, milestone=current['id'])
        return clean(plan['message']) + '\nSaved for review. No action executed.'

    def note(self, text, resolve=False):
        if not text.strip() or len(text) > 4000:
            raise ValueError('Give a short nonempty note (up to 4000 characters).')
        self.observe()  # Never apply acknowledgements to another fortress.
        if self.memory['uncertain'] and not resolve:
            raise RuntimeError('Inspect the uncertain order and use --resolve with your findings.')
        self.memory['notes'].append(text)
        self.memory['notes'] = self.memory['notes'][-100:]
        self.memory.update(pending=None, status='ready')
        if resolve:
            self.memory['uncertain'] = False
            autonomy = self.memory.get('autonomy', {})
            active = autonomy.get('active')
            if active:
                autonomy.setdefault('blocked', {})[active['item']] = 'Human resolved uncertain submission: ' + text
                autonomy['active'] = None
        self.save()
        self.event('human_resolution' if resolve else 'human_note', text=text)

    def complete(self, milestone_id, evidence):
        current = self.milestone()
        if current is None or milestone_id != current['id']:
            raise ValueError('Only the current milestone can be confirmed complete.')
        if not evidence or not evidence.strip():
            raise ValueError('Describe what you verified using --evidence.')
        self.note('Human verified ' + milestone_id + ': ' + evidence)
        self.memory['completed'].append(milestone_id)
        self.save()
        self.event('milestone_human_verified', milestone=milestone_id, evidence=evidence)

    def review(self, ask=input):
        if self.memory['uncertain']:
            raise RuntimeError('Uncertain previous submission; inspect orders and use --resolve.')
        pending = self.memory['pending']
        if not pending:
            print('No pending proposal.')
            return
        s = self.observe()
        plan = validate(pending['plan'])
        current = self.milestone()
        if not current or pending['milestone'] != current['id']:
            raise RuntimeError('Stale milestone proposal. Add a note to request a new plan.')
        print(clean(plan['message']))
        if not plan['item']:
            print('Manual step: ' + current['criteria'])
            answer = ask('Describe progress or corrections (Enter keeps this pending): ').strip()
            if answer:
                self.note(answer)
            return
        if plan['item'] not in current['items'] or outstanding(s, plan['item']):
            raise RuntimeError('Order no longer permitted or already queued. Add a note to replan.')
        if not s['paused']:
            raise RuntimeError('Pause the game manually, then review again.')
        # Refuse approval of a proposal after observable game progress.
        compare = lambda x: {k: v for k, v in x.items() if k != 'paused'}
        if compare(s) != compare(pending['observed']):
            raise RuntimeError('Proposal is stale. Add a note to request a fresh plan.')
        base_state = self.steward.state()
        if identity(base_state) != identity(s):
            raise RuntimeError('Fortress changed during review.')
        original_audit = self.steward.audit
        def audit(event, **data):
            if event == 'approved':
                # Persist before any game mutation; crashes require manual reconciliation.
                self.memory['uncertain'] = True
                self.save()
            original_audit(event, **data)
        self.steward.audit = audit
        self.steward.allow_orders = True
        try:
            result = self.steward.offer(plan, base_state, ask)
            if result == 'submitted':
                self.memory['notes'].append('Submitted (production not verified): ' + json.dumps(plan))
                self.memory.update(pending=None, uncertain=False, status='observing')
                self.save()
                self.event('submitted', plan=plan)
            elif result == 'cancelled':
                self.note('Rejected proposal: ' + json.dumps(plan))
        finally:
            self.steward.audit = original_audit
            self.steward.allow_orders = False


def main():
    import fortress_ai as _crumbs
    _crumbs.BREADCRUMB['on'] = True  # Every game call leaves a trace (0.100.91).
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--goal-file', type=Path)
    p.add_argument('--state-dir', type=Path)
    p.add_argument('--interval', type=int, default=60)
    p.add_argument('--cycles', type=int, default=0, help='0 runs until Ctrl+C; positive limits observations')
    commands = p.add_mutually_exclusive_group()
    commands.add_argument('--review', action='store_true')
    commands.add_argument('--note')
    commands.add_argument('--resolve', help='Record findings after manually inspecting an uncertain order')
    commands.add_argument('--complete', metavar='MILESTONE_ID')
    commands.add_argument('--status', action='store_true')
    commands.add_argument('--manage', action='store_true', help='Interactive progress and review menu')
    p.add_argument('--evidence')
    p.add_argument('--autonomous', action='store_true', help='Investigate and perform bounded routine actions without prompts')
    p.add_argument('--survival-only', action='store_true',
                   help='In autonomous mode, run only food/drink prerequisites')
    p.add_argument('--dry-run', action='store_true', help='Autonomous diagnosis without game mutations')
    p.add_argument('--hold-time', action='store_true', help='Prepare autonomous work while keeping simulation paused')
    p.add_argument('--cautious', action='store_true',
                   help='Keep a danger pause until the danger clears, instead of letting the fort carry on')
    p.add_argument('--menus', action='store_true',
                   help='Allow services that pause the game to work through menus (administrator appointments)')
    p.add_argument('--no-recovery', action='store_true',
                   help='Never advance time below the food/drink reserve, even for checked recovery work')
    p.add_argument('--bounded-recovery', action='store_true', help='Accepted for compatibility; recovery is now the default')
    p.add_argument('--reset-recovery', action='store_true',
                   help='Deliberately grant a new recovery window after you have inspected a held fortress')
    p.add_argument('--automation', action='store_true',
                   help='Once, import DFHack standard orders and enable seedwatch, autofarm and autochop')
    p.add_argument('--acknowledge-losses', action='store_true',
                   help='Accept that previously watched citizens are gone and watch the current ones')
    args = p.parse_args()
    if args.interval < 10 or args.cycles < 0:
        p.error('interval must be at least 10 seconds; cycles must be nonnegative')
    if args.dry_run and not args.autonomous:
        p.error('--dry-run requires --autonomous')
    if args.survival_only and not args.autonomous:
        p.error('--survival-only requires --autonomous')
    if args.hold_time and not args.autonomous:
        p.error('--hold-time requires --autonomous')
    if args.autonomous and any((args.review, args.manage, args.note, args.resolve, args.complete, args.status)):
        p.error('Autonomous running cannot be combined with management commands')
    args.goal_file = args.goal_file or ROOT / ('city_goal_autonomous.json' if args.autonomous else 'city_goal.json')
    args.state_dir = args.state_dir or ROOT / 'forts' / ('city-autonomy-progress' if args.autonomous else 'city-progress')
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    goal = json.loads(args.goal_file.read_text(encoding='utf-8-sig'))
    with ExitStack() as locks:
        if args.autonomous:
            locks.enter_context(lock(ROOT / 'autonomy-runtime'))
        locks.enter_context(lock(args.state_dir))
        loop = GoalLoop(Steward(config), goal, args.state_dir)
        if args.status:
            print(json.dumps(loop.memory, indent=2))
            return
        loop.steward.check_dfhack()
        if args.manage:
            while True:
                current = loop.milestone()
                print('\nGoal:', clean(goal['goal']))
                print('Current milestone:', current['id'] + ' - ' + current['title'] if current else 'Complete')
                if current:
                    print('Completion evidence needed:', current['criteria'])
                print('Pending proposal:', bool(loop.memory['pending']),
                      '| Uncertain submission:', loop.memory['uncertain'])
                choice = input('[r] Review  [n] Add note  [c] Confirm milestone  [u] Resolve uncertain order  [q] Quit: ').strip().lower()
                try:
                    if choice == 'q':
                        return
                    if choice == 'r':
                        loop.review()
                    elif choice == 'n':
                        loop.note(input('Progress or correction: '))
                    elif choice == 'c' and current:
                        evidence = input('Describe what you personally verified: ')
                        if input('Type COMPLETE ' + current['id'] + ' to confirm: ').strip() == 'COMPLETE ' + current['id']:
                            loop.complete(current['id'], evidence)
                    elif choice == 'u':
                        loop.note(input('After inspecting in-game orders, describe the actual outcome: '), resolve=True)
                except Exception as exc:
                    print('Blocked:', clean(str(exc)))
        if args.review:
            loop.review()
            return
        if args.note or args.resolve:
            loop.note(args.note or args.resolve, resolve=bool(args.resolve))
            return
        if args.complete:
            loop.complete(args.complete, args.evidence)
            return
        info = loop.steward.client().show(loop.steward.model)
        if getattr(info, 'remote_host', None) or getattr(info, 'remote_model', None):
            raise RuntimeError('Select a local Ollama model.')
        controller = None
        stop_file = ROOT / 'autonomy-runtime' / 'stop'
        if args.autonomous:
            from fortress_autonomy import AutonomousController
            controller = AutonomousController(loop, dry_run=args.dry_run,
                                              survival_only=args.survival_only)
            controller.use_planner = True
            controller.deliver_chronicle = True
            controller.tell_story = True
            controller.use_ladder = True
            controller.allow_automation = args.automation
            controller.allow_menus = args.menus or args.cautious
            controller.allow_publish = True  # Push to GitHub when a new fortress starts.
            controller.background_writing = True  # Stories never hold up the overseer.
            controller.rules_first = not args.cautious  # Survival by fixed rules, not model turns.
            controller.writer_model = config.get('writer_model')
            if config.get('story_writer') == 'claude':  # Claude writes the stories; Ollama is the fallback.
                from fortress_scribe import Scribe
                controller.scribe = Scribe(loop.directory, config.get('story_fallback_minutes', 45))
            if controller.writer_model:
                writer = loop.steward.client().show(controller.writer_model)
                if getattr(writer, 'remote_host', None) or getattr(writer, 'remote_model', None):
                    raise RuntimeError('Select a local Ollama writer_model.')
            stop_file.unlink(missing_ok=True)
            if args.hold_time and not args.dry_run:
                from fortress_management import pause_code
                initial=controller.observation()
                if 'ADMIN_PAUSED' not in loop.steward._run('lua',pause_code(initial)):
                    raise RuntimeError('Preparation pause not verified')
            if not args.dry_run and not args.hold_time:
                from fortress_management import PlayMonitor
                controller.observation()
                current=[p['id'] for p in controller.a['observation'].get('people',[])]
                if args.acknowledge_losses:
                    controller.a['survival_baseline_ids']=current
                    loop.event('human_acknowledged_losses', watched=current)
                baseline=controller.a.setdefault('survival_baseline_ids',current)
                loop.save()
                if args.reset_recovery:
                    loop.steward._run('lua','_G.dc_survival_recovery_budget=nil')
                    loop.event('human_reset_recovery_window')
                # Food, drink, need and re-pause checks apply in every mode.
                monitor = PlayMonitor(loop.steward, lambda: controller.a['observation'], stop_file.parent,
                                      strict_safety=True,baseline_ids=baseline,
                                      bounded_recovery=args.cautious and not args.no_recovery,
                                      journal=args.state_dir / 'survival-observations.jsonl',
                                      hold_seconds=None if args.cautious else 0,
                                      continuous=not args.cautious).start()
                locks.callback(monitor.close)
        mode = ('AUTONOMOUS DRY RUN' if args.dry_run else
                'AUTONOMOUS SURVIVAL-ONLY' if args.survival_only else
                'AUTONOMOUS ROUTINE ACTIONS' if controller else 'READ-ONLY')
        from fortress_capabilities import VERSION
        print('Dwarf Civilization controller version ' + VERSION, flush=True)
        print('Goal:', goal['goal'], '\n' + mode + ' goal loop. Ctrl+C stops; progress is saved.', flush=True)
        failures = 0
        n = 0
        restart_file = ROOT / 'autonomy-runtime' / 'restart'
        while args.cycles == 0 or n < args.cycles:
            if controller and stop_file.exists():
                print('Dwarf Civilization stopped. Progress is saved.', flush=True)
                break
            # A restart asked for (0.78.0): the overseer exits and "Keep Dwarf Civilization
            # Running" starts it again with the new code, no job runner needed.
            if controller and restart_file.exists():
                restart_file.unlink(missing_ok=True)
                print('Dwarf Civilization restarting on request. Progress is saved.', flush=True)
                break
            try:
                print(controller.cycle() if controller else loop.cycle(), flush=True)
                failures = 0
            except Exception as exc:
                if controller:
                    print(controller.failure(exc), flush=True)
                    if 'Could not connect' in str(exc):   # 0.100.396: a game that is gone is the keeper's to start again.
                        import fortress_revive
                        if fortress_revive.last_crash(loop.steward.game) and not fortress_revive.running():
                            print('The game has crashed. Progress is saved; the keeper starts it again.', flush=True)
                            break
                    if args.cycles and n + 1 >= args.cycles:
                        raise RuntimeError('Last requested cycle failed; the saved loop will retry on restart.')
                    n += 1
                    for _ in range(args.interval):
                        if stop_file.exists():
                            break
                        time.sleep(1)
                    continue
                failures += 1
                print('Cycle blocked:', clean(str(exc)), flush=True)
                if failures >= 3:
                    raise RuntimeError('Stopped after three consecutive errors. Fix the cause and restart.')
                if args.cycles and n + 1 >= args.cycles:
                    raise RuntimeError('Last requested cycle failed; see the error above.')
            n += 1
            if (not controller and loop.milestone() is None) or (args.cycles and n >= args.cycles):
                break
            for _ in range(args.interval):
                if controller and stop_file.exists():
                    break
                time.sleep(1)


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\nStopped. Saved progress will resume next time.')
    except Exception as exc:
        print('Stopped:', clean(str(exc)))
        raise SystemExit(1)
