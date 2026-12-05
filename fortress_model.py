"""Bounded local inference recovery; never retries a game action."""
import time


class ResilientLocalClient:
    def __init__(self, client, state, clock=time.monotonic):
        self.client, self.state, self.clock = client, state, clock

    def show(self, *args, **kwargs):
        return self.client.show(*args, **kwargs)

    def chat(self, **kwargs):
        options = dict(kwargs.get('options') or {})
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
