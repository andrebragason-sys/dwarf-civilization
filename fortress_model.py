"""Bounded local inference recovery; never retries a game action."""
import time


# Large enough for the annual chronicle, the biggest prompt.
NUM_CTX = 12288
KEEP_ALIVE = '60m'  # Stay loaded between calls; freed an hour after the overseer stops.


class ResilientLocalClient:
    def __init__(self, client, state, clock=time.monotonic):
        self.client, self.state, self.clock = client, state, clock

    def show(self, *args, **kwargs):
        return self.client.show(*args, **kwargs)

    def chat(self, **kwargs):
        options = dict(kwargs.get('options') or {})
        # One context size for every call: Ollama reloads the whole model (30-45 s
        # on this laptop) whenever num_ctx changes between requests. And keep the
        # model loaded between calls instead of unloading it after five minutes.
        options['num_ctx'] = NUM_CTX
        kwargs.setdefault('keep_alive', KEEP_ALIVE)
        cpu = self.clock() < self.state.get('cpu_until', 0)
        if cpu:
            options['num_gpu'] = 0
        request = {**kwargs, 'options': options}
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
            return self.client.chat(**{**request, 'options': {**options, 'num_gpu': 0}})
