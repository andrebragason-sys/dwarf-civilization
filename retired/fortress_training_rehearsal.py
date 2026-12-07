"""Real Ollama training choice against synthetic evidence; game access is forbidden."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_ai import ROOT,Steward
from fortress_training import step
from test_fortress_military import observation


def rehearse():
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client();decisions=[]
    class Model:
        def chat(self,**kwargs):
            response=client.chat(**kwargs);decisions.append(json.loads(response.message.content));return response
    o=observation(member_ids=(111,112))
    o['squads'][0].update(barracks_usable=True,current_routine=0,
        training_options=[{'routine_index':1,'months':[0,1,2,6,7,8],'minimums':[10]*6,'min_count':2}],rest_options=[0])
    steward=SimpleNamespace(model=config['model'],client=lambda:Model(),_run=Mock(side_effect=AssertionError('No game access')))
    c=SimpleNamespace(a={'deep_city':{'started':True}},steward=steward,dry_run=True,loop=Mock(),take_model_turn=lambda:True)
    with tempfile.TemporaryDirectory() as directory,patch('fortress_training.ROOT',Path(directory)),patch('fortress_training.run',return_value=o) as native:
        result=step(c,{'save':'synthetic','site':1,'versions':{'df':'synthetic'}})
        assert native.call_count==1
    steward._run.assert_not_called()
    report={'model':config['model'],'decisions':decisions,'result':result,'game_access':False,
            'passed':result in ('DRY RUN: configure staggered training.','Ollama deferred training.'),
            'selected_training':result=='DRY RUN: configure staggered training.',
            'boundary':'One eligible synthetic staggered preset or wait; no native training configuration, barracks use or rotation observed.'}
    (ROOT/'training-rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    report=rehearse();print(json.dumps(report,indent=2));raise SystemExit(0 if report['passed'] else 1)
