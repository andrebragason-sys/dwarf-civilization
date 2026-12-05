"""Run real local Ollama against synthetic survival scenarios; never access DFHack."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import unittest

from fortress_ai import ROOT, Steward
from test_survival_scenarios import SurvivalScenarios


def run_rehearsal(output):
    config=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
    client=Steward(config).client()
    calls=[]

    class ModelClient:
        def chat(self,**kwargs):
            started=time.monotonic()
            row={'scenario':active_case[0],
                 'eligible':kwargs['format']['properties']['action']['enum']}
            calls.append(row)
            try:
                response=client.chat(**kwargs)
                row['response']=response.message.content
                return response
            except Exception as exc:
                row['error']=str(exc)
                raise
            finally:row['seconds']=round(time.monotonic()-started,2)

    active_case=['']
    class RealModelScenarios(SurvivalScenarios):
        def restart(self):
            super().restart()
            active_case[0]=self._testMethodName
            # Keep the scenario's fail-closed game adapter and synthetic state.
            # Replace only its model client, using the production local client.
            self.c.steward.model=config['model']
            self.c.steward.client=lambda:ModelClient()

    suite=unittest.TestSuite(RealModelScenarios(name) for name in (
        'test_gather_restart_brew_replenish_without_claiming_causation',
        'test_lost_gather_and_brew_receipts_survive_two_restarts',
        'test_missing_ingredients_and_disappeared_order_never_claim_recovery',
        'test_stop_file_after_restart_prevents_observation_and_actions'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report={'created_at':datetime.now(timezone.utc).isoformat(),'model':config['model'],
            'passed':result.wasSuccessful(),'scenarios_run':result.testsRun,
            'failures':[{'scenario':str(test),'traceback':detail} for test,detail in result.failures],
            'errors':[{'scenario':str(test),'traceback':detail} for test,detail in result.errors],
            'model_calls':calls,'game_access':False,
            'validation_boundary':'Real Ollama schema compliance within controller-filtered choices and synthetic observations. '
                'Several choices are constrained to one action. This does not prove independent strategic judgment, Lua execution, '
                'harvesting mechanics, seasonal survival, or complete autonomy.'}
    Path(output).write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'model-rehearsal.json')
    args=parser.parse_args()
    raise SystemExit(0 if run_rehearsal(args.output)['passed'] else 1)
