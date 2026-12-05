"""Real Ollama office decisions using synthetic rooms; no game access."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_ai import ROOT, Steward
from fortress_expansion import seed
from excavation_layouts import build_block
from office_layouts import office_tasks
from fortress_offices import step


def rehearse():
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client()
    calls=[]
    class Model:
        def chat(self,**kwargs):
            response=client.chat(**kwargs)
            calls.append(json.loads(response.message.content))
            return response
    graph=seed({'plan':{'x':100,'y':100,'z':10}})
    block=build_block(graph['nodes'][0]['room_bounds'],'east')
    node={'id':'starter:east','status':'complete','purpose':'office','office_for':101,
          'block':block,'room_bounds':block['room_bounds']}
    graph['nodes'].append(node)
    tasks=office_tasks(node)
    steward=SimpleNamespace(model=config['model'],client=lambda:Model(),
                            _run=Mock(side_effect=AssertionError('Game access forbidden')))
    c=SimpleNamespace(a={'expansion':graph},dry_run=True,steward=steward,
                      loop=Mock(),take_model_turn=lambda:True)
    snapshot={'save':'synthetic','site':1,'versions':{'df':'synthetic'},'citizens':7,'supplies':{'DRINK':100}}
    room={'safe':True,'target_current_administrator':True,'target_has_other_office':False,
          'owner_id':-1,'zone_id':-1,'furnished':False,'ready_to_assign':False,'candidates':[]}
    with tempfile.TemporaryDirectory() as directory, patch('fortress_offices.ROOT',Path(directory)), \
         patch('fortress_offices.facility_run',side_effect=AssertionError('Mutation forbidden')):
        states={t['id']:{'status':'ready'} for t in tasks}
        with patch('fortress_offices.run',return_value=room), patch('fortress_offices.inspect_many',return_value=states):
            furnishing=step(c,snapshot)
        room.update(zone_id=41,furnished=True,ready_to_assign=True,candidates=[{'id':101}])
        states={t['id']:{'status':'complete'} for t in tasks}
        with patch('fortress_offices.run',return_value=room), patch('fortress_offices.inspect_many',return_value=states):
            ownership=step(c,snapshot)
    steward._run.assert_not_called()
    passed=('DRY RUN' in furnishing and 'DRY RUN' in ownership and calls[-1]['unit_id']==101)
    report={'passed':passed,'game_access':False,'model':config['model'],'decisions':calls,
            'reported_decisions':[call.kwargs['decision'] for call in c.loop.event.call_args_list],
            'results':[furnishing,ownership],
            'explanation_policy':'Facility service emits a host-authored pending-selection description, never model completion claims. Raw model decisions below are not evidence of game outcomes.',
            'boundary':'Synthetic evidence and constrained choices; no native furnishing, assignment, office use or room-value acceptance.'}
    (ROOT/'office-rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    report=rehearse()
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['passed'] else 1)
