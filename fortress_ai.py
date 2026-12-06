"""Local, approval-based DFHack steward. Defaults to read-only proposals."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
JOBS = {'bed': 'ConstructBed', 'door': 'ConstructDoor',
        'table': 'ConstructTable', 'chair': 'ConstructThrone'}
# Fixed read-only Lua: model/user input is never interpolated into code.
STATE = ('print(require("json").encode({loaded=dfhack.isMapLoaded(),'
         'fort=dfhack.world.isFortressMode(),paused=df.global.pause_state,'
         'save=df.global.world.cur_savegame.save_dir,'
         'site=df.global.plotinfo.site_id}))')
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


class Steward:
    def __init__(self, config, allow_orders=False):
        self.exe = Path(config['dfhack_executable'])
        self.game = Path(config['df_directory'])
        self.model = config['model']
        self.allow_orders = allow_orders
        self.uncertain = False
        self.inference_recovery = {}
        self.interface_lock = threading.RLock()

    def _run(self, *args):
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
        if result.returncode:
            raise RuntimeError((result.stdout + result.stderr).strip())
        return result.stdout.strip()

    def state(self):
        return json.loads(self._run('lua', STATE))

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
