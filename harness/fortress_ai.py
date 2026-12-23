"""Local, approval-based DFHack steward. Defaults to read-only proposals."""
import argparse
import json
import time
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
JOBS = {'bed': 'ConstructBed', 'door': 'ConstructDoor',
        'table': 'ConstructTable', 'chair': 'ConstructThrone'}
# Fixed read-only Lua: model/user input is never interpolated into code.
STATE = ('print(require("json").encode({loaded=dfhack.isMapLoaded(),'
         'fort=dfhack.world.isFortressMode(),paused=df.global.pause_state,'
         'save=df.global.world.cur_savegame.save_dir,'
         'site=df.global.plotinfo.site_id,'
         'region_z=dfhack.isMapLoaded() and df.global.world.map.region_z or nil,'
         'map_w=dfhack.isMapLoaded() and df.global.world.map.x_count or nil}))')  # 0.100.295: for Elevation
PROMPT = '''You are a local Dwarf Fortress steward. Return only JSON with exactly
message (plain text), item (bed, door, table, chair, or empty string), and amount
(integer 1-100 for an order; 0 for conversation). Propose at most one order.
Never claim an action succeeded or invent fortress inventory. You cannot build
rooms, move units, or execute commands. Materials are unspecified and chosen
by the workshop. Explain this when proposing an order. Execution needs human
approval. State supplied by the application is the only live information.'''


def validate(plan):
    if not isinstance(plan, dict) or set(plan) != {'message', 'item', 'amount'}:
        raise ValueError('Invalid response fields')
    if not isinstance(plan['message'], str) or len(plan['message']) > 4000:
        raise ValueError('Invalid message')
    if not isinstance(plan['item'], str) or type(plan['amount']) is not int:
        raise ValueError('Invalid item or quantity')
    if plan['item'] == '' and plan['amount'] == 0:
        return plan
    if plan['item'] not in JOBS or not 1 <= plan['amount'] <= 100:
        raise ValueError('Only 1-100 beds, doors, tables, or chairs are permitted')
    return plan


def clean(text):
    return ''.join(c for c in text if c in '\n\t' or (c.isprintable() and ord(c) != 127))


# The breadcrumb (0.100.91; owner 2026-12-13 after the game closed at 11:22 with no crash report).
CURRENT = {'service': None}
BREADCRUMB = {'on': False}  # Switched on by the overseer (fortress_loop.main); tests leave the real log alone.
SAVE_GUARD = 'df.global.world.cur_savegame.save_dir~=p.save or '
CRUMBS = ROOT / 'autonomy-runtime' / 'calls.log'


def _what(args):
    if len(args) == 2 and args[0] == 'lua':
        lines = args[1].split('\n')
        for line in lines[:6]:
            if line.startswith('--'):
                return line[2:].strip()[:90]
        return lines[0][:90]
    return ' '.join(str(a) for a in args)[:90]


def breadcrumb(args):
    if not BREADCRUMB['on']:
        return {'t': None, 'service': None, 'what': None, 'off': True}
    crumb = {'t': time.strftime('%H:%M:%S'), 'service': CURRENT.get('service'), 'what': _what(args)}
    try:
        line = '%s start %s | %s\n' % (crumb['t'], crumb['service'], crumb['what'])
        if CRUMBS.exists() and CRUMBS.stat().st_size > 400000:
            keep = CRUMBS.read_text(encoding='utf-8', errors='replace')[-100000:]
            CRUMBS.write_text(keep, encoding='utf-8')
        with open(CRUMBS, 'a', encoding='utf-8') as f:
            f.write(line)
    except OSError:
        pass
    return crumb


def breadcrumb_end(crumb, how):
    if crumb.get('off'):
        return
    try:
        with open(CRUMBS, 'a', encoding='utf-8') as f:
            f.write('%s end   %s | %s | %s\n' % (time.strftime('%H:%M:%S'), crumb['service'], crumb['what'], how))
    except OSError:
        pass


class Steward:
    def __init__(self, config, allow_orders=False):
        self.exe = Path(config['dfhack_executable'])
        self.game = Path(config['df_directory'])
        self.model = config['model']
        self.allow_orders = allow_orders
        self.uncertain = False
        self.inference_recovery = {}
        self.interface_lock = threading.RLock()
        # A standing link inside the game (bridge.lua), off unless config.json says "bridge": true.
        self.use_bridge = bool(config.get('bridge', False))
        self._bridge = None       # None: not installed by this process; 'new': installed, unproven; 'ok': proven.
        self._bridge_tried = 0
        self._bridge_serial = 0

    BRIDGE_PROVE = 3     # Seconds a newly installed bridge has to pick up its first request.
    BRIDGE_WAIT = 90     # Seconds a proven bridge may take: the game's autosave freezes it for a while.

    def _bridge_install(self):
        """Install bridge.lua as a DFHack script and run it every frame (through dfhack-run, once)."""
        self._bridge_tried = time.time()
        source = (ROOT / 'lua' / 'bridge.lua').read_text(encoding='utf-8')
        literal = '"' + ''.join('\\%03d' % b for b in source.encode('utf-8')) + '"'
        code = ("local src=" + literal + ";"
                "dfhack.filesystem.mkdir_recursive('dfhack-config/claude-bridge');"
                "local path='dfhack-config/scripts/claude-bridge.lua';"
                "local f=io.open(path,'r');local old=f and f:read('*a');if f then f:close() end;"
                "if old~=src then f=assert(io.open(path,'w'));f:write(src);f:close() end;"
                "dfhack.run_command('repeat','--name','claude-bridge','--time','1','--timeUnits','frames','--command','[','claude-bridge',']');"
                "print('BRIDGE_INSTALLED')")
        command_root = ROOT / 'autonomy-runtime' / 'commands'
        command_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='bridge-', dir=command_root) as directory:
            script = Path(directory) / 'command.lua'
            script.write_text(code, encoding='utf-8')
            result = subprocess.run([str(self.exe), 'lua', '-f', str(script)], cwd=self.game, capture_output=True,
                                    text=True, encoding='utf-8', errors='replace', timeout=20, shell=False)
        if 'BRIDGE_INSTALLED' in result.stdout:
            self._bridge = 'new'

    def _bridge_run(self, source):
        """Run Lua through the standing link. Returns its output, or None if the
        request was never picked up (it is then withdrawn: nothing ran)."""
        folder = self.game / 'dfhack-config' / 'claude-bridge'
        command_root = ROOT / 'autonomy-runtime' / 'commands'
        command_root.mkdir(parents=True, exist_ok=True)
        self._bridge_serial += 1
        ident = '%d-%d' % (os.getpid(), self._bridge_serial)
        request, response = folder / 'request.txt', folder / ('response-%s.txt' % ident)
        with tempfile.TemporaryDirectory(prefix='native-', dir=command_root) as directory:
            script = Path(directory) / 'command.lua'
            script.write_text(source, encoding='utf-8')
            pending = folder / ('request-%s.tmp' % ident)
            pending.write_text('%s\n%s\n' % (ident, str(script).replace('\\', '/')), encoding='utf-8')
            # 0.100.483: two may speak to the game at once: the other's message is let through first, and Windows refuses the move for
            # as long as the game holds the file open.
            limit = self.BRIDGE_WAIT if self._bridge == 'ok' else self.BRIDGE_PROVE
            asked = time.time()
            while True:
                try:
                    if time.time() - asked >= limit:
                        os.replace(pending, request)          # nobody took the other's message all that time: it is dead
                    elif os.name == 'nt':
                        os.rename(pending, request)           # 0.100.484: refused while another's message lies there, in one stroke
                    elif request.exists():
                        raise FileExistsError(str(request))
                    else:
                        os.replace(pending, request)
                    break
                except (PermissionError, FileExistsError):
                    if time.time() - asked >= limit + 10:
                        raise
                    time.sleep(0.05)
            started = time.time()
            while True:
                if response.exists():
                    try:
                        text = response.read_text(encoding='utf-8', errors='replace')
                        response.unlink()
                    except OSError:
                        time.sleep(0.02)
                        continue
                    self._bridge = 'ok'
                    return text.strip()
                waited = time.time() - started
                if waited >= limit and request.exists():
                    try:
                        request.unlink()  # Still there: the game never took it, so nothing ran.
                    except OSError:
                        continue
                    was_proven = self._bridge == 'ok'
                    self._bridge = None
                    if was_proven:
                        raise subprocess.TimeoutExpired('claude-bridge', limit)
                    return None
                if waited >= self.BRIDGE_WAIT + 30:
                    self._bridge = None  # Taken but never answered: it may have run.
                    raise subprocess.TimeoutExpired('claude-bridge', waited)
                time.sleep(0.02)

    def _run(self, *args):
        """Every call to the game, with a breadcrumb (0.100.91): before it runs, the service and the
        script are written to autonomy-runtime/last-call.json and appended to calls.log; after it, the
        end is marked. If the game closes, the last line that never ended names the call."""
        crumb = breadcrumb(args)
        try:
            out = self._run_inner(*args)
        except BaseException as exc:
            breadcrumb_end(crumb, 'failed: ' + str(exc)[:80].replace('\n', ' '))
            raise
        breadcrumb_end(crumb, 'ok')
        return out

    def _run_inner(self, *args):
        if len(args) == 2 and args[0] == 'lua' and SAVE_GUARD in args[1]:
            # 0.100.96: an autosave renames the save ("autosave 1", "autosave 2"...), and every script that
            # compared the save's name failed as "Different fortress loaded" until the next cycle (Raptorpicks:
            # 33 rollovers, a burst of failures each). The site is still checked here, and the overseer checks
            # the fort's identity (world, site, citizens) every cycle before any service runs.
            args = (args[0], args[1].replace(SAVE_GUARD, ''))
        with self.interface_lock:
            if self.use_bridge and len(args) == 2 and args[0] == 'lua':
                if self._bridge is None and time.time() - self._bridge_tried > 60:
                    try:
                        self._bridge_install()
                    except Exception:
                        pass  # The old way still works.
                if self._bridge:
                    answer = self._bridge_run(args[1])
                    if answer is not None:
                        return answer
        with self.interface_lock:
            # Windows limits command-line size. DFHack's documented -f route
            # keeps large fixed Lua guards intact without splitting execution.
            if len(args)==2 and args[0]=='lua' and len(args[1])>6000:
                command_root=ROOT/'autonomy-runtime'/'commands'
                command_root.mkdir(parents=True,exist_ok=True)
                with tempfile.TemporaryDirectory(prefix='native-',dir=command_root) as directory:
                    script=Path(directory)/'command.lua'
                    script.write_text(args[1],encoding='utf-8')
                    result = subprocess.run([str(self.exe),'lua','-f',str(script)],cwd=self.game,
                                            capture_output=True,text=True,encoding='utf-8',
                                            errors='replace',timeout=20,shell=False)
            else:
                result = subprocess.run([str(self.exe), *args], cwd=self.game,
                                        capture_output=True, text=True, encoding='utf-8',
                                        errors='replace', timeout=20, shell=False)
        CURRENT['gone'] = CURRENT.get('gone', 0) + 1 if result.returncode and 'Could not connect' in result.stdout + result.stderr else 0
        if result.returncode:
            raise RuntimeError((result.stdout + result.stderr).strip())
        return result.stdout.strip()

    def state(self):
        result = json.loads(self._run('lua', STATE))
        if isinstance(result.get('region_z'), int):
            # 0.100.295: the game's Elevation readout is z + region_z - 100 (Brassvessels: z115 reads "Elevation -14",
            # region_z -29); levels are named by it (owner, 2026-12-20 13:13).
            import fortress_rules
            fortress_rules.ELEVATION_OFFSET = result['region_z'] - 100
            fortress_rules.MAP_W = result.get('map_w') or fortress_rules.MAP_W
        return result

    def check_dfhack(self):
        self._run('help', 'workorder')
        names = set(re.findall(r'=\s*(\w+)', self._run('workorder', '--listtypes', 'job_type')))
        missing = set(JOBS.values()) - names
        if missing:
            raise RuntimeError('Unsupported installed job types: ' + ', '.join(sorted(missing)))
        return self.state()

    def client(self, timeout=180):
        from ollama import Client
        from fortress_model import ResilientLocalClient
        return ResilientLocalClient(
            Client(host='http://127.0.0.1:11434', timeout=timeout, trust_env=False), self.inference_recovery)

    def propose(self, request, state):
        response = self.client().chat(model=self.model, messages=[
            {'role': 'system', 'content': PROMPT},
            {'role': 'user', 'content': json.dumps({'state': state, 'request': request})}],
            format='json', think=False, options={'temperature': 0, 'num_predict': 512})
        return validate(json.loads(response.message.content))

    def audit(self, event, **data):
        with (ROOT / 'actions.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(),
                                'event': event, **data}) + '\n')

    def offer(self, plan, state, ask=input):
        validate(plan)
        print(clean(plan['message']))
        if not plan['item']:
            return 'advice'
        job, amount = JOBS[plan['item']], plan['amount']
        print(f'Proposed: workorder {job} {amount} (material unspecified).')
        if not self.allow_orders:
            print('READ-ONLY: no order sent. Use the approval launcher to enable prompts.')
            return 'read_only'
        if self.uncertain:
            raise RuntimeError('Earlier outcome is unknown. Inspect game orders before restarting.')
        if not state.get('loaded') or not state.get('fort') or not state.get('paused'):
            raise RuntimeError('Load and manually pause your fortress before approving orders.')
        token = f'APPROVE {job} {amount}'
        if ask(f'Type {token} to send this one order, or Enter to cancel: ').strip() != token:
            print('Cancelled.')
            return 'cancelled'
        if self.state() != state:
            raise RuntimeError('Fortress state changed; request a fresh proposal.')
        self.audit('approved', job=job, amount=amount, state=state)
        try:
            output = self._run('workorder', job, str(amount))
        except Exception:
            self.uncertain = True
            self.audit('outcome_unknown', job=job, amount=amount)
            raise RuntimeError('Outcome unknown. Do not retry; inspect in-game orders first.')
        self.audit('command_returned', job=job, amount=amount, output=output)
        print('DFHack returned (verify the order in game):\n' + clean(output))
        return 'submitted'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-orders', action='store_true')
    parser.add_argument('--check', action='store_true', help='Read-only connectivity checks')
    parser.add_argument('--smoke-test', action='store_true', help='Generate a proposal without execution')
    args = parser.parse_args()
    if not (ROOT / 'config.json').exists() and (ROOT / 'config.example.json').exists():
        # A fresh copy of the repository: start from the example (edit df_directory to your game's folder).
        import shutil
        shutil.copyfile(ROOT / 'config.example.json', ROOT / 'config.json')
        print('config.json created from config.example.json; check df_directory and dfhack_executable')
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    steward = Steward(config, args.allow_orders and not (args.check or args.smoke_test))
    failures = []
    state = None
    try:
        state = steward.check_dfhack()
        print('DFHack OK:', json.dumps(state))
    except Exception as exc:
        failures.append('DFHack: ' + str(exc))
    try:
        info = steward.client().show(steward.model)
        if getattr(info, 'remote_host', None) or getattr(info, 'remote_model', None):
            raise RuntimeError('Cloud models are not permitted; select a local model.')
        print('Ollama model OK:', steward.model)
    except Exception as exc:
        failures.append('Ollama: ' + str(exc))
    if failures:
        print('\n'.join(failures))
        return 1
    if args.smoke_test:
        steward.offer(steward.propose('Propose 2 beds; do not execute anything.', state), state)
        return 0
    if args.check:
        return 0
    print('Approval mode.' if args.allow_orders else 'Read-only proposal mode.')
    print('Type exit to quit. Only four furniture order types are supported.')
    while True:
        try:
            request = input('\nOverseer > ').strip()
            if request.lower() in {'exit', 'quit'}:
                return 0
            if request:
                state = steward.state()
                steward.offer(steward.propose(request, state), state)
        except (EOFError, KeyboardInterrupt):
            return 0
        except Exception as exc:
            print('Stopped action:', clean(str(exc)))


if __name__ == '__main__':
    sys.exit(main())
