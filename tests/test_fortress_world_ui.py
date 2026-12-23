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

    def play(self, order, title, listed=None, help_box=False):
        """The screens of 2026-12-23 at Hallcages: an empty place opens as Explore, a treasure off the Artifacts list."""
        s = {'focus': 'dwarfmode/Default', 'on': False, 'help': help_box}
        side = [{'y': 59, 'text': ' ' * 178 + 'Artifacts'}, {'y': 47, 'text': ' ' * 178 + 'Missions'}, {'y': 65, 'text': ' ' * 186 + 'Done'}]

        def call(steward, snapshot, mode, **kw):
            if mode == 'read':
                lines = {'world/NEW_MISSION': [{'y': 6, 'text': ' ' * 138 + 'Attack'}] + side,
                         'world/ARTIFACTS': [{'y': 5, 'text': ' ' * 136 + 'Grievechance'}, {'y': 6, 'text': ' ' * 137 + 'Last in The First Hill'}] + side,
                         'world/MISSION_DETAILS': [{'y': 1, 'text': ' ' * 136 + title}, {'y': 2, 'text': ' ' * 88 + 'The Scorching ...'},
                                                   {'y': 3, 'text': ' ' * 88 + ('On this mission' if s['on'] else 'No specific orders')}] + side}.get(s['focus'], [])
                if s['help'] and lines:
                    lines = lines + [{'y': 21, 'text': ' ' * 121 + "Don't show again"}, {'y': 26, 'text': ' ' * 129 + 'Okay'}]
                return {'lines': lines, 'focus': s['focus'], 'squads': {'366': 'The Scorching Wars'}, 'busy': {'366': int(s['on'])}}
            if mode == 'open':
                s['focus'] = 'world/NEW_MISSION'
            elif mode == 'click' and s['help']:
                s['help'] = kw['y'] != 26                     # the box swallows every other click
            elif mode == 'click':
                y = kw['y']
                s['focus'] = {59: 'world/ARTIFACTS', 65: 'dwarfmode/Default'}.get(y, s['focus'])
                if (y, s['focus']) in ((6, 'world/NEW_MISSION'), (5, 'world/ARTIFACTS')):
                    s['focus'] = 'world/MISSION_DETAILS'
                elif y == 2 and kw['x'] < 100 and 'Recover' not in title:      # that screen is deaf to it
                    s['on'] = True
            elif mode == 'join':
                s['on'] = True
                return {'joined': kw['squads']}
            return {'focus': s['focus']}
        with mock.patch.object(w, 'call', call):
            if listed is not None:
                return w.read_lists(None, {}, {'sites': [{'id': 9}], 'here': {'name': 'Hallcages'}}, sleep=lambda t: None), s
            return w.carry_out(None, {'save': 's', 'site': 1}, order, sleep=lambda t: None), s

    def test_exploring_and_recovering(self):
        """0.100.472 (the owner, 2026-12-23 11:42: "make sure the harness can complete world gameplay of all types")."""
        (status, note), s = self.play(dict(self.order, mission='explore'), 'Explore The Evaporated Crevices', help_box=True)
        self.assertEqual((status, s['focus']), ('sent', 'dwarfmode/Default'), note)
        (status, note), _ = self.play(dict(self.order, mission='recover_artifact', row='Grievechance'), 'Recover Grievechance')
        self.assertEqual(status, 'sent', note)
        (status, note), _ = self.play(dict(self.order, mission='raid'), 'Explore Brasspants')
        self.assertEqual((status, note), ('failed', 'nobody lives there'))
        got, s = self.play(None, '', listed=True)
        self.assertEqual([a['name'] for a in got['artifacts']], ['Grievechance'])
        self.assertEqual(s['focus'], 'dwarfmode/Default')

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


class LeftOpen(unittest.TestCase):
    def test_a_screen_left_open_is_closed(self):
        """0.100.483: a rehearsal died half way and left the mission's draft open."""
        at = ['world/MISSION_DETAILS', 'world/NORMAL', 'dwarfmode/Default']
        clicks = []

        def call(steward, snapshot, mode, **k):
            if mode == 'click':
                clicks.append((k['x'], k['y']))
                at.pop(0)
                return {}
            return {'focus': at[0], 'lines': [{'y': 2, 'text': ' ' * 184 + 'Remove'}, {'y': 65, 'text': ' ' * 186 + 'Done'}]}
        events, m = [], {'on_screen': True}
        c = types.SimpleNamespace(a={'skills': {'world': m}}, steward=object(), loop=types.SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        with mock.patch.object(w, 'call', call), mock.patch.object(w, 'idle', return_value=False), mock.patch.object(w, 'PAUSE', 0):
            w.step(c, {'year': 0, 'tick': 10, 'save': 's', 'site': 1})
        self.assertEqual((clicks, events, m['on_screen']), ([(185, 2), (187, 65)], ['world_screen_closed'], False))


class Follow(unittest.TestCase):
    """0.100.478: 'sent' is not proof that anybody left."""

    def run_day(self, memory, tick, at):
        events = []
        c = types.SimpleNamespace(a={'skills': {'world': memory}}, steward=object(),
                                  loop=types.SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        with mock.patch.object(w, 'idle', return_value=False), mock.patch.object(w, 'call', return_value={'at': at}):
            said = w.step(c, {'year': 0, 'tick': tick, 'save': 's', 'site': 1})
        return events, said

    def order(self):
        return {'season': 0, 'orders': [{'kind': 'mission', 'mission': 'recover_artifact', 'site': 5, 'site_name': 'Old Crown', 'squads': [4],
                                         'season': 0, 'status': 'sent', 'at': 1000}]}

    def test_an_army_is_not_at_home(self):
        self.assertIn('not (w and w.army_id>=0)', w.SOURCE)       # 0.100.481

    def test_a_squad_that_stayed(self):
        m = self.order()
        self.assertEqual(self.run_day(m, 1500, {'4': {'alive': 10, 'home': 10, 'orders': 0}}), ([], None))
        events, said = self.run_day(m, 2300, {'4': {'alive': 10, 'home': 10, 'orders': 0}})
        self.assertEqual(events, ['world_mission_stayed'])
        self.assertIn('never left', said)
        self.assertEqual((m['refused'], m['season'], m['orders'][0]['status']), (['Old Crown'], None, 'stayed'))
        import fortress_world as fw
        world = {'sites': [], 'artifacts': [{'id': 'artifacts:0', 'name': 'Old Crown'}, {'id': 'artifacts:1', 'name': 'New Crown'}]}
        self.assertEqual([a['name'] for a in fw.offered(m, world)[1]['recover_artifact']], ['New Crown'])

    def test_a_trip_shorter_than_a_day_between_looks(self):
        """0.100.482: Workbraid was reached and left between two looks, and the squad noted as never gone."""
        m = self.order()
        m['orders'][0].update(mission='explore')
        at = {'4': {'alive': 10, 'home': 10, 'orders': 0}}
        with mock.patch.object(w, 'call', return_value={'at': at, 'reports': [{'title': 'Mission Report: Explore Old Crown (Set out Spring 0)', 'year': 0, 'tick': 1900}]}), \
                mock.patch.object(w, 'idle', return_value=False):
            events = []
            c = types.SimpleNamespace(a={'skills': {'world': m}}, steward=object(), loop=types.SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
            said = w.step(c, {'year': 0, 'tick': 2300, 'save': 's', 'site': 1})
        self.assertEqual(events, ['world_mission_home'])
        self.assertIn('10 of 10', said)
        self.assertEqual((m['visited'], m.get('refused')), (['Old Crown'], None))
        import fortress_world as fw
        self.assertNotIn('explore', fw.offered(m, {'sites': [{'id': 5, 'name': 'Old Crown', 'kind': 'unoccupied', 'people': 0}]})[1])
        m['orders'][0]['status'], m['refused'] = 'stayed', ['Old Crown', 'Other']
        w.set_right(m, [{'title': 'Mission Report: Explore Old Crown'}])
        self.assertEqual((m['refused'], m['orders'][0]['status']), (['Other'], 'home'))

    def test_a_squad_that_went_and_came_home(self):
        m = self.order()
        self.assertEqual(self.run_day(m, 2300, {'4': {'alive': 10, 'home': 10, 'orders': 1}})[0], [])     # still gathering
        self.assertEqual(self.run_day(m, 3600, {'4': {'alive': 10, 'home': 3, 'orders': 1}})[0], ['world_mission_left'])
        self.assertEqual(self.run_day(m, 4900, {'4': {'alive': 9, 'home': 0, 'orders': 0}})[0], [])
        events, said = self.run_day(m, 6200, {'4': {'alive': 9, 'home': 9, 'orders': 0}})
        self.assertEqual(events, ['world_mission_home'])
        self.assertIn('9 of 10', said)


if __name__ == '__main__':
    unittest.main()
