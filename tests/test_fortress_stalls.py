"""The stall detector and the local model's tools (0.100.370)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, create_autospec, patch

import fortress_stalls as fs

DAY = fs.DAY
SNAP = {'save': 's', 'site': 1, 'year': 0, 'tick': 0}


class Growing(unittest.TestCase):
    def test_wool_that_grows_is_no_stall(self):
        """0.100.451."""
        order = lambda name: {'id': 5, 'name': name, 'active': True, 'left': 2, 'jobs': 0}
        self.assertEqual(fs.marks({'orders': [order('ShearCreature')]}), {})
        self.assertEqual(list(fs.marks({'orders': [order('SpinThread')]})), ['order:5'])


class Fort:
    """A fort whose clay order never moves until it is taken off the list."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.orders = [{'id': 76, 'name': 'CollectClay', 'left': 2, 'total': 2, 'active': True, 'jobs': 0}]
        self.did, self.asked = [], []
        self.c = SimpleNamespace(a={'skills': {}}, loop=MagicMock(), dry_run=False, steward=MagicMock(model='m'))
        # The real log's own signature: an event may not carry a field called `kind` (0.100.371: one did, and was lost).
        from fortress_loop import GoalLoop
        self.c.loop.event = create_autospec(GoalLoop.event.__get__(object()), side_effect=lambda *a, **k: None)
        self.c.steward.client.return_value.chat.side_effect = self.chat

    def chat(self, **kw):
        self.asked.append(kw)
        if not self.answers:
            raise TimeoutError('slow')
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.answers.pop(0))))

    def call(self, steward, snapshot, mode, **extra):
        if mode == 'scan':
            return {'orders': list(self.orders), 'jobs': [], 'buildings': [], 'idle': 100}
        if mode == 'why':
            return {'name': 'CollectClay', 'jobs': [], 'called_off': [{'what': 'Need valid, active clay collection zone.', 'times': 54}]}
        if mode == 'look':
            return {'answer': [{'what': 'x', 'times': 1}]}
        self.did.append((extra['act'], extra['id']))
        if extra['act'] == 'cancel_order':
            self.orders.clear()
        return {'ok': True}

    def day(self, n):
        with patch.object(fs, 'call', self.call), patch.object(fs, 'idle', return_value=False), \
                patch('fortress_decision_health.read_tail', return_value=[]), patch('fortress_workaround.note') as self.note:
            return fs.step(self.c, dict(SNAP, tick=n * DAY + 1))

    def events(self, name):
        return [k[1] for k in self.c.loop.event.call_args_list if k[0][0] == name]


class Stalls(unittest.TestCase):
    def test_the_model_looks_then_acts_and_the_result_is_judged(self):
        f = Fort([{'tool': 'look_cancels', 'word': 'clay', 'reason': 'why'}, {'tool': 'cancel_order', 'reason': 'no clay here'}])
        self.assertIsNone(f.day(0))
        self.assertIsNone(f.day(4))
        self.assertIn('taken off the list', f.day(5))
        self.assertEqual(f.did, [('cancel_order', 76)])
        self.assertEqual(f.events('stall_handled')[0]['by'], 'ollama')
        self.assertEqual(f.events('stall_handled')[0]['looked'][0]['tool'], 'look_cancels')
        f.day(6)
        self.assertEqual(f.events('stall_solved')[0]['tool'], 'cancel_order')

    def test_a_silent_model_never_holds_the_fort_up(self):
        f = Fort([])
        f.day(0)
        self.assertIsNotNone(f.day(5))
        self.assertEqual(f.events('stall_handled')[0]['by'], 'rules')

    def test_what_failed_is_told_and_not_offered_again(self):
        f = Fort([{'tool': 'wait', 'reason': 'later'}, {'tool': 'cancel_order', 'reason': 'now'}])
        f.day(0); f.day(5)
        self.assertIsNone(f.day(6))              # still within its patience
        f.day(9)
        last = f.asked[-1]
        self.assertNotIn('wait', last['format']['properties']['tool']['enum'])
        self.assertIn('still stood there', last['messages'][1]['content'])
        f.note.assert_any_call('stall_order', 'wait', False)

    def test_a_look_that_fails_does_not_end_the_talk(self):
        f = Fort([{'tool': 'look_stock', 'kind': 'CLOTH', 'reason': 'x'}, {'tool': 'cancel_order', 'reason': 'no'}])
        real = f.call
        f.call = lambda s, n, mode, **k: (_ for _ in ()).throw(RuntimeError('No stall receipt')) if mode == 'look' else real(s, n, mode, **k)
        f.day(0); f.day(5)
        self.assertEqual(f.events('stall_handled')[0]['by'], 'ollama')
        self.assertIn('No stall receipt', f.asked[-1]['messages'][-2]['content'])

    def test_the_rules_alone_never_cancel_for_one_failure(self):
        acts = ['cancel_order', 'wait', 'tell_owner']
        self.assertEqual(fs.rule_choice('order', {'called_off': [{'times': 1}, {'times': 1}]}, acts), 'wait')
        self.assertEqual(fs.rule_choice('order', {'called_off': [{'times': 59}]}, acts), 'cancel_order')

    def test_only_what_is_missing_can_be_made(self):
        gems = {'jobs': [{'needs': [{'kind': 'SMALLGEM', 'quantity': 1, 'fitting_and_reachable': 0}, {'kind': 'BLOCKS', 'quantity': 1, 'fitting_and_reachable': 50}]}]}
        self.assertNotIn('make', fs.allowed('order', 1, gems, []))
        door = {'needs': [{'kind': 'DOOR', 'quantity': 1, 'fitting_and_reachable': 0}, {'kind': 'BAR', 'material': 'iron', 'quantity': 150, 'fitting_and_reachable': 0}]}
        self.assertIn('make', fs.allowed('job', 1, door, []))
        self.assertEqual(fs.makeable('job', door), ['door', 'stone_door'])
        c = SimpleNamespace(a={}, loop=MagicMock(), steward=MagicMock())
        with self.assertRaises(ValueError):
            fs.act(c, SNAP, 'job', 1, 'x', door, {'tool': 'make', 'item': 'stone_block'})

    def test_what_a_dwarf_is_working_at_is_no_stall_and_a_suspended_job_needs_no_question(self):
        f = Fort([{'tool': 'wait', 'reason': 'x'}])
        real = f.call
        job = {'id': 9, 'name': 'x', 'has_worker': True}
        f.call = lambda s, n, mode, **k: {'name': 'x', 'jobs': [job]} if mode == 'why' else real(s, n, mode, **k)
        f.day(0)
        self.assertIsNone(f.day(5))
        self.assertFalse(f.asked)
        self.assertIsNone(f.day(6))                       # counted afresh from the day it was seen moving
        job.update(has_worker=False, suspended=True)
        with patch.dict(fs.FITS, {'order': fs.FITS['order'] + ('unsuspend',)}):
            f.day(11)
        self.assertEqual(f.did, [('unsuspend', 9)])
        self.assertFalse(f.asked)

    def test_an_order_that_moves_is_left_alone(self):
        f = Fort([])
        for d in range(0, 12, 3):
            f.orders[0]['left'] = 100 - d
            self.assertIsNone(f.day(d))
        self.assertFalse(f.asked)

    def test_tools_are_bounded(self):
        self.assertNotIn('unsuspend', fs.allowed('job', 1, {'suspended': False}, []))
        self.assertNotIn('open_shop', fs.allowed('order', 1, {'jobs': []}, []))
        self.assertIn('open_shop', fs.allowed('job', 1, {'shop': {'only_these_workers': 4}}, []))
        self.assertNotIn('rest_rule', fs.allowed('loop', 'stocks_stalled:bag', {}, []))   # no rule behind it to rest
        self.assertEqual(fs.bounded(900, 1, 10, 2), 10)
        self.assertEqual(fs.bounded('x', 1, 10, 2), 2)
        for vital in ('survival', 'food', 'well', 'defence', 'medical', 'trade', 'watchdog'):
            self.assertNotIn(vital, fs.MAY_REST)

    def test_a_rule_going_round_in_circles_is_seen_and_can_rest(self):
        line = json.dumps({'event': 'stone_quarry_dug', 'time': time.time(), 'quarry': {'x': 109, 'y': 34, 'z': 141}})
        found = fs.loops([line] * 3, 0)
        self.assertEqual(found, {})
        found = fs.loops([line] * 5, 0)
        key = next(iter(found))
        c = SimpleNamespace(a={'skills': {}}, loop=MagicMock(), steward=MagicMock())
        fs.act(c, SNAP, 'loop', found[key][1], found[key][2], {}, {'tool': 'rest_rule', 'days': 99})
        self.assertTrue(fs.rested(c.a, 'stonestore', 27 * DAY))
        self.assertFalse(fs.rested(c.a, 'stonestore', 28 * DAY))
        self.assertFalse(fs.rested({'rested': {'food': 10 ** 9}}, 'food', 5))    # never a rule that keeps the fort alive

    def test_only_what_the_fort_can_see(self):
        self.assertNotIn('hidden', fs.SOURCE.split("if p.mode=='act'")[1])
        self.assertIn('canWalkBetween', fs.SOURCE)


if __name__ == '__main__':
    unittest.main()
