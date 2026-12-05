"""Run synthetic Lua allocation branches through Lua with real game APIs shadowed."""
import json
from fortress_ai import ROOT, Steward


def rehearse():
    s = Steward(json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig')))
    source = (ROOT / 'iron_allocation_fixture.lua').read_text(encoding='utf-8')
    observer = (ROOT / 'iron_equipment_observe.lua').read_text(encoding='utf-8')
    output = s._run('lua', source.replace('-- OBSERVER_INSERT', observer))
    marker = 'ALLOCATION_FIXTURE_RESULT:'
    if marker not in output:
        raise RuntimeError('Synthetic allocation checks failed: ' + output)
    cases = json.JSONDecoder().raw_decode(output.split(marker, 1)[1].lstrip())[0]
    report = {'cases': cases, 'passed': len(cases) == 7 and all(c['passed'] for c in cases),
              'boundary': 'Synthetic objects executed by native Lua; real game APIs shadowed. No actual uniform assignment or wearing acceptance.'}
    (ROOT / 'iron-allocation-fixtures.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    report = rehearse()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['passed'] else 1)
