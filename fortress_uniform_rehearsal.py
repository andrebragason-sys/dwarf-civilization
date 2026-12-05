"""Real Ollama choice for one synthetic empty militia uniform profile."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_ai import ROOT, Steward
from fortress_uniforms import step
from test_fortress_uniforms import iron, military, uniforms


def rehearse():
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    client = Steward(config).client()
    decisions = []

    class Model:
        def chat(self, **kwargs):
            response = client.chat(**kwargs)
            decisions.append(json.loads(response.message.content))
            return response

    steward = SimpleNamespace(
        model=config['model'], client=lambda: Model(),
        _run=Mock(side_effect=AssertionError('Game access is forbidden in rehearsal')),
    )
    controller = SimpleNamespace(
        a={'deep_city': {'started': True}}, steward=steward, dry_run=True,
        loop=Mock(), take_model_turn=lambda: True,
    )
    snapshot = {'save': 'synthetic', 'site': 1, 'year': 250,
                'versions': {'df': 'synthetic'}}

    with tempfile.TemporaryDirectory() as directory, \
            patch('fortress_uniforms.ROOT', Path(directory)), \
            patch('fortress_uniforms.run', return_value=uniforms()) as uniform_native, \
            patch('fortress_uniforms.military_run', return_value=military()) as military_native, \
            patch('fortress_uniforms.iron_run', return_value=iron()) as iron_native:
        result = step(controller, snapshot)
        uniform_native.assert_called_once()
        military_native.assert_called_once()
        iron_native.assert_called_once()
    steward._run.assert_not_called()

    selected = decisions[0].get('choice_id') if decisions else None
    report = {
        'model': config['model'],
        'offered_choice_ids': ['7:0:111'],
        'decisions': decisions,
        'selected_choice_id': selected,
        'result': result,
        'game_access': False,
        'passed': selected == '7:0:111' and result == 'DRY RUN: configure initial iron uniform.',
        'boundary': 'Synthetic evidence only. One empty uniform profile had one member and a complete iron kit in stock. No native configuration was submitted, and pickup, wearing, training, or combat readiness was not tested.',
    }
    (ROOT / 'uniform-rehearsal.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    output = rehearse()
    print(json.dumps(output, indent=2))
    raise SystemExit(0 if output['passed'] else 1)
