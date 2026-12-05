"""Real Ollama commander selection, with only synthetic evidence and no game access."""
import json
from types import SimpleNamespace
from unittest.mock import Mock
from fortress_ai import ROOT,Steward
from fortress_command import filtered_chooser
from fortress_ui import choose_candidate


def rehearse():
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client()
    steward=SimpleNamespace(model=config['model'],client=lambda:client,
                            _run=Mock(side_effect=AssertionError('Game access forbidden')))
    chooser={'administrator':{'role':'MILITIA_COMMANDER','candidates':[
        {'unit_id':101,'name':'Essential brewer','skill_evidence':'Expert leader'},
        {'unit_id':102,'name':'Citizen A','skill_evidence':'No relevant skills'},
        {'unit_id':103,'name':'Citizen B','skill_evidence':'No relevant skills'}]}}
    observation={'candidates':[{'id':101},{'id':102},{'id':103}],'protected_ids':[101]}
    filtered=filtered_chooser(chooser,observation)
    result=choose_candidate(steward,filtered)
    steward._run.assert_not_called()
    report={'model':config['model'],'passed':result['unit_id'] in (102,103),'decision':result,
            'eligible_ids':[c['unit_id'] for c in filtered['administrator']['candidates']],
            'game_access':False,'boundary':'Selection among two equally skilled synthetic candidates after protected-worker exclusion. No appointment, squad creation or leadership linkage performed.'}
    (ROOT/'command-rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    report=rehearse();print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['passed'] else 1)
