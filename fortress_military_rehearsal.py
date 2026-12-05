"""Exercise real Ollama recruitment choices with synthetic evidence and no game access."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from fortress_ai import ROOT, Steward
from fortress_military import step
from test_fortress_military import observation


def rehearse():
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client();calls=[]
    class Model:
        def chat(self,**kwargs):
            response=client.chat(**kwargs)
            calls.append(json.loads(response.message.content))
            return response
    steward=SimpleNamespace(model=config['model'],client=lambda:Model(),
                            _run=Mock(side_effect=AssertionError('Game access forbidden')))
    controller=SimpleNamespace(steward=steward,a={'deep_city':{'started':True}},dry_run=True,
                               loop=Mock(),take_model_turn=lambda:True)
    sample=observation(candidates=(102,103))
    sample['candidates'][1].update(axe_skill=0,armor_skill=0)
    snapshot={'save':'synthetic','site':1,'versions':{'df':'synthetic'}}
    with tempfile.TemporaryDirectory() as directory, patch('fortress_military.ROOT',Path(directory)), \
         patch('fortress_military.run',return_value=sample) as native:
        result=step(controller,snapshot)
        assert native.call_count==1
    steward._run.assert_not_called()
    report={'model':config['model'],'decisions':calls,'result':result,'game_access':False,
            'passed':result.startswith('DRY RUN') or result=='Ollama deferred recruitment.',
            'selected_recruit':result.startswith('DRY RUN'),
            'boundary':'Constrained choice among synthetic observed candidates or wait. No squad creation, appointment, recruitment, gear or training tested in game.'}
    (ROOT/'military-rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    report=rehearse();print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['passed'] else 1)
