"""Preview, or deliberately apply, DFHack's own automation to a disposable test save.

Without --apply this only reads help text. Applying changes the loaded fortress.
"""
import argparse
import json

from fortress_ai import ROOT, Steward, clean

TOOLS = ('orders', 'seedwatch', 'autofarm', 'autochop')
COMMANDS = (('orders', 'import', 'library/basic'), ('enable', 'seedwatch'),
            ('enable', 'autofarm'), ('enable', 'autochop'))


def preview(steward):
    for tool in TOOLS:
        try:
            print('\n--- %s ---\n%s' % (tool, clean(steward._run('help', tool))[:700]))
        except Exception as exc:
            print('\n--- %s --- not available: %s' % (tool, clean(str(exc))))


def apply(steward, save, ask=input):
    state = steward.state()
    if not state.get('loaded') or not state.get('fort') or not state.get('paused'):
        raise RuntimeError('Load the test fortress and pause it first.')
    if state.get('save') != save:
        raise RuntimeError('Loaded save is "%s", not "%s". Nothing changed.' % (state.get('save'), save))
    print('This changes the loaded save "%s". Use only a disposable copy.' % clean(save))
    if ask('Type APPLY %s to continue: ' % save).strip() != 'APPLY ' + save:
        print('Cancelled. Nothing changed.')
        return False
    for command in COMMANDS:
        if steward.state() != state:
            raise RuntimeError('Game state changed; stopped before ' + ' '.join(command))
        steward.audit('automation_trial', command=list(command), save=save)
        print('> ' + ' '.join(command) + '\n' + clean(steward._run(*command)))
    print('Commands returned. Check in game that orders and settings appeared.')
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--save', help='Exact name of the disposable save that is loaded')
    args = parser.parse_args()
    if args.apply and not args.save:
        parser.error('--apply requires --save')
    steward = Steward(json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig')))
    if args.apply:
        apply(steward, args.save)
    else:
        preview(steward)


if __name__ == '__main__':
    main()
