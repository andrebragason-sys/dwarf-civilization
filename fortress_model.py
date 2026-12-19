"""Bounded local inference recovery; never retries a game action."""
import hashlib
import inspect
import json
from pathlib import Path
import threading
import time

# Every chat call is recorded here (prompt, full reply, timing) for the live
# history page. fortress_loop sets it to <state folder>/ollama-calls.jsonl.
# Recording can never make a call fail.
CALL_LOG = None
# The fort as it stood when the call was made (0.100.39, the decision journal: game time,
# citizens, drink, food, mood bands). The overseer sets it once a cycle; fortress_decisions
# reads it back to see how each decision turned out a season later.
CONTEXT = None
_LOG_LOCK = threading.Lock()
_SEEN = set()  # (log, prompt id) pairs already written in full.


def _caller():
    for frame in inspect.stack()[2:8]:
        name = Path(frame.filename).stem
        if name != 'fortress_model':
            return '%s.%s' % (name, frame.function)
    return 'unknown'


def _text(content):
    return content if isinstance(content, str) else json.dumps(content, default=str)


def record_call(kwargs, started, response=None, error=None, caller='unknown'):
    if CALL_LOG is None:
        return
    try:
        messages = []
        for m in kwargs.get('messages') or []:
            role = m.get('role') if isinstance(m, dict) else getattr(m, 'role', '')
            content = _text(m.get('content') if isinstance(m, dict) else getattr(m, 'content', ''))
            # Long fixed system prompts are stored once by hash; see dfPrompt in history.
            if role == 'system' and len(content) > 400:
                key = hashlib.sha1(content.encode('utf-8')).hexdigest()[:12]
                entry = {'role': role, 'prompt_id': key}
                if (str(CALL_LOG), key) not in _SEEN:
                    entry['text'] = content
                    _SEEN.add((str(CALL_LOG), key))
                messages.append(entry)
            else:
                messages.append({'role': role, 'content': content})
        record = {'start': started, 'end': time.time(), 'seconds': round(time.time() - started, 2),
                  'caller': caller, 'model': kwargs.get('model'), 'options': kwargs.get('options'),
                  'format': 'schema' if isinstance(kwargs.get('format'), dict) else kwargs.get('format'),
                  'messages': messages}
        if isinstance(kwargs.get('format'), dict):
            # The answer's schema, stored once by hash like the system prompts, so a logged call can be
            # replayed exactly through another model (ollama_replay.py, 0.100.263).
            schema = json.dumps(kwargs['format'], sort_keys=True, default=str)
            key = hashlib.sha1(schema.encode('utf-8')).hexdigest()[:12]
            record['schema_id'] = key
            if (str(CALL_LOG), 'schema:' + key) not in _SEEN:
                record['schema'] = kwargs['format']
                _SEEN.add((str(CALL_LOG), 'schema:' + key))
        if CONTEXT:
            record['fort'] = dict(CONTEXT)
        if response is not None:
            message = getattr(response, 'message', None)
            record['reply'] = _text(getattr(message, 'content', '') or '')
            thinking = getattr(message, 'thinking', None)
            if thinking:
                record['thinking'] = thinking
            for key in ('prompt_eval_count', 'eval_count', 'total_duration', 'load_duration', 'eval_duration'):
                value = getattr(response, key, None)
                if value is not None:
                    record[key] = value
        if error is not None:
            record['error'] = str(error)[:2000]
            record['timeout'] = 'timed out' in str(error).lower() or 'timeout' in type(error).__name__.lower()
        with _LOG_LOCK, Path(CALL_LOG).open('a', encoding='utf-8') as f:
            f.write(json.dumps(record, default=str) + '\n')
    except Exception:
        pass


# Two context sizes (0.100.261). Most prompts are under 2,000 tokens; a 12,288 context for every call cost
# ~1.2 GB more memory (7.2 GB against 6.0 GB, `ollama ps`) on a laptop where the model already runs on the CPU.
# The large size is used only when a call needs it (the chronicle, the lessons review, long stories): each
# switch reloads the model (30-45 s), so there are two sizes only, and the small one is the usual.
NUM_CTX = 4096
NUM_CTX_LARGE = 12288
CHARS_PER_TOKEN = 3.0  # Measured 3.56 on 2,306 calls (p10 3.11): a safe overestimate of the tokens.


def context_for(messages, num_predict=None):
    """The smaller context if the prompt and the longest answer allowed fit in it, else the larger."""
    chars = 0
    for m in messages or []:
        chars += len(_text(m.get('content') if isinstance(m, dict) else getattr(m, 'content', '')) or '')
    need = chars / CHARS_PER_TOKEN + (num_predict or 512) + 64
    return NUM_CTX if need <= NUM_CTX else NUM_CTX_LARGE
KEEP_ALIVE = '60m'  # Stay loaded between calls; freed an hour after the overseer stops.


class ResilientLocalClient:
    def __init__(self, client, state, clock=time.monotonic):
        self.client, self.state, self.clock = client, state, clock

    def show(self, *args, **kwargs):
        return self.client.show(*args, **kwargs)

    def chat(self, **kwargs):
        started, caller = time.time(), _caller()
        sent = {}  # The options really sent (num_ctx, num_gpu), for the call log (0.100.261).
        try:
            response = self._chat(sent, **kwargs)
        except Exception as exc:
            record_call({**kwargs, **sent}, started, error=exc, caller=caller)
            raise
        record_call({**kwargs, **sent}, started, response=response, caller=caller)
        return response

    def _chat(self, sent, **kwargs):
        options = dict(kwargs.get('options') or {})
        # The context size is chosen here, never by the caller: Ollama reloads the whole model
        # (30-45 s on this laptop) whenever num_ctx changes between requests, so only two sizes
        # are used. And keep the model loaded between calls instead of unloading it after five minutes.
        options['num_ctx'] = context_for(kwargs.get('messages'), options.get('num_predict'))
        kwargs.setdefault('keep_alive', KEEP_ALIVE)
        cpu = self.clock() < self.state.get('cpu_until', 0)
        if cpu:
            options['num_gpu'] = 0
        request = {**kwargs, 'options': options}
        sent['options'] = options
        try:
            return self.client.chat(**request)
        except Exception as exc:
            message = str(exc).lower()
            # Authentication, schema, connection and timeout failures are not
            # GPU failures. Do not turn them into another expensive request.
            if cpu or not any(token in message for token in (
                    'cuda error', 'cuda out of memory', 'failed to allocate cuda')):
                raise
            self.state['cpu_until'] = self.clock() + 600
            self.state['reason'] = 'GPU inference failed; using CPU for ten minutes'
            print('Dwarf Civilization: GPU inference failed; retrying locally on CPU.', flush=True)
            sent['options'] = {**options, 'num_gpu': 0}
            return self.client.chat(**{**request, 'options': sent['options']})
