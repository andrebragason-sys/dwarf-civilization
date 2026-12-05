"""Real Ollama choice for a synthetic iron-kit deficit; game access is blocked."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_ai import ROOT, Steward
from fortress_military import run as military_run
from fortress_iron import step
from test_fortress_military import observation as military_observation


SLOTS = ('armor', 'helm', 'pants', 'gloves', 'shoes', 'shield', 'battle_axe')


def rehearse():
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8-sig'))
    client = Steward(config).client()
    decisions = []

    class Model:
        def chat(self, **kwargs):
            response = client.chat(**kwargs)
            decisions.append(json.loads(response.message.content))
            return response

    iron_observation = {
        'supported': True, 'manager_present': True, 'forge_ready': True,
        'inventory_ambiguous': False, 'iron_bars': 3, 'fuel': 2,
        'drink': 120, 'citizens': 12, 'signature': 'synthetic-iron-signature',
        'year': 1, 'tick': 0,
        'stock': {slot: 0 for slot in SLOTS},
        'pending': {slot: 0 for slot in SLOTS},
        'orders': [], 'order_ids': [],
        'stock_ids': {slot: [] for slot in SLOTS},
        'reserved_ids': {slot: [] for slot in SLOTS},
        'allocated_items': [], 'excluded_items': [], 'allocation_conflicts': [],
    }
    military = military_observation(member_ids=(111, 112))
    military['squads'][0]['members'][0]['equipped']['armor'] = 0

    steward = SimpleNamespace(
        model=config['model'], client=lambda: Model(),
        _run=Mock(side_effect=AssertionError('Game access is forbidden in rehearsal')),
    )
    controller = SimpleNamespace(
        a={'deep_city': {'started': True}}, steward=steward, dry_run=True,
        loop=Mock(), take_model_turn=lambda: True,
    )
    snapshot = {'save': 'synthetic', 'site': 1, 'year': 1,
                'versions': {'df': 'synthetic'}}

    with tempfile.TemporaryDirectory() as directory, \
            patch('fortress_iron.ROOT', Path(directory)), \
            patch('fortress_iron.run', return_value=iron_observation) as iron_native, \
            patch('fortress_iron.military_run', return_value=military) as military_native:
        result = step(controller, snapshot)
        iron_native.assert_called_once()
        military_native.assert_called_once()
    steward._run.assert_not_called()

    offered_slots = ['armor']
    selected = decisions[0].get('slot') if decisions else None
    report = {
        'model': config['model'],
        'offered_slots': offered_slots,
        'decisions': decisions,
        'selected_slot': selected,
        'result': result,
        'game_access': False,
        'passed': selected == 'armor' and result == 'DRY RUN: order one iron armor job.',
        'boundary': 'Synthetic evidence only. The sole choice is one fixed iron breastplate work order; no work order was submitted, and no production, stock, equipping, or readiness was tested in game.',
    }
    (ROOT / 'iron-rehearsal.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    result = rehearse()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
