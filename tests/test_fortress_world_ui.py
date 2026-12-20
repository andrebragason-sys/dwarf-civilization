import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from unittest import mock

import fortress_world_ui as w


def screens(join=True):
    """A scripted game: the world screen's lines as the real one showed them (Vilemite, 2026-12-20)."""
    state = {'focus': 'dwarfmode/Default', 'kind': None, 'joined': False, 'clicks': [], 'cleared': False}
    panel = [{'y': 1, 'text': ' ' * 137 + 'Vilemite, Dark Goblin Fortress'}, {'y': 6, 'text': ' ' * 139 + 'Attack'},
             {'y': 65, 'text': ' ' * 186 + 'Done'}]

    def details():
        title = {'pillage': 'Pillage Vilemite', None: 'Raid Vilemite'}.get(state['kind'], 'Raid Vilemite')
        return [{'y': 1, 'text': ' ' * 141 + title}, {'y': 2, 'text': ' ' * 184 + 'Remove'},
                {'y': 5, 'text': ' ' * 92 + 'The Scorching ...'},
                {'y': 6, 'text': ' ' * 92 + ('On this mission' if state['joined'] else 'No specific orders')
                 + ' ' * 20 + 'Raid (squads will try to avoid detection)'},
                {'y': 9, 'text': ' ' * 141 + 'Pillage (openly attack)'},
                {'y': 39, 'text': ' ' * 103 + ('Done assigning' if state['joined'] else 'Assign squads.')},
                {'y': 65, 'text': ' ' * 186 + 'Done'}]

    def call(steward, snapshot, mode, **kw):
        if mode == 'read':
            lines = {'dwarfmode/Default': [], 'world/NEW_MISSION': panel}.get(state['focus'])
            if lines is None:
                lines = details() if state['focus'] == 'world/MISSION_DETAILS' else []
            return {'lines': lines, 'focus': state['focus'], 'squads': {'366': 'The Scorching Wars'}}
        if mode == 'open':
            state['focus'] = 'world/NEW_MISSION'
            return {'focus': state['focus']}
        if mode == 'click':
            state['clicks'].append((kw['x'], kw['y']))
            if state['focus'] == 'world/NEW_MISSION' and kw['y'] == 6:
                state['focus'] = 'world/MISSION_DETAILS'
            elif state['focus'] == 'world/MISSION_DETAILS':
                if kw['y'] == 9:
                    state['kind'] = 'pillage'
                elif kw['y'] == 5 and join:
                    state['joined'] = True
                elif kw['y'] == 2:
                    state['focus'] = 'world/NORMAL'
                elif kw['y'] == 65:
                    state['focus'] = 'dwarfmode/Default'
            elif kw['y'] == 65:
                state['focus'] = 'dwarfmode/Default'
            return {'focus': state['focus']}
        if mode == 'clear':
            state['cleared'] = True
            return {'cleared': kw.get('squads')}
    return state, call


class WorldUiTest(unittest.TestCase):
    """0.100.292: the council's missions are sent on the world screen, every step checked."""
    order = {'kind': 'mission', 'mission': 'pillage', 'site': 306, 'site_name': 'Vilemite', 'squads': [366]}

    def test_sent(self):
        state, call = screens()
        with mock.patch.object(w, 'call', call):
            status, note = w.carry_out(None, {'save': 's', 'site': 1}, dict(self.order), sleep=lambda s: None)
        self.assertEqual(status, 'sent')
        self.assertIn('Pillage Vilemite', note)
        self.assertEqual(state['focus'], 'dwarfmode/Default')
        self.assertFalse(state['cleared'])

    def test_undone_when_a_squad_does_not_join(self):
        state, call = screens(join=False)
        with mock.patch.object(w, 'call', call):
            status, why = w.carry_out(None, {'save': 's', 'site': 1}, dict(self.order), sleep=lambda s: None)
        self.assertEqual(status, 'failed')
        self.assertIn('did not join', why)
        self.assertTrue(state['cleared'])

    def test_dry_run_undoes(self):
        state, call = screens()
        with mock.patch.object(w, 'call', call):
            status, _ = w.carry_out(None, {'save': 's', 'site': 1}, dict(self.order), sleep=lambda s: None, dry=True)
        self.assertEqual(status, 'tested')
        self.assertTrue(state['cleared'])

    def test_busy_squad_not_taken(self):
        state, call = screens()
        def busy_call(steward, snapshot, mode, **kw):
            out = call(steward, snapshot, mode, **kw)
            if mode == 'read':
                out['busy'] = {'366': 1}
            return out
        with mock.patch.object(w, 'call', busy_call):
            status, why = w.carry_out(None, {'save': 's', 'site': 1}, dict(self.order), sleep=lambda s: None)
        self.assertEqual(status, 'failed')
        self.assertIn('already under orders', why)
        self.assertFalse(state['cleared'])

    def test_old_orders_lapse(self):
        old = dict(self.order, status='awaiting_ui', season=1)
        c = types.SimpleNamespace(a={'skills': {'world': {'orders': [old]}}}, steward=object(),
                                  loop=types.SimpleNamespace(event=lambda kind, **d: None, save=lambda: None))
        with mock.patch.object(w, 'idle', lambda c: False):
            self.assertIsNone(w.step(c, {'tick': 1, 'year': 278}))
        self.assertEqual(old['status'], 'lapsed')

    def test_explore_not_done_yet(self):
        status, why = w.carry_out(None, {}, dict(self.order, mission='explore'))
        self.assertEqual(status, 'failed')

    def test_step_marks_the_order(self):
        order = dict(self.order, status='awaiting_ui', season=(278 * 403200 + 1) // w.SEASON)
        c = types.SimpleNamespace(a={'skills': {'world': {'orders': [order]}}}, steward=object(),
                                  loop=types.SimpleNamespace(event=lambda kind, **d: None, save=lambda: None))
        with mock.patch.object(w, 'carry_out', lambda *a, **k: ('sent', 'Pillage Vilemite')), \
                mock.patch.object(w, 'idle', lambda c: False):
            note = w.step(c, {'tick': 1, 'year': 278})
        self.assertEqual(order['status'], 'sent')
        self.assertIn('sent to pillage Vilemite', note)


class ArchersHomeTest(unittest.TestCase):
    def test_archers_never_free(self):
        from pathlib import Path
        src = (Path(__file__).resolve().parent.parent / 'harness' / 'fortress_world.py').read_text(encoding='utf-8')
        self.assertIn("free = [sq for sq in free if sq.get('id') not in archers]", src)


if __name__ == '__main__':
    unittest.main()
