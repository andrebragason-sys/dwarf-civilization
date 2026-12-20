import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest.mock import Mock
from fortress_model import NUM_CTX, NUM_CTX_LARGE, ResilientLocalClient


class ModelRecoveryTests(unittest.TestCase):
    def test_gpu_error_retries_inference_on_cpu_and_preserves_options(self):
        inner=Mock();inner.chat.side_effect=[RuntimeError('CUDA error: shared object initialization failed'),'ok','again']
        state={};client=ResilientLocalClient(inner,state,lambda:100)
        options={'temperature':0,'num_predict':200}
        self.assertEqual(client.chat(model='local',options=options),'ok')
        self.assertEqual(client.chat(model='local',options=options),'again')
        self.assertNotIn('num_gpu',options)
        self.assertEqual(inner.chat.call_args_list[1].kwargs['options'],{**options,'num_ctx':NUM_CTX,'num_gpu':0})
        self.assertEqual(inner.chat.call_args_list[1].kwargs['keep_alive'],'60m')
        self.assertEqual(inner.chat.call_args_list[2].kwargs['options']['num_gpu'],0)

    def test_every_call_uses_one_context_size_and_stays_loaded(self):
        inner=Mock();client=ResilientLocalClient(inner,{},lambda:100)
        client.chat(model='local',options={'num_ctx':4096});client.chat(model='local',options={'num_ctx':16384},keep_alive='5m')
        self.assertEqual({c.kwargs['options']['num_ctx'] for c in inner.chat.call_args_list},{NUM_CTX})
        self.assertEqual([c.kwargs['keep_alive'] for c in inner.chat.call_args_list],['60m','5m'])

    def test_a_long_prompt_gets_the_large_context(self):
        inner=Mock();client=ResilientLocalClient(inner,{})
        client.chat(model='local',messages=[{'role':'user','content':'x'*20000}],options={'num_predict':800})
        client.chat(model='local',messages=[{'role':'user','content':'short'}],options={'num_predict':200})
        self.assertEqual([c.kwargs['options']['num_ctx'] for c in inner.chat.call_args_list],[NUM_CTX_LARGE,NUM_CTX])

    def test_non_gpu_error_is_not_retried(self):
        for error in (TimeoutError('timeout'),RuntimeError('model not found')):
            inner=Mock();inner.chat.side_effect=error
            with self.assertRaises(type(error)):
                ResilientLocalClient(inner,{}).chat(model='local')
            self.assertEqual(inner.chat.call_count,1)

    def test_cpu_failure_propagates_without_an_endless_retry(self):
        inner=Mock();inner.chat.side_effect=RuntimeError('CUDA error')
        with self.assertRaises(RuntimeError):
            ResilientLocalClient(inner,{},lambda:100).chat(model='local')
        self.assertEqual(inner.chat.call_count,2)

    def test_cpu_cooldown_expires(self):
        inner=Mock()
        ResilientLocalClient(inner,{'cpu_until':50},lambda:100).chat(model='local')
        self.assertNotIn('num_gpu',inner.chat.call_args.kwargs['options'])


class CallLogSchemaTests(unittest.TestCase):
    def test_the_answer_schema_is_logged_once_by_hash(self):
        import json, tempfile, fortress_model
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            real = fortress_model.CALL_LOG
            fortress_model.CALL_LOG = str(Path(d, 'calls.jsonl'))
            try:
                client = ResilientLocalClient(Mock(), {})
                form = {'type': 'object', 'properties': {'answer': {'type': 'string', 'enum': ['accept', 'deny']}}}
                client.chat(model='local', format=form, messages=[{'role': 'user', 'content': 'x'}], options={'num_predict': 50})
                client.chat(model='local', format=form, messages=[{'role': 'user', 'content': 'y'}], options={'num_predict': 50})
                rows = [json.loads(l) for l in Path(fortress_model.CALL_LOG).read_text(encoding='utf-8').splitlines()]
            finally:
                fortress_model.CALL_LOG = real
        self.assertEqual(rows[0]['schema'], form)
        self.assertNotIn('schema', rows[1])
        self.assertEqual(rows[0]['schema_id'], rows[1]['schema_id'])
        self.assertEqual(rows[0]['options']['num_ctx'], 4096)   # The options really sent.
