import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'harness'))

import fortress_refresh as fr  # noqa: E402


class Game:
    """A pretend game that answers the refresh phases the way Brassvessels did on 2026-12-22."""

    def __init__(self, worlds=('Three saves', 'Six saves'), hit=2, quiet=True, miss_second_click=False):
        self.screen = 'fort'
        self.worlds, self.hit, self.quiet = worlds, hit, quiet
        self.miss = miss_second_click
        self.calls = []
        self.saving = 0
        self.world = None

    def __call__(self, runner, phase, **extra):
        self.calls.append((phase, extra))
        if phase == 'check':
            return {'ok': self.quiet, 'why': '' if self.quiet else '2 invaders on the map', 'flows': 52637}
        if phase == 'quit':
            self.screen = 'submenu' if self.miss else 'saving'
            return {'ok': True}
        if phase == 'where':
            if self.screen == 'submenu':
                self.screen = 'saving'
                return {'ok': True}
            return {'ok': False}
        if phase == 'read':
            if self.screen == 'saving':
                self.saving += 1
                if self.saving < 3:
                    raise RuntimeError('Could not connect')   # busy saving
                self.screen = 'title'
            if self.screen == 'submenu':
                return {'focus': 'dwarfmode/Default', 'rows': ['30: Save to this timeline (Recommended!)']}
            return {'focus': 'title/Default' if self.screen.startswith('title') else 'savegame', 'rows': []}
        if phase == 'title':
            self.screen = 'title/worlds'
            return {'ok': True}
        if phase == 'world':
            n = extra['n']
            if n > len(self.worlds):
                return {'ok': False, 'why': 'no more worlds'}
            self.world = n
            return {'ok': True}
        if phase == 'pick':
            if self.world == self.hit:
                self.screen = 'loaded'
                return {'ok': True}
            return {'ok': False, 'why': 'the save is not on the screen'}
        if phase == 'back':
            self.world = None
            return {'ok': True}
        if phase == 'status':
            return {'ok': True, 'map': self.screen == 'loaded', 'site': 2192, 'flows': 0, 'save': 'region10'}
        raise AssertionError(phase)


class Clock:
    def __init__(self):
        self.t = 0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def run(game):
    clock = Clock()
    with patch.object(fr, 'call', game):
        return fr.reload(None, 'region10', 2192, None, sleep=clock.sleep, clock=clock), clock


class RefreshTest(unittest.TestCase):
    def test_full_reload_finds_the_second_world_of_the_name(self):
        game = Game()
        receipt, _ = run(game)
        self.assertTrue(receipt['ok'], receipt)
        self.assertEqual(receipt['flows_before'], 52637)
        self.assertEqual(receipt['flows_after'], 0)
        phases = [c[0] for c in game.calls]
        self.assertIn('back', phases)                   # the first Intelligent Arc did not hold the save
        self.assertEqual(phases[:2], ['check', 'quit'])

    def test_the_save_just_written_is_the_one_loaded(self):
        """0.100.431 (Hallcages, 2026-12-23 01:07): saved to region10, loaded from autosave 2, and 75 days were gone."""
        game, clock = Game(), Clock()
        with patch.object(fr, 'call', game):
            receipt = fr.reload(None, 'autosave 2', 2192, None, sleep=clock.sleep, clock=clock, written=lambda since: 'region10')
        self.assertTrue(receipt['ok'], receipt)
        picks = [c[1] for c in game.calls if c[0] == 'pick']
        self.assertTrue(all(p['save'] == 'region10' and p['folder'] for p in picks))

    def test_a_younger_fort_is_left_and_the_right_save_loaded(self):
        at = iter([1000, 91000])

        class Old(Game):
            def __call__(self, runner, phase, **extra):
                if phase == 'leave':
                    self.calls.append((phase, extra))
                    self.screen = 'title'
                    return {'ok': True}
                got = super().__call__(runner, phase, **extra)
                if phase == 'check':
                    got['at'] = 91000
                if phase == 'status' and got.get('map'):
                    got['at'] = next(at)
                return got
        game, clock = Old(), Clock()
        with patch.object(fr, 'call', game):
            receipt = fr.reload(None, 'autosave 2', 2192, None, sleep=clock.sleep, clock=clock, written=lambda since: 'region10')
        self.assertTrue(receipt['ok'], receipt)
        self.assertEqual(receipt['lost'], 0)
        self.assertIn('leave', [c[0] for c in game.calls])

    def test_not_quiet_does_nothing(self):
        game = Game(quiet=False)
        receipt, _ = run(game)
        self.assertFalse(receipt['ok'])
        self.assertEqual(receipt['stage'], 'check')
        self.assertEqual([c[0] for c in game.calls], ['check'])

    def test_missed_second_click_is_clicked_again(self):
        game = Game(miss_second_click=True)
        receipt, _ = run(game)
        self.assertTrue(receipt['ok'], receipt)
        self.assertIn(('where', {}), game.calls)

    def test_a_menu_that_never_takes_the_choice_is_given_up(self):
        """0.100.453: the harness waited 26 minutes at a playing game for a title that did not come."""
        class Deaf(Game):
            def __call__(self, runner, phase, **extra):
                got = super().__call__(runner, phase, **extra) if phase != 'read' else {'focus': 'dwarfmode/Default', 'rows': []}
                if phase == 'read':
                    self.calls.append((phase, extra))
                return got
        game = Deaf()
        receipt, clock = run(game)
        self.assertEqual((receipt['ok'], receipt['stage']), (False, 'save'))
        self.assertIn('did not take', receipt['why'])
        self.assertEqual([c[0] for c in game.calls].count('quit'), 3)
        self.assertLess(clock.t, 5 * 60)

    def test_the_fort_is_never_saved_over_a_copy_somebody_named(self):
        self.assertIn("'Save to timeline folder: (region%d+)%s'", fr.SOURCE)

    def test_save_not_found_stops_at_pick(self):
        game = Game(hit=9)
        receipt, _ = run(game)
        self.assertFalse(receipt['ok'])
        self.assertEqual(receipt['stage'], 'pick')

    def test_never_sets_the_title_screen_by_hand(self):
        source = fr.SOURCE
        self.assertNotIn('t.mode=', source.replace(' ', ''))
        self.assertNotIn('t.selected=', source.replace(' ', ''))

    def test_menu_by_its_key_and_the_active_save(self):
        source = fr.SOURCE
        self.assertIn("simulateInput(dfhack.gui.getCurViewscreen(true),'OPTIONS')", source)
        self.assertNotIn('mi.options.open=true', source.replace(' ', ''))
        self.assertIn("find('Active save'", source)

    def test_step_waits_for_the_cleanup_to_ask(self):
        class Loop:
            def save(self):
                pass

            def event(self, *a, **k):
                self.last = (a, k)

        class C:
            dry_run = False
            a = {'skills': {'cleanup': {}}}
            loop = Loop()
        self.assertIsNone(fr.step(C(), {'save': 'region10', 'site': 2192}))
        self.assertNotIn('at', C.a['skills'].get('refresh', {}))


if __name__ == '__main__':
    unittest.main()
