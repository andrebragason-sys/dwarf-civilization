"""Exercise detached native uniform structures; never attach them to the world."""
import json
from fortress_ai import ROOT, Steward


def rehearse():
    steward = Steward(json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig')))
    source = (ROOT / 'uniform_profile_fixture.lua').read_text(encoding='utf-8')
    source = source.replace('-- UNIFORM_SOURCE_INSERT', (ROOT / 'uniform_action.lua').read_text(encoding='utf-8'))
    before = steward.state()
    result = steward._run('lua', source)
    after = steward.state()
    report = {'passed': 'UNIFORM_FIXTURE_OK' in result and before == after,
              'output': result, 'before': before, 'after': after,
              'boundary': 'Detached native position/specification objects; real mutable global targets shadowed. No live uniform, pickup, clothing replacement or training acceptance.'}
    (ROOT / 'uniform-profile-rehearsal.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    report = rehearse()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['passed'] else 1)
