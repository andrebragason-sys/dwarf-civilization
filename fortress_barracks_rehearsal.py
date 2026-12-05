"""Real Ollama barracks choices with synthetic rooms and game access disabled."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_ai import ROOT,Steward
from fortress_expansion import seed
from excavation_layouts import build_block
from fortress_barracks import step


def rehearse():
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client();decisions=[]
    class Model:
        def chat(self,**kwargs):
            response=client.chat(**kwargs);decisions.append(json.loads(response.message.content));return response
    graph=seed({'plan':{'x':100,'y':100,'z':10}})
    block=build_block(graph['nodes'][0]['room_bounds'],'east')
    graph['nodes'].append({'id':'starter:east','status':'complete','purpose':'barracks','squad_id':7,'block':block,'room_bounds':block['room_bounds']})
    steward=SimpleNamespace(model=config['model'],client=lambda:Model(),_run=Mock(side_effect=AssertionError('No game access')))
    c=SimpleNamespace(a={'expansion':graph},steward=steward,dry_run=True,loop=Mock(),take_model_turn=lambda:True)
    snapshot={'save':'synthetic','site':1,'versions':{'df':'synthetic'},'citizens':12,'supplies':{'DRINK':120}}
    room={'safe':True,'squad_exists':True,'zone_id':-1,'assigned':False,'assignable':True}
    def facility(steward,snapshot,mode,task):
        assert mode=='inspect','No mutations permitted'
        return {'status':'ready'}
    with tempfile.TemporaryDirectory() as directory,patch('fortress_barracks.ROOT',Path(directory)),patch('fortress_barracks.run',return_value=room),patch('fortress_barracks.facility_run',side_effect=facility):
        first=step(c,snapshot)
        room['zone_id']=41
        second=step(c,snapshot)
    steward._run.assert_not_called()
    report={'model':config['model'],'decisions':decisions,'results':[first,second],'game_access':False,
            'passed':all(r.startswith('DRY RUN') or r=='Ollama deferred barracks work.' for r in (first,second)),
            'selected_both_steps':first.startswith('DRY RUN') and second.startswith('DRY RUN'),
            'boundary':'Two constrained synthetic decisions; no live zone creation, squad assignment or training use.'}
    (ROOT/'barracks-rehearsal.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return report


if __name__=='__main__':
    report=rehearse();print(json.dumps(report,indent=2));raise SystemExit(0 if report['passed'] else 1)
